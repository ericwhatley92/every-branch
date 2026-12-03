"""“The world in their lifetime” on a life page: general history from the person's birth to
their death, starting with what happened where they lived.

Worked out from the life events the viewer may see (``presenters._timeline``'s facts), every
time the page is shown, so it follows corrections to dates and places straight away. Nothing
here is a claim about the person: it is general history placed beside their life.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .models import FactType
from .world_events import EVENTS, Happening

START_TYPES = (FactType.BIRTH, FactType.BAPTISM)
END_TYPES = (FactType.DEATH, FactType.BURIAL)
# Without a death date (and not living), show only their early years: never guess a lifespan.
EARLY_YEARS = 20

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}  # fmt: skip
COUNTRIES = {
    "US": ("United States", r"united states|u\.s\.a\.?|\busa\b|\bamerica\b"),
    "GB": ("Britain", r"england|scotland|wales|united kingdom|great britain|\buk\b|britain"),
    "IE": ("Ireland", r"\bireland\b|\beire\b"),
    "CAN": ("Canada", r"\bcanada\b"),
    "DE": ("Germany", r"germany|deutschland|prussia"),
}


def regions_of(place_text: str) -> set[str]:
    """Region codes a place is in, e.g. "Millbrook, Ashford County, Ohio, USA" ->
    {"US-OH", "US"}. Unrecognised places give an empty set."""
    text = place_text.lower()
    found = set()
    for code, name in US_STATES.items():
        # "Ohio" (not "West Virginia" for "Virginia"), or a ", OH" abbreviation.
        named = re.search(rf"(?<!west )\b{re.escape(name.lower())}\b", text)
        if named or re.search(rf",\s*{code.lower()}\b(?!\w)", text):
            found.add(f"US-{code}")
    if found:
        found.add("US")
    for code, (_, pattern) in COUNTRIES.items():
        if re.search(pattern, text):
            found.add(code)
    if "CAN" in found and "US-CA" in found and "california" not in text:
        found.discard("US-CA")  # ", CA" after Canada means Canada
    return found


def region_label(code: str) -> str:
    if code.startswith("US-"):
        return US_STATES[code[3:]]
    return COUNTRIES[code][0] if code in COUNTRIES else "the world"


@dataclass
class WorldItem:
    year: int
    end: int
    text: str
    kind: str
    where: str  # "Ohio", "United States" or "" for the world
    age: str  # "aged about 12", "before they were born", ...
    local: bool


@dataclass
class WorldView:
    first: int
    last: int
    approximate: bool
    partial: str  # why only part of their life is shown ("" when all of it)
    places: list[str]
    decades: list[tuple[str, list[WorldItem]]] = field(default_factory=list)
    changes: list[WorldItem] = field(default_factory=list)


def _year(fact) -> int | None:
    return fact.date.year() if fact is not None and fact.date.is_known else None


def _first(facts, types):
    for fact_type in types:
        group = [f for f in facts if f.fact_type == fact_type and _year(f)]
        if group:
            return next((f for f in group if f.is_preferred), group[0])
    return None


def lifetime(facts, living: bool, today: date | None = None) -> WorldView | None:
    """``facts``: the person's life events the viewer may see. None without a birth year."""
    today = today or date.today()
    start = _first(facts, START_TYPES)
    born = _year(start)
    if born is None:
        return None
    end_fact = _first(facts, END_TYPES)
    partial = ""
    if _year(end_fact):
        last = _year(end_fact)
    elif living:
        last = today.year
    else:
        last = min(born + EARLY_YEARS, today.year)
        partial = "Only their early years are shown. Add when they died to see the rest."
    approximate = start.fact_type != FactType.BIRTH or start.date.qualifier != "exact"

    regions: set[str] = set()
    places = []
    for fact in facts:
        if fact.place_id:
            text = str(fact.place)
            regions |= regions_of(text)
            if text not in places:
                places.append(text)
    # Places we can't place (or none at all): world history only.

    # The most local level we know: their state, or else their country.
    nearest = {r for r in regions if r.startswith("US-")} or regions

    def describe(item: Happening) -> WorldItem:
        local = [r for r in item.regions if r in regions]
        where = region_label(local[0]) if local and local[0] != "WORLD" else ""
        if item.start < born:
            age = "under way at their birth"
        else:
            years = item.start - born
            about = "about " if approximate else ""
            age = "the year they were born" if years == 0 else f"aged {about}{years}"
        return WorldItem(
            item.start,
            item.end,
            item.text,
            item.kind,
            where,
            age,
            local=any(r in nearest for r in local),
        )

    chosen = []
    for item in EVENTS:
        if item.end < born or item.start > last:
            continue
        if item.start < born and item.kind == "change":
            continue  # it was already there: not something that changed in their life
        if "WORLD" in item.regions or any(r in regions for r in item.regions):
            chosen.append(describe(item))
    chosen.sort(key=lambda w: (w.year, not w.local))

    view = WorldView(born, last, approximate, partial, places)
    view.changes = [w for w in chosen if w.kind == "change"]
    by_decade: dict[str, list[WorldItem]] = {}
    for w in chosen:
        if w.kind == "event":
            by_decade.setdefault(f"{max(w.year, born) // 10 * 10}s", []).append(w)
    view.decades = list(by_decade.items())
    return view if (view.decades or view.changes) else None
