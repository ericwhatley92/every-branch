"""Maintenance of cached person summaries, privacy tiers and circle coverage."""

from datetime import date

from django.db import transaction
from django.utils import timezone

from everybranch.core.fuzzydate import FuzzyDate
from everybranch.core.models import set_fuzzy

from . import graph
from .models import (
    Circle,
    CircleManualEntry,
    Fact,
    FactType,
    LivingStatus,
    ParentChild,
    Person,
    PersonCircle,
    PrivacyTier,
    ReviewStatus,
)

ADULT_AGE = 18
HISTORICAL_AGE = 100
PARENT_AGE_FOR_MINOR_GUESS = 45


def _years_ago(today: date, years: int) -> date:
    try:
        return today.replace(year=today.year - years)
    except ValueError:  # Feb 29
        return today.replace(year=today.year - years, day=28)


def _preferred(facts, fact_type):
    matching = [f for f in facts if f.fact_type == fact_type]
    for fact in matching:
        if fact.is_preferred:
            return fact
    return matching[0] if matching else None


def compute_tier(person: Person, today: date | None = None) -> str:
    """ADR-0002 tiers, computed conservatively from cached birth/death columns."""
    today = today or timezone.localdate()
    if person.living_status == LivingStatus.DECEASED or person.has_death_record:
        return PrivacyTier.HISTORICAL
    lo, hi = person.birth_sort_lo, person.birth_sort_hi
    if person.living_status == LivingStatus.UNKNOWN:
        latest = hi or lo
        if latest and latest < _years_ago(today, HISTORICAL_AGE):
            return PrivacyTier.HISTORICAL
    # Plausibly living from here on.
    if hi is not None:
        return PrivacyTier.MINOR if hi > _years_ago(today, ADULT_AGE) else PrivacyTier.LIVING_ADULT
    if lo is not None:
        return PrivacyTier.MINOR if lo > _years_ago(today, ADULT_AGE) else PrivacyTier.LIVING_ADULT
    # No birth date at all: if a parent was born recently enough, assume a child.
    parent_births = (
        ParentChild.objects.filter(child=person, review_status=ReviewStatus.ACCEPTED)
        .exclude(parent__birth_sort_lo=None)
        .values_list("parent__birth_sort_lo", flat=True)
    )
    youngest = max(parent_births, default=None)
    if youngest and youngest > _years_ago(today, PARENT_AGE_FOR_MINOR_GUESS):
        return PrivacyTier.MINOR
    return PrivacyTier.LIVING_ADULT


def known_as(preferred, names) -> str:
    """The preferred name with the first nickname in quotes after the first name, e.g.
    Hannah “Nan” Whitlow. Blank if there's no nickname, or it's just the first name again."""
    from .models import NameType

    nick = next(
        (n.given.strip() for n in names if n.name_type == NameType.NICKNAME and n.given.strip()),
        "",
    )
    if not preferred or not nick or nick.lower() == (preferred.given or "").strip().lower():
        return ""
    parts = [preferred.prefix, preferred.given, f"“{nick}”", preferred.middle, preferred.surname]
    text = " ".join(p for p in parts if p)
    return f"{text}, {preferred.suffix}" if preferred.suffix else text


def refresh_person(person: Person, today: date | None = None) -> Person:
    """Recompute cached display/sort/search/privacy columns from names and accepted facts."""
    names = list(person.names.all())
    preferred = next((n for n in names if n.is_preferred), names[0] if names else None)
    facts = list(person.facts.filter(review_status=ReviewStatus.ACCEPTED).select_related("place"))
    birth = _preferred(facts, FactType.BIRTH) or _preferred(facts, FactType.BAPTISM)
    death = _preferred(facts, FactType.DEATH)

    person.display_name = preferred.full() if preferred else "Unnamed person"
    person.known_as = known_as(preferred, names)
    person.given_name = (preferred.given if preferred else "") or person.display_name
    surname = (preferred.surname if preferred else "") or "~"
    person.sort_name = f"{surname} {preferred.given if preferred else ''}".lower().strip()
    set_fuzzy(person, birth.date if birth else FuzzyDate.unknown(), "birth")
    set_fuzzy(person, death.date if death else FuzzyDate.unknown(), "death")
    person.birth_place = str(birth.place) if birth and birth.place else ""
    person.death_place = str(death.place) if death and death.place else ""
    person.has_death_record = any(f.fact_type in (FactType.DEATH, FactType.BURIAL) for f in facts)
    person.privacy_tier = compute_tier(person, today)

    birth_year = str(person.birth.year() or "")
    full_terms = {person.display_name, birth_year, str(person.death.year() or "")}
    for name in names:
        full_terms.update({name.full(), name.given, name.middle, name.surname})
    for fact in facts:
        if fact.place:
            full_terms.add(str(fact.place))
    person.search_full = " | ".join(sorted(t.lower() for t in full_terms if t))
    person.search_basic = " | ".join(t.lower() for t in (person.display_name, birth_year) if t)
    person.search_minimal = person.given_name.lower()
    person.save()
    return person


def refresh_all(today: date | None = None) -> None:
    people = list(Person.objects.all())
    for person in people:
        refresh_person(person, today)
    # Second pass: tiers that depend on parents' cached birth dates.
    for person in Person.objects.filter(birth_sort_lo=None, birth_sort_hi=None):
        tier = compute_tier(person, today)
        if tier != person.privacy_tier:
            Person.objects.filter(pk=person.pk).update(privacy_tier=tier)


def refresh_tiers(today: date | None = None) -> int:
    """Daily job: people cross the 18- and 100-year boundaries over time."""
    changed = 0
    for person in Person.objects.all():
        tier = compute_tier(person, today)
        if tier != person.privacy_tier:
            Person.objects.filter(pk=person.pk).update(privacy_tier=tier)
            changed += 1
    return changed


def coverage_ids(circle: Circle) -> set:
    if circle.covers_everyone:
        ids = set(Person.objects.values_list("id", flat=True))
    else:
        anchors = set(circle.anchors.values_list("id", flat=True))
        ids = anchors | graph.descendant_ids(anchors)
        if circle.include_partners:
            ids |= graph.partner_ids(ids)
    for entry in circle.manual_entries.all():
        if entry.mode == CircleManualEntry.Mode.INCLUDE:
            ids.add(entry.person_id)
        else:
            ids.discard(entry.person_id)
    return ids


@transaction.atomic
def recompute_coverage(circles=None) -> None:
    for circle in circles if circles is not None else Circle.objects.all():
        PersonCircle.objects.filter(circle=circle).delete()
        PersonCircle.objects.bulk_create(
            [PersonCircle(circle=circle, person_id=pid) for pid in coverage_ids(circle)]
        )


def accepted_facts(person: Person):
    return Fact.objects.filter(person=person, review_status=ReviewStatus.ACCEPTED)
