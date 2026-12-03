"""Adding a child: their other parent can be someone already in the tree (usually a partner)."""

import pytest
from django.urls import reverse

from everybranch.contributions import ops, services
from everybranch.contributions.models import ChangeStatus, Op, ProposedChange
from everybranch.genealogy.models import ParentChild, Person, ReviewStatus, Union

CHILD = {
    "relationship": "child",
    "given": "Wren",
    "surname": "Whitlow",
    "sex": "female",
    "living_status": "deceased",
    "confirm_new": "on",
}


@pytest.fixture
def couple(family, person):
    """Harold and a partner of his, both fully visible to the family historian."""
    harold = person("Harold Whitlow")
    union = (
        Union.objects.filter(partner_a=harold).first()
        or Union.objects.filter(partner_b=harold).first()
    )
    if union is None:
        partner = person("Dorothy Whitlow")
        union = Union.objects.create(partner_a=harold, partner_b=partner)
    partner = union.partner_b if union.partner_a_id == harold.pk else union.partner_a
    return harold, partner


def parents_of(child):
    return set(
        ParentChild.objects.filter(child=child, review_status=ReviewStatus.ACCEPTED).values_list(
            "parent_id", flat=True
        )
    )


def test_tree_offers_partners_as_the_other_parent(client, couple, user):
    harold, partner = couple
    client.force_login(user("historian@example.test"))
    data = client.get(reverse("contributions:quick_edit", args=[harold.pk])).json()
    assert {"id": str(partner.pk), "name": partner.display_name} in data["partners"]
    page = client.get(f"/family/tree/?person={harold.pk}").content.decode()
    assert 'name="other_parent"' in page


def test_quick_add_child_with_the_other_parent(client, couple, user):
    harold, partner = couple
    client.force_login(user("historian@example.test"))
    reply = client.post(
        reverse("contributions:quick_add", args=[harold.pk]),
        {**CHILD, "other_parent": str(partner.pk), "approve_now": "1"},
    ).json()
    assert reply["ok"] and reply["approved"]
    child = Person.objects.get(display_name="Wren Whitlow")
    assert parents_of(child) == {harold.pk, partner.pk}

    # Undoing the approval takes back both links.
    change = ProposedChange.objects.get(op=Op.ADD_PERSON, payload__given="Wren")
    services.revert(change, user("historian@example.test"), "Wrong family")
    assert parents_of(child) == set()


def test_full_form_preselects_a_single_partner(client, couple, user):
    harold, partner = couple
    client.force_login(user("historian@example.test"))
    page = client.get(
        reverse("contributions:add_relative", args=[harold.pk]) + "?relationship=child"
    ).content.decode()
    assert 'name="other_parent"' in page
    assert f'<option value="{partner.pk}"' in page
    partners = (
        Union.objects.filter(partner_a=harold).count()
        + Union.objects.filter(partner_b=harold).count()
    )
    if partners == 1:
        assert f'<option value="{partner.pk}" selected>' in page


def test_a_single_partner_starts_chosen():
    from everybranch.contributions.forms import RelativeForm

    one = RelativeForm(partners=[("p1", "Pat Example")])
    assert one.fields["other_parent"].initial == "p1"
    two = RelativeForm(partners=[("p1", "Pat Example"), ("p2", "Sam Example")])
    assert not two.fields["other_parent"].initial
    assert "other_parent" not in RelativeForm().fields  # no partners: no question


def test_full_form_child_with_the_other_parent_waits_for_review(client, couple, user):
    harold, partner = couple
    client.force_login(user("contributor@example.test"))
    client.post(
        reverse("contributions:add_relative", args=[harold.pk]),
        {**CHILD, "other_parent": str(partner.pk), "reason": "Family Bible"},
    )
    change = ProposedChange.objects.get(op=Op.ADD_PERSON, payload__given="Wren")
    assert change.status == ChangeStatus.PENDING
    assert change.payload["other_parent"] == str(partner.pk)
    assert ops.describe(change).endswith(f"and {partner}")


