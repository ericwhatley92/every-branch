from datetime import date

import pytest

from everybranch.core.fuzzydate import (
    DatePoint,
    FuzzyDate,
    FuzzyDateError,
    Precision,
    Qualifier,
    parse,
)


@pytest.mark.parametrize(
    ("text", "qualifier", "precision", "display"),
    [
        ("June 12, 1928", Qualifier.EXACT, Precision.DAY, "June 12, 1928"),
        ("12 June 1928", Qualifier.EXACT, Precision.DAY, "June 12, 1928"),
        ("1928-06-12", Qualifier.EXACT, Precision.DAY, "June 12, 1928"),
        ("6/12/1928", Qualifier.EXACT, Precision.DAY, "June 12, 1928"),
        ("June 1928", Qualifier.EXACT, Precision.MONTH, "June 1928"),
        ("Jun. 1928", Qualifier.EXACT, Precision.MONTH, "June 1928"),
        ("1928", Qualifier.EXACT, Precision.YEAR, "1928"),
        ("circa 1928", Qualifier.ABOUT, Precision.YEAR, "about 1928"),
        ("abt 1928", Qualifier.ABOUT, Precision.YEAR, "about 1928"),
        ("c. 1928", Qualifier.ABOUT, Precision.YEAR, "about 1928"),
        ("before 1928", Qualifier.BEFORE, Precision.YEAR, "before 1928"),
        ("bef. 1928", Qualifier.BEFORE, Precision.YEAR, "before 1928"),
        ("after 1928", Qualifier.AFTER, Precision.YEAR, "after 1928"),
        ("between 1925 and 1930", Qualifier.BETWEEN, Precision.YEAR, "between 1925 and 1930"),
        ("bet 1925 & 1930", Qualifier.BETWEEN, Precision.YEAR, "between 1925 and 1930"),
        ("1925-1930", Qualifier.BETWEEN, Precision.YEAR, "between 1925 and 1930"),
        ("1920s", Qualifier.EXACT, Precision.DECADE, "the 1920s"),
        ("the 1870s", Qualifier.EXACT, Precision.DECADE, "the 1870s"),
        ("est 1850", Qualifier.ESTIMATED, Precision.YEAR, "estimated 1850"),
    ],
)
def test_parse_and_display(text, qualifier, precision, display):
    fd = parse(text)
    assert fd.qualifier == qualifier
    assert fd.precision == precision
    assert fd.display() == display
    assert fd.original_text == text


@pytest.mark.parametrize("text", ["", "unknown", "?", None])
def test_unknown(text):
    fd = parse(text)
    assert not fd.is_known
    assert fd.display() == "date unknown"
    assert fd.sort_range() == (None, None)


def test_year_only_never_invents_january_first():
    fd = parse("1928")
    assert fd.start.month is None and fd.start.day is None
    assert fd.display() == "1928"
    assert fd.sort_range() == (date(1928, 1, 1), date(1928, 12, 31))


@pytest.mark.parametrize(
    ("text", "lo", "hi"),
    [
        ("June 1928", date(1928, 6, 1), date(1928, 6, 30)),
        ("February 1900", date(1900, 2, 1), date(1900, 2, 28)),
        ("about 1928", date(1926, 1, 1), date(1930, 12, 31)),
        ("before 1928", None, date(1927, 12, 31)),
        ("after 1928", date(1929, 1, 1), None),
        ("between 1925 and 1930", date(1925, 1, 1), date(1930, 12, 31)),
        ("1920s", date(1920, 1, 1), date(1929, 12, 31)),
    ],
)
def test_sort_ranges(text, lo, hi):
    assert parse(text).sort_range() == (lo, hi)


def test_display_round_trips_through_parse():
    for text in [
        "June 12, 1928",
        "June 1928",
        "1928",
        "about 1928",
        "before 1928",
        "after 1928",
        "between 1925 and 1930",
        "the 1920s",
        "estimated 1850",
    ]:
        assert parse(parse(text).display()) == parse(text)


def test_year_only_display_for_privacy():
    assert parse("June 12, 1928").display_year_only() == "1928"
    assert parse("abt 1928").display_year_only() == "about 1928"
    assert parse("").display_year_only() == ""


@pytest.mark.parametrize(
    "text",
    ["February 30, 1900", "13/45/1900", "Smarch 1900", "between 1930 and 1925", "next Tuesday"],
)
def test_invalid_dates_are_rejected_with_a_message(text):
    with pytest.raises(FuzzyDateError):
        parse(text)


def test_columns_round_trip():
    class Row:
        pass

    for text in ["June 12, 1928", "between 1925 and 1930", "the 1920s", "", "after 1900"]:
        fd = parse(text)
        row = Row()
        for name, value in fd.to_columns("x").items():
            setattr(row, name, value)
        assert FuzzyDate.from_columns(row, "x") == fd


def test_datepoint_requires_month_for_day():
    with pytest.raises(FuzzyDateError):
        DatePoint(1900, None, 5)
