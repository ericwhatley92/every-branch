"""Approximate historical dates (SPEC §16).

A FuzzyDate keeps exactly what is known: a qualifier (about, before, between...), a precision
(day, month, year, decade), and only the date parts that were actually stated. It never invents
a January 1st. For sorting and filtering it derives an inclusive range ``(lo, hi)`` of possible
calendar dates; that range is never shown to people.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum


class Qualifier(StrEnum):
    EXACT = "exact"
    ABOUT = "about"
    ESTIMATED = "estimated"
    BEFORE = "before"
    AFTER = "after"
    BETWEEN = "between"
    UNKNOWN = "unknown"


class Precision(StrEnum):
    DAY = "day"
    MONTH = "month"
    YEAR = "year"
    DECADE = "decade"


ABOUT_MARGIN_YEARS = 2

MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
MONTHS.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if name})
MONTHS["sept"] = 9


class FuzzyDateError(ValueError):
    pass


@dataclass(frozen=True)
class DatePoint:
    """One stated date: year always; month/day only if known."""

    year: int
    month: int | None = None
    day: int | None = None
    decade: bool = False

    def __post_init__(self):
        if not 1 <= self.year <= 9999:
            raise FuzzyDateError("Year must be between 1 and 9999.")
        if self.month is not None and not 1 <= self.month <= 12:
            raise FuzzyDateError("Month must be between 1 and 12.")
        if self.day is not None:
            if self.month is None:
                raise FuzzyDateError("A day needs a month.")
            if not 1 <= self.day <= calendar.monthrange(self.year, self.month)[1]:
                raise FuzzyDateError("That day doesn't exist in that month.")

    @property
    def precision(self) -> Precision:
        if self.decade:
            return Precision.DECADE
        if self.day is not None:
            return Precision.DAY
        if self.month is not None:
            return Precision.MONTH
        return Precision.YEAR

    def bounds(self) -> tuple[date, date]:
        if self.decade:
            return date(self.year, 1, 1), date(min(self.year + 9, 9999), 12, 31)
        if self.month is None:
            return date(self.year, 1, 1), date(self.year, 12, 31)
        if self.day is None:
            last = calendar.monthrange(self.year, self.month)[1]
            return date(self.year, self.month, 1), date(self.year, self.month, last)
        exact = date(self.year, self.month, self.day)
        return exact, exact

    def display(self) -> str:
        if self.decade:
            return f"the {self.year}s"
        if self.month is None:
            return str(self.year)
        month = calendar.month_name[self.month]
        if self.day is None:
            return f"{month} {self.year}"
        return f"{month} {self.day}, {self.year}"


@dataclass(frozen=True)
class FuzzyDate:
    qualifier: Qualifier = Qualifier.UNKNOWN
    start: DatePoint | None = None
    end: DatePoint | None = None  # only for BETWEEN
    original_text: str = field(default="", compare=False)

    def __post_init__(self):
        if self.qualifier == Qualifier.UNKNOWN:
            if self.start or self.end:
                raise FuzzyDateError("An unknown date can't have date parts.")
        elif self.start is None:
            raise FuzzyDateError("A date needs at least a year.")
        if self.qualifier == Qualifier.BETWEEN:
            if self.end is None:
                raise FuzzyDateError("'Between' needs two dates.")
            if self.end.bounds()[1] < self.start.bounds()[0]:
                raise FuzzyDateError("The second date is earlier than the first.")
        elif self.end is not None:
            raise FuzzyDateError("Only 'between' dates have a second date.")

    # --- construction -------------------------------------------------------------------
    @classmethod
    def unknown(cls) -> FuzzyDate:
        return cls()

    @classmethod
    def parse(cls, text: str | None) -> FuzzyDate:
        return parse(text)

    # --- derived values -----------------------------------------------------------------
    @property
    def is_known(self) -> bool:
        return self.qualifier != Qualifier.UNKNOWN

    @property
    def precision(self) -> Precision | None:
        return self.start.precision if self.start else None

    def sort_range(self) -> tuple[date | None, date | None]:
        """Inclusive (lo, hi) of possible dates; None means open-ended."""
        q, s = self.qualifier, self.start
        if q == Qualifier.UNKNOWN or s is None:
            return None, None
        lo, hi = s.bounds()
        if q in (Qualifier.ABOUT, Qualifier.ESTIMATED):
            return (
                _shift_years(lo, -ABOUT_MARGIN_YEARS),
                _shift_years(hi, ABOUT_MARGIN_YEARS),
            )
        if q == Qualifier.BEFORE:
            return None, date.fromordinal(max(lo.toordinal() - 1, 1))
        if q == Qualifier.AFTER:
            return date.fromordinal(hi.toordinal() + 1), None
        if q == Qualifier.BETWEEN:
            return lo, self.end.bounds()[1]
        return lo, hi

    def sort_key(self) -> date | None:
        lo, hi = self.sort_range()
        return lo or hi

    def year(self) -> int | None:
        return self.start.year if self.start else None

    # --- display ------------------------------------------------------------------------
    def display(self) -> str:
        q, s = self.qualifier, self.start
        if q == Qualifier.UNKNOWN or s is None:
            return "date unknown"
        text = s.display()
        return {
            Qualifier.EXACT: text,
            Qualifier.ABOUT: f"about {text}",
            Qualifier.ESTIMATED: f"estimated {text}",
            Qualifier.BEFORE: f"before {text}",
            Qualifier.AFTER: f"after {text}",
            Qualifier.BETWEEN: f"between {text} and {self.end.display() if self.end else ''}",
        }[q]

    def display_year_only(self) -> str:
        """Reduced precision for privacy (e.g. living relatives): never more than a year."""
        q, s = self.qualifier, self.start
        if q == Qualifier.UNKNOWN or s is None:
            return ""
        reduced = FuzzyDate(
            qualifier=q,
            start=DatePoint(s.year, decade=s.decade),
            end=DatePoint(self.end.year, decade=self.end.decade) if self.end else None,
        )
        return reduced.display()

    def __str__(self) -> str:
        return self.display()

    # --- storage ------------------------------------------------------------------------
    def to_columns(self, prefix: str = "date") -> dict:
        s, e = self.start, self.end
        lo, hi = self.sort_range()
        return {
            f"{prefix}_qualifier": self.qualifier.value,
            f"{prefix}_precision": self.precision.value if self.precision else "",
            f"{prefix}_year": s.year if s else None,
            f"{prefix}_month": s.month if s else None,
            f"{prefix}_day": s.day if s else None,
            f"{prefix}_year2": e.year if e else None,
            f"{prefix}_month2": e.month if e else None,
            f"{prefix}_day2": e.day if e else None,
            f"{prefix}_text": self.original_text[:100],  # the column's length
            f"{prefix}_sort_lo": lo,
            f"{prefix}_sort_hi": hi,
        }

    @classmethod
    def from_columns(cls, obj, prefix: str = "date") -> FuzzyDate:
        def get(name):
            return getattr(obj, f"{prefix}_{name}")

        qualifier = Qualifier(get("qualifier") or Qualifier.UNKNOWN)
        if qualifier == Qualifier.UNKNOWN or get("year") is None:
            return cls(original_text=get("text") or "")
        decade = get("precision") == Precision.DECADE
        start = DatePoint(get("year"), get("month"), get("day"), decade=decade)
        end = None
        if get("year2") is not None:
            end = DatePoint(get("year2"), get("month2"), get("day2"), decade=decade)
        return cls(qualifier=qualifier, start=start, end=end, original_text=get("text") or "")


def _shift_years(d: date, years: int) -> date:
    year = min(max(d.year + years, 1), 9999)
    day = min(d.day, calendar.monthrange(year, d.month)[1])
    return date(year, d.month, day)


# --- parsing ------------------------------------------------------------------------------
_PREFIXES = [
    (
        re.compile(r"^(?:abt\.?|about|circa|ca\.?|c\.|approx\.?|approximately|~)\s*", re.I),
        Qualifier.ABOUT,
    ),
    (re.compile(r"^(?:est\.?|estimated)\s+", re.I), Qualifier.ESTIMATED),
    (re.compile(r"^(?:bef\.?|before)\s+", re.I), Qualifier.BEFORE),
    (re.compile(r"^(?:aft\.?|after)\s+", re.I), Qualifier.AFTER),
]
_BETWEEN = re.compile(r"^(?:bet\.?|btw\.?|between)\s+(.+?)\s+(?:and|&|-)\s+(.+)$", re.I)
_YEAR_RANGE = re.compile(r"^(\d{3,4})\s*(?:-|–|to)\s*(\d{3,4})$", re.I)
_ISO = re.compile(r"^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?$")
_US = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_YEAR = re.compile(r"^(\d{3,4})$")
_DECADE = re.compile(r"^(?:the\s+)?(\d{3})0'?s$", re.I)
_MONTH_YEAR = re.compile(r"^([a-z]+)\.?,?\s+(\d{3,4})$", re.I)
_DAY_MONTH_YEAR = re.compile(r"^(\d{1,2})\s+([a-z]+)\.?,?\s+(\d{3,4})$", re.I)
_MONTH_DAY_YEAR = re.compile(r"^([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{3,4})$", re.I)


def _month(name: str) -> int:
    try:
        return MONTHS[name.lower().rstrip(".")]
    except KeyError as exc:
        raise FuzzyDateError(f"I don't recognise the month “{name}”.") from exc


def parse_point(text: str) -> DatePoint:
    t = text.strip().rstrip(".").strip()
    if m := _YEAR.match(t):
        return DatePoint(int(m[1]))
    if m := _DECADE.match(t):
        return DatePoint(int(m[1]) * 10, decade=True)
    if m := _ISO.match(t):
        return DatePoint(int(m[1]), int(m[2]), int(m[3]) if m[3] else None)
    if m := _US.match(t):
        return DatePoint(int(m[3]), int(m[1]), int(m[2]))
    if m := _MONTH_YEAR.match(t):
        return DatePoint(int(m[2]), _month(m[1]))
    if m := _DAY_MONTH_YEAR.match(t):
        return DatePoint(int(m[3]), _month(m[2]), int(m[1]))
    if m := _MONTH_DAY_YEAR.match(t):
        return DatePoint(int(m[3]), _month(m[1]), int(m[2]))
    raise FuzzyDateError(f"I couldn't understand the date “{text.strip()}”.")


def parse(text: str | None) -> FuzzyDate:
    """Parse common genealogy date phrasings, e.g. 'abt 1928', 'June 1928', 'bet 1925 and 1930'."""
    original = (text or "").strip()
    t = re.sub(r"\s+", " ", original)
    if not t or t.lower() in {"unknown", "?", "unk", "n/a"}:
        return FuzzyDate(original_text=original)
    if m := _BETWEEN.match(t):
        return FuzzyDate(Qualifier.BETWEEN, parse_point(m[1]), parse_point(m[2]), original)
    if m := _YEAR_RANGE.match(t):
        return FuzzyDate(Qualifier.BETWEEN, DatePoint(int(m[1])), DatePoint(int(m[2])), original)
    for pattern, qualifier in _PREFIXES:
        if m := pattern.match(t):
            return FuzzyDate(qualifier, parse_point(t[m.end() :]), None, original)
    return FuzzyDate(Qualifier.EXACT, parse_point(t), None, original)
