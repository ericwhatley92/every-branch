from datetime import date

import pytest
from django.db import IntegrityError, transaction

from everybranch.core.fuzzydate import parse
from everybranch.core.models import set_fuzzy
from everybranch.genealogy import integrity
from everybranch.genealogy.graph import is_ancestor
from everybranch.genealogy.models import ParentChild, Person, PrivacyTier
from everybranch.genealogy.services import compute_tier


def codes(issues):
    return {i.code for i in issues}


def test_self_parent_is_an_error(family, person):
    josiah = person("Josiah Whitlow")
    assert codes(integrity.check_parent_child(josiah, josiah)) == {"self_parent"}


def test_cycles_are_detected_in_plain_language(family, person):
    issues = integrity.check_parent_child(person("Lily Whitlow"), person("Josiah Whitlow"))
    assert "cycle" in codes(issues)
    assert "already an ancestor" in str(integrity.errors(issues)[0])


def test_duplicate_relationship_is_an_error(family, person):
    issues = integrity.check_parent_child(person("Josiah Whitlow"), person("Samuel Whitlow"))
    assert "duplicate" in codes(issues)


def test_database_rejects_cycles_even_without_the_check(family, person):
    with pytest.raises(IntegrityError), transaction.atomic():
        ParentChild.objects.create(parent=person("Lily Whitlow"), child=person("Josiah Whitlow"))


def test_database_rejects_self_parent(family, person):
    josiah = person("Josiah Whitlow")
    with pytest.raises(IntegrityError), transaction.atomic():
        ParentChild.objects.create(parent=josiah, child=josiah)


def test_unusual_but_possible_cases_are_warnings_not_errors(family, person):
    issues = integrity.check_parent_child(person("Lily Whitlow"), person("Ida Whitlow"))
    # Ida (born ~1910) can't biologically be Lily's (born 2015) child... but that's the reverse:
    # here Lily would be a parent born a century *after* her child — flagged, not blocked.
    assert not integrity.errors(issues)
    assert "young_parent" in codes(issues)


def test_is_ancestor_follows_multiple_generations(family, person):
    assert is_ancestor(person("Owen Brennan").pk, person("Lily Whitlow").pk)
    assert not is_ancestor(person("Lily Whitlow").pk, person("Owen Brennan").pk)


def test_seeded_graph_has_no_integrity_errors(family):
    for link in ParentChild.objects.select_related("parent", "child"):
        assert link.parent_id != link.child_id
        assert not is_ancestor(link.child_id, link.parent_id)


@pytest.mark.parametrize(
    ("status", "born", "expected"),
    [
        ("deceased", "1990", PrivacyTier.HISTORICAL),
        ("living", "1950", PrivacyTier.LIVING_ADULT),
        ("living", "2010", PrivacyTier.MINOR),
        ("living", "between 2000 and 2010", PrivacyTier.MINOR),  # could still be under 18
        ("unknown", "1900", PrivacyTier.HISTORICAL),
        ("unknown", "1940", PrivacyTier.LIVING_ADULT),
        ("unknown", "", PrivacyTier.LIVING_ADULT),
    ],
)
def test_privacy_tiers(db, status, born, expected):
    p = Person(living_status=status)
    set_fuzzy(p, parse(born), "birth")
    assert compute_tier(p, today=date(2026, 11, 29)) == expected


def test_turning_eighteen_moves_a_child_to_the_adult_tier(db):
    p = Person(living_status="living")
    set_fuzzy(p, parse("June 1, 2008"), "birth")
    assert compute_tier(p, today=date(2026, 5, 31)) == PrivacyTier.MINOR
    assert compute_tier(p, today=date(2026, 6, 1)) == PrivacyTier.LIVING_ADULT
