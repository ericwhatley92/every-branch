"""“The world in their lifetime” on the life page."""

from datetime import date

import pytest
from django.urls import reverse

from everybranch.core.fuzzydate import FuzzyDate
from everybranch.core.models import set_fuzzy
from everybranch.genealogy.models import Fact, FactType, LivingStatus, Place
from everybranch.genealogy.world import lifetime, regions_of
from everybranch.genealogy.world_events import EVENTS


def test_places_are_placed_in_states_and_countries():
    assert regions_of("Millbrook, Ashford County, Ohio, USA") == {"US-OH", "US"}
    assert regions_of("Austin, TX") == {"US-TX", "US"}
    assert regions_of("Charleston, West Virginia") == {"US-WV", "US"}  # not Virginia
    assert regions_of("Toronto, Ontario, Canada") == {"CAN"}
    assert regions_of("Cork, Ireland") == {"IE"}
    assert regions_of("Somewhere unknown") == set()


def test_the_events_list_is_well_formed():
    allowed = {"WORLD", "US", "GB", "IE", "CAN", "DE"}
    for item in EVENTS:
        assert 1700 < item.start <= item.end <= 2030, item
        assert item.kind in ("event", "change"), item
        assert all(r in allowed or r.startswith("US-") for r in item.regions), item


class FakeFact:
    """Just what lifetime() reads from a Fact."""

    def __init__(self, fact_type, when, place=None, preferred=True):
        self.fact_type = fact_type
        self.date = FuzzyDate.parse(when)
        self.place = place
        self.place_id = 1 if place else None
        self.is_preferred = preferred


def items(view):
    return [w for _, group in view.decades for w in group]


def test_a_life_in_texas_puts_texas_first_and_counts_ages():
    facts = [
        FakeFact(FactType.BIRTH, "1925", "Amarillo, Texas, USA"),
        FakeFact(FactType.DEATH, "1990", "Amarillo, Texas, USA"),
    ]
    view = lifetime(facts, living=False)
    texts = {w.text: w for w in items(view)}
    dust = texts["The Dust Bowl drives families from the plains"]
    assert dust.local and dust.where == "Texas" and dust.age == "aged 5"
    assert texts["The Second World War"].age == "aged 14"
    assert "The Ohio River flood" not in texts  # somewhere else
    assert "The Great Depression" in texts  # under way, and worldwide
    assert not texts["The Wall Street Crash"].local  # national: shown, but not bold
    assert all(1925 <= w.year <= 1990 or "under way" in w.age for w in items(view))
    changes = [w.text for w in view.changes]
    assert any("Moon" in t for t in [w.text for w in items(view)])
    assert not any("telephone" in t for t in changes)  # already there before 1925


def test_approximate_birth_says_about_and_no_death_shows_early_years_only():
    view = lifetime([FakeFact(FactType.BIRTH, "about 1900")], living=False)
    assert view.approximate and view.last == 1920 and view.partial
    assert any(w.age.startswith("aged about") for w in items(view))
    assert view.places == []  # nowhere known: world history only
    assert not any(w.local for w in items(view))


def test_living_people_run_to_today_and_no_birth_year_means_nothing():
    view = lifetime([FakeFact(FactType.BIRTH, "1990")], living=True, today=date(2026, 1, 1))
    assert view.last == 2026
    assert lifetime([FakeFact(FactType.DEATH, "1950")], living=False) is None


# --- on the life page -------------------------------------------------------------------
@pytest.fixture
def harold(family, person):
    return person("Harold Whitlow")


def page(client, user, who, email="historian@example.test"):
    client.force_login(user(email))
    return client.get(reverse("genealogy:person", args=[who.pk])).content.decode()


def test_life_page_shows_the_world_and_follows_corrections(client, user, harold):
    birth = Fact.objects.get(person=harold, fact_type=FactType.BIRTH, is_preferred=True)
    set_fuzzy(birth, FuzzyDate.parse("1923"))
    birth.place = Place.objects.create(name="Millbrook", full_name="Millbrook, Ohio, USA")
    birth.save()
    html = page(client, user, harold)
    assert "The world in their lifetime" in html
    assert "The Ohio River flood" in html and "aged 14" in html

    # Change the birth year and place: the section follows.
    set_fuzzy(birth, FuzzyDate.parse("1903"))
    birth.place = Place.objects.create(name="Galveston", full_name="Galveston, Texas, USA")
    birth.save()
    Fact.objects.filter(person=harold).exclude(pk=birth.pk).update(place=None)
    html = page(client, user, harold)
    assert "The Dust Bowl" in html and "The Ohio River flood" not in html
    assert "aged 44" in html  # the Texas City disaster, 1947


def test_not_shown_without_full_access(client, user, family, person):
    from everybranch.genealogy.presenters import person_profile
    from everybranch.policy.people import Level, Viewer

    lily = person("Lily Whitlow")
    viewer = Viewer.for_user(user("relative@example.test"))
    profile = person_profile(viewer, lily)
    assert profile.level < Level.FULL and profile.world is None


def test_not_shown_without_a_birth_year(client, user, harold):
    harold.living_status = LivingStatus.DECEASED
    harold.save()
    Fact.objects.filter(person=harold, fact_type__in=[FactType.BIRTH, FactType.BAPTISM]).delete()
    assert "The world in their lifetime" not in page(client, user, harold)