def test_other_parent_is_ignored_unless_adding_a_child(client, couple, user):
    harold, partner = couple
    client.force_login(user("historian@example.test"))
    client.post(
        reverse("contributions:quick_add", args=[harold.pk]),
        {
            **CHILD,
            "relationship": "parent",
            "given": "Ezra",
            "other_parent": str(partner.pk),
            "approve_now": "1",
        },
    )
    ezra = Person.objects.get(display_name="Ezra Whitlow")
    assert not ParentChild.objects.filter(parent=partner, child=ezra).exists()


def test_not_choosing_an_other_parent_links_only_one(client, couple, user):
    harold, _ = couple
    client.force_login(user("historian@example.test"))
    client.post(
        reverse("contributions:quick_add", args=[harold.pk]),
        {**CHILD, "other_parent": "", "approve_now": "1"},
    )
    assert parents_of(Person.objects.get(display_name="Wren Whitlow")) == {harold.pk}


# --- adding a parent: someone already in the tree (e.g. the father's wife) ----------------
@pytest.fixture
def half_known(couple):
    """A child with only Harold recorded as a parent; Harold's partner is in the tree."""
    from everybranch.genealogy.models import PersonName

    harold, partner = couple
    kid = Person.objects.create(living_status="deceased")
    PersonName.objects.create(person=kid, given="Ivo", surname="Whitlow", is_preferred=True)
    kid.display_name = "Ivo Whitlow"
    kid.save()
    ParentChild.objects.create(parent=harold, child=kid)
    return kid, harold, partner


def test_adding_a_parent_offers_the_other_parents_partners(client, half_known, user):
    kid, harold, partner = half_known
    client.force_login(user("historian@example.test"))
    data = client.get(reverse("contributions:quick_edit", args=[kid.pk])).json()
    ids = [c["id"] for c in data["parent_candidates"]]
    assert str(partner.pk) in ids and str(harold.pk) not in ids
    label = next(c["name"] for c in data["parent_candidates"] if c["id"] == str(partner.pk))
    assert f"partner of {harold.display_name}" in label
    page = client.get(f"/family/tree/?person={kid.pk}").content.decode()
    assert 'name="existing_parent"' in page


def test_pop_up_connects_the_existing_person_as_parent(client, half_known, user):
    kid, harold, partner = half_known
    client.force_login(user("historian@example.test"))
    reply = client.post(
        reverse("contributions:quick_add", args=[kid.pk]),
        {
            "relationship": "parent",
            "existing_parent": str(partner.pk),
            "sex": "unknown",
            "living_status": "unknown",
            "approve_now": "1",
        },
    ).json()
    assert reply["ok"] and reply["approved"], reply
    assert parents_of(kid) == {harold.pk, partner.pk}
    assert Person.objects.filter(display_name=partner.display_name).count() == 1  # no copy


def test_full_form_connects_the_existing_person_for_review(client, half_known, user):
    kid, _, partner = half_known
    client.force_login(user("historian@example.test"))  # "Approve now" left unticked
    url = reverse("contributions:add_relative", args=[kid.pk])
    assert 'name="existing_parent"' in client.get(url + "?relationship=parent").content.decode()
    client.post(
        url,
        {
            "relationship": "parent",
            "existing_parent": str(partner.pk),
            "sex": "unknown",
            "living_status": "unknown",
            "reason": "Family Bible",
        },
    )
    change = ProposedChange.objects.get(op=Op.ADD_PARENT_LINK, payload__child_id=str(kid.pk))
    assert change.status == ChangeStatus.PENDING
    assert change.payload["parent_id"] == str(partner.pk)


def test_no_candidates_once_both_parents_are_known(client, half_known, user):
    kid, _, partner = half_known
    ParentChild.objects.create(parent=partner, child=kid)
    client.force_login(user("historian@example.test"))
    data = client.get(reverse("contributions:quick_edit", args=[kid.pk])).json()
    assert data["parent_candidates"] == []
