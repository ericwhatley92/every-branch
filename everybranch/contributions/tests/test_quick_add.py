"""The family tree's inline "add a relative" dialog (JSON endpoint)."""

import pytest
from django.urls import reverse

from everybranch.contributions.models import ChangeStatus, ProposedChange

TREE = reverse("genealogy:tree")
NEW_PARENT = {
    "relationship": "parent",
    "given": "Testa",
    "surname": "Quayleford",
    "sex": "female",
    "living_status": "deceased",
    "born": "about 1820",
}


def quick_add(pk):
    return reverse("contributions:quick_add", args=[pk])


@pytest.fixture
def signed_in(client, user):
    def login(email):
        client.logout()
        client.force_login(user(email))
        return client

    return login


def tree_page(client, person, **params):
    params = {"person": person.pk, "view": "ancestors", "generations": 8, **params}
    return client.get(TREE, params).content.decode()


def test_contributor_adds_a_parent_and_sees_it_pending_in_the_tree(signed_in, family, person):
    client = signed_in("contributor@example.test")
    harold = person("Harold Whitlow")
    response = client.post(quick_add(harold.pk), NEW_PARENT)
    data = response.json()
    assert response.status_code == 200 and data["ok"] and not data["approved"]
    change = ProposedChange.objects.get(payload__given="Testa")
    assert change.status == ChangeStatus.PENDING
    assert change.changeset.reason == "Added from the family tree"
    page = tree_page(client, harold)
    assert "tree-node--pending" in page and "Testa Quayleford" in page


def test_married_surname_is_kept_with_the_suggestion(signed_in, family, person):
    client = signed_in("contributor@example.test")
    client.post(
        quick_add(person("Harold Whitlow").pk), {**NEW_PARENT, "married_surname": "Fernhollow"}
    )
    change = ProposedChange.objects.get(payload__given="Testa")
    assert change.payload["surname"] == "Quayleford"
    assert change.payload["married_surname"] == "Fernhollow"


def test_other_members_do_not_see_someone_elses_pending_box(signed_in, family, person):
    harold = person("Harold Whitlow")
    signed_in("contributor@example.test").post(quick_add(harold.pk), NEW_PARENT)
    page = tree_page(signed_in("relative@example.test"), harold)
    assert "Testa Quayleford" not in page


def test_possible_duplicates_are_offered_before_adding(signed_in, family, person):
    client = signed_in("contributor@example.test")
    harold = person("Harold Whitlow")
    copy = {**NEW_PARENT, "given": "Margaret", "surname": "Brennan", "born": ""}
    data = client.post(quick_add(harold.pk), copy).json()
    assert not data["ok"] and data["duplicates"]
    assert any("Margaret" in d["name"] for d in data["duplicates"])
    connect = reverse("contributions:connect", args=[harold.pk])
    assert all(d["connect"].startswith(connect) for d in data["duplicates"])
    assert not ProposedChange.objects.filter(payload__given="Margaret").exists()
    confirmed = client.post(quick_add(harold.pk), {**copy, "confirm_new": "on"}).json()
    assert confirmed["ok"]


def test_a_name_is_required(signed_in, family, person):
    response = signed_in("contributor@example.test").post(
        quick_add(person("Harold Whitlow").pk),
        {"relationship": "child", "sex": "unknown", "living_status": "unknown"},
    )
    assert response.status_code == 400 and response.json()["errors"]


def test_bad_dates_are_reported_not_guessed(signed_in, family, person):
    response = signed_in("contributor@example.test").post(
        quick_add(person("Harold Whitlow").pk), {**NEW_PARENT, "born": "sometime-ish maybe"}
    )
    assert response.status_code == 400 and response.json()["errors"]


def test_historian_can_approve_now(signed_in, family, person):
    client = signed_in("historian@example.test")
    harold = person("Harold Whitlow")
    data = client.post(quick_add(harold.pk), {**NEW_PARENT, "approve_now": "1"}).json()
    assert data["ok"] and data["approved"]
    assert ProposedChange.objects.get(payload__given="Testa").status == ChangeStatus.APPROVED
    page = tree_page(client, harold)
    assert "Testa Quayleford" in page and "Waiting for review" not in page.split("Testa")[1][:400]


def test_approve_now_is_ignored_for_ordinary_contributors(signed_in, family, person):
    client = signed_in("contributor@example.test")
    data = client.post(
        quick_add(person("Harold Whitlow").pk), {**NEW_PARENT, "approve_now": "1"}
    ).json()
    assert data["ok"] and not data["approved"]


def test_quick_add_needs_post_contribute_and_full_access(client, signed_in, family, person):
    harold = person("Harold Whitlow")
    assert client.post(quick_add(harold.pk), NEW_PARENT).status_code == 302  # sign in first
    cousin = signed_in("cousin@example.test")
    assert cousin.get(quick_add(harold.pk)).status_code == 405
    hidden = cousin.post(quick_add(person("Mia Hale").pk), NEW_PARENT)
    assert hidden.status_code in (403, 404)
    assert not ProposedChange.objects.filter(payload__given="Testa").exists()


def test_quick_add_saves_a_goes_by_name(client, family, person, user):
    from everybranch.genealogy.models import Person

    client.force_login(user("historian@example.test"))
    harold = person("Harold Whitlow")
    client.post(
        reverse("contributions:quick_add", args=[harold.pk]),
        {
            "relationship": "child",
            "given": "Theodora",
            "surname": "Whitlow",
            "nickname": "Teddy",
            "sex": "female",
            "living_status": "deceased",
            "confirm_new": "on",
            "approve_now": "on",
        },
    )
    teddy = Person.objects.get(display_name="Theodora Whitlow")
    assert teddy.known_as == "Theodora “Teddy” Whitlow"


def test_quick_add_dialog_has_a_goes_by_box(client, family, person, user):
    client.force_login(user("historian@example.test"))
    page = client.get(f"/family/tree/?person={person('Harold Whitlow').pk}").content.decode()
    assert 'name="nickname"' in page


def test_quick_add_saves_a_middle_name(client, family, person, user):
    from everybranch.genealogy.models import Person

    client.force_login(user("historian@example.test"))
    harold = person("Harold Whitlow")
    page = client.get(f"/family/tree/?person={harold.pk}").content.decode()
    assert 'name="middle"' in page
    client.post(
        reverse("contributions:quick_add", args=[harold.pk]),
        {
            "relationship": "parent",
            "given": "Josiah",
            "middle": "Abel",
            "surname": "Whitlow",
            "sex": "male",
            "living_status": "deceased",
            "confirm_new": "on",
            "approve_now": "on",
        },
    )
    assert Person.objects.filter(display_name="Josiah Abel Whitlow").exists()
