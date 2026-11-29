"""The privacy model (ADR-0002) as a table, plus agreement between Python and SQL rules."""

import pytest

from everybranch.accounts.models import User
from everybranch.accounts.services import set_status
from everybranch.genealogy.models import Person, PrivacyTier
from everybranch.policy.people import (
    Level,
    Viewer,
    access_level,
    annotate_level,
    visible_people,
)

F, B, MIN, PH = Level.FULL, Level.BASIC, Level.MINIMAL, Level.PLACEHOLDER

# viewer email → {person display name: expected level}
EXPECTED = {
    # Ngozi: Okafor circle only, ordinary member.
    "cousin@example.test": {
        "Ngozi Okafor": F,  # herself
        "Grace Okafor": F,  # living adult in her circle
        "Rowan Whitlow": F,  # covered by both circles
        "Casey Hale": B,  # living adult outside her circle
        "Edward Whitlow": B,  # possibly living, outside her circle
        "Lily Whitlow": MIN,  # child in her circle
        "Mia Hale": PH,  # child outside her circle
        "Josiah Whitlow": F,  # historical
    },
    # Casey: Whitlow circle; Mia's mother.
    "relative@example.test": {
        "Mia Hale": F,  # her own child
        "Lily Whitlow": MIN,
        "Jordan Okafor": B,
        "Ngozi Okafor": B,
        "Edward Whitlow": F,
        "Casey Hale": F,
    },
    # Priya: Whitlow circle (and partner of Rowan); Lily and Owen's mother.
    "contributor@example.test": {
        "Lily Whitlow": F,
        "Owen Whitlow": F,
        "Mia Hale": MIN,
        "Jordan Okafor": B,
    },
    # Theo: Whitlow circle, publisher — no special genealogy rights.
    "editor@example.test": {"Lily Whitlow": MIN, "Jordan Okafor": B, "Mia Hale": MIN},
    # Reviewers and administrators see everything.
    "historian@example.test": {"Mia Hale": F, "Lily Whitlow": F, "Jordan Okafor": F},
    "adminonly@example.test": {"Mia Hale": F, "Casey Hale": F},
}

CASES = [(email, name, level) for email, row in EXPECTED.items() for name, level in row.items()]


@pytest.mark.parametrize(("email", "name", "expected"), CASES)
def test_access_matrix(family, viewer, person, email, name, expected):
    assert access_level(viewer(email), person(name)) == expected


def test_seed_tiers_are_as_designed(family, person):
    assert person("Lily Whitlow").privacy_tier == PrivacyTier.MINOR
    assert person("Mia Hale").privacy_tier == PrivacyTier.MINOR
    assert person("Casey Hale").privacy_tier == PrivacyTier.LIVING_ADULT
    assert person("Edward Whitlow").privacy_tier == PrivacyTier.LIVING_ADULT  # status unknown
    assert person("Ida Whitlow").privacy_tier == PrivacyTier.HISTORICAL  # unknown, born ~1910


@pytest.mark.parametrize("email", sorted(EXPECTED))
def test_sql_and_python_rules_agree_for_every_person(family, viewer, email):
    v = viewer(email)
    listed = set(visible_people(v).values_list("pk", flat=True))
    annotated = dict(annotate_level(Person.objects.all(), v).values_list("pk", "disclosure"))
    for p in Person.objects.all():
        level = access_level(v, p)
        assert (p.pk in listed) == (level >= Level.MINIMAL), p
        assert annotated[p.pk] == int(level), p


def test_suspended_and_anonymous_see_nothing(family, user):
    member = user("relative@example.test")
    set_status(member, User.Status.SUSPENDED, actor=None)
    member.refresh_from_db()
    for v in (Viewer.for_user(member), Viewer.anonymous()):
        assert visible_people(v).count() == 0
        assert access_level(v, Person.objects.first()) == Level.NONE


def test_member_without_any_circle_sees_living_people_only_basically(family, make_user, person):
    loner = make_user()
    v = Viewer.for_user(loner)
    assert access_level(v, person("Casey Hale")) == Level.BASIC
    assert access_level(v, person("Lily Whitlow")) == Level.PLACEHOLDER
    assert access_level(v, person("Josiah Whitlow")) == Level.FULL
