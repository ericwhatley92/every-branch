"""Possible-duplicate warnings when someone adds a relative (SPEC §34). Never merges anything."""

from everybranch.core.fuzzydate import FuzzyDate, FuzzyDateError
from everybranch.genealogy.models import Person
from everybranch.policy.people import Level, Viewer, search_condition, visible_people


def possible_duplicates(
    viewer: Viewer, given: str, surname: str, born: str = "", limit: int = 8
) -> list[Person]:
    words = [w for w in (given, surname) if w and len(w) > 1]
    if not words:
        return []
    qs = visible_people(viewer, Level.BASIC).filter(search_condition(viewer, words))
    try:
        year = FuzzyDate.parse(born).year()
    except FuzzyDateError:
        year = None
    candidates = list(qs[:50])
    if year:

        def distance(p):
            y = p.birth.year()
            return abs(y - year) if y else 50

        candidates = [p for p in candidates if distance(p) <= 10] or candidates
        candidates.sort(key=distance)
    return candidates[:limit]
