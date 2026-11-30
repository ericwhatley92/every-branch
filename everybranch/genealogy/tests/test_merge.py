"""Finding and merging duplicate people, and undoing a merge."""

import pytest
from django.urls import reverse

from everybranch.audit.models import AuditEvent
from everybranch.genealogy import merge as merging
from everybranch.genealogy.models import (
    AccountLink,
    DuplicateDismissal,
    Fact,
    ParentChild,
    Person,
    PersonMerge,
)
from everybranch.policy.people import visible_people


@pytest.fixture
def historian(client, family, user):
    client.force_login(user("historian@example.test"))
    return client


def maggie_and_margaret(person):
    return person("Margaret Brennan"), person("Maggie Brennan")


def test_nickname_duplicates_are_suggested(family, person):
    margaret, maggie = maggie_and_margaret(person)
    pairs = {frozenset((a.pk, b.pk)) for a, b in merging.candidates()}
    assert frozenset((margaret.pk, maggie.pk)) in pairs


def test_parent_and_child_with_one_name_are_not_suggested(family):
    for a, b in merging.candidates():
        from everybranch.genealogy import graph

        assert not graph.is_ancestor(a.pk, b.pk) and not graph.is_ancestor(b.pk, a.pk)


def test_dismissed_pairs_stay_dismissed(historian, person):
    margaret, maggie = maggie_and_margaret(person)
    historian.post(reverse("genealogy:duplicate_dismiss"), {"a": maggie.pk, "b": margaret.pk})
    assert DuplicateDismissal.objects.exists()
    pairs = {frozenset((a.pk, b.pk)) for a, b in merging.candidates()}
    assert frozenset((margaret.pk, maggie.pk)) not in pairs


def test_merge_moves_everything_and_can_be_undone(historian, person, viewer, user):
    margaret, maggie = maggie_and_margaret(person)
    maggie_facts = set(Fact.objects.filter(person=maggie).values_list("pk", flat=True))
    margaret_facts = set(Fact.objects.filter(person=margaret).values_list("pk", flat=True))
    response = historian.post(
        reverse("genealogy:merge_run"),
        {"a": margaret.pk, "b": maggie.pk, "keep": margaret.pk, "reason": "Maggie is Margaret"},
    )
    assert response.status_code == 302
    maggie.refresh_from_db()
    assert maggie.merged_into_id == margaret.pk
    # Her facts are now alternative claims on Margaret; Margaret's own facts still lead.
    assert set(Fact.objects.filter(person=margaret).values_list("pk", flat=True)) == (
        maggie_facts | margaret_facts
    )
    assert "Maggie" in {n.given for n in margaret.names.all()}
    # The duplicate disappears from lists and its old address redirects.
    assert not visible_people(viewer("admin@example.test")).filter(pk=maggie.pk).exists()
    old = historian.get(reverse("genealogy:person", args=[maggie.pk]))
    assert old.status_code == 302 and str(margaret.pk) in old.url
    assert AuditEvent.objects.filter(action="genealogy.people_merged").exists()

    record = PersonMerge.objects.get()
    historian.post(reverse("genealogy:merge_undo", args=[record.pk]))
    maggie.refresh_from_db()
    assert maggie.merged_into_id is None
    assert set(Fact.objects.filter(person=maggie).values_list("pk", flat=True)) == maggie_facts
    assert set(Fact.objects.filter(person=margaret).values_list("pk", flat=True)) == margaret_facts
    assert margaret.names.filter(is_preferred=True).count() == 1
    assert maggie.names.filter(is_preferred=True).count() == 1


def test_merge_keeps_relationships_without_doubling(family, person, user):
    harold, george = person("Harold Whitlow"), person("George Whitlow")
    twin = Person.objects.create(living_status="deceased", sex="male")
    from everybranch.genealogy.models import PersonName

    PersonName.objects.create(person=twin, given="Harold", surname="Whitlow", is_preferred=True)
    ParentChild.objects.create(parent=george, child=twin)  # already recorded for Harold
    merging.merge(harold, twin, user("historian@example.test"))
    assert (
        ParentChild.objects.filter(parent=george, child=harold, review_status="accepted").count()
        == 1
    )


def test_merges_that_are_unsafe_are_refused(family, person, user):
    rowan, priya = person("Rowan Whitlow"), person("Priya Lindqvist")
    assert AccountLink.objects.filter(person=rowan).exists()
    assert AccountLink.objects.filter(person=priya).exists()
    with pytest.raises(merging.MergeError, match="member accounts"):
        merging.merge(rowan, priya, user("historian@example.test"))
    with pytest.raises(merging.MergeError, match="ancestor"):
        merging.merge(
            person("Harold Whitlow"), person("Robert Whitlow"), user("historian@example.test")
        )


def test_members_cannot_merge(client, family, user, person):
    client.force_login(user("contributor@example.test"))
    margaret, maggie = maggie_and_margaret(person)
    assert client.get(reverse("genealogy:duplicates")).status_code == 403
    assert (
        client.post(
            reverse("genealogy:merge_run"), {"a": margaret.pk, "b": maggie.pk, "keep": margaret.pk}
        ).status_code
        == 403
    )
    maggie.refresh_from_db()
    assert maggie.merged_into_id is None
