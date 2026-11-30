"""GEDCOM import (Editor's Desk → Import GEDCOM), for family historians.

1. **Parse** a GEDCOM 5.5/5.5.1 file into people and families (``parse``).
2. **Preview**: for each person, suggest matching someone already in the archive (the same
   duplicate check used when adding a relative); the historian decides per person — add as
   new, match to an existing person, or skip.
3. **Import**: the historian's confirmation is the review. Everything imported is marked
   *unverified* and cited to the GEDCOM file as its source, so nobody mistakes it for checked
   fact. Living people get the usual privacy tiers; nothing is published.
4. **Undo** retracts everything the import created (like reversing an approval): facts and
   relationships are retracted and people it created are hidden. Nothing is deleted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from django.db import transaction

from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.core.fuzzydate import FuzzyDate, FuzzyDateError
from everybranch.core.models import set_fuzzy
from everybranch.evidence.models import Citation, Source, SourceType

from . import integrity
from .models import (
    Confidence,
    Fact,
    FactType,
    LivingStatus,
    NameType,
    ParentChild,
    ParentKind,
    Person,
    PersonName,
    Place,
    ReviewStatus,
    Sex,
    Union,
    UnionKind,
    UnionStatus,
    Visibility,
)

MAX_BYTES = 10 * 1024 * 1024
MAX_PEOPLE = 5000
LINE = re.compile(r"^\s*(\d+)\s+(@[^@]+@\s+)?(\S+)\s?(.*)$")

INDIVIDUAL_EVENTS = {
    "BIRT": FactType.BIRTH,
    "CHR": FactType.BAPTISM,
    "BAPM": FactType.BAPTISM,
    "DEAT": FactType.DEATH,
    "BURI": FactType.BURIAL,
    "OCCU": FactType.OCCUPATION,
    "RESI": FactType.RESIDENCE,
    "EDUC": FactType.EDUCATION,
    "GRAD": FactType.GRADUATION,
    "EMIG": FactType.EMIGRATION,
    "IMMI": FactType.IMMIGRATION,
    "NATU": FactType.OTHER,
    "RETI": FactType.RETIREMENT,
    "RELI": FactType.RELIGIOUS,
    "ADOP": FactType.ADOPTION,
    "EVEN": FactType.OTHER,
}
FAMILY_EVENTS = {"MARR": FactType.MARRIAGE, "DIV": FactType.DIVORCE}
SINGULAR = {FactType.BIRTH, FactType.BAPTISM, FactType.DEATH, FactType.BURIAL, FactType.ADOPTION}


class ImportError_(Exception):
    """A file we can't import (named to avoid shadowing the builtin)."""


# --- parsing ---------------------------------------------------------------------------------
@dataclass
class GPerson:
    xref: str
    names: list[dict] = field(default_factory=list)  # {given, surname, type}
    sex: str = Sex.UNKNOWN
    events: list[dict] = field(default_factory=list)  # {type, date, place, value}
    famc: list[tuple[str, str]] = field(default_factory=list)  # (family xref, pedigree)
    note: str = ""

    def name(self) -> dict:
        return self.names[0] if self.names else {"given": "", "surname": "", "type": "birth"}

    def event(self, fact_type) -> dict | None:
        return next((e for e in self.events if e["type"] == fact_type), None)


@dataclass
class GFamily:
    xref: str
    husband: str = ""
    wife: str = ""
    children: list[str] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)


def _records(text: str):
    """Yield (level, xref, tag, value) with CONT/CONC folded into the previous value."""
    out: list[list] = []
    for raw in text.splitlines():
        m = LINE.match(raw.lstrip("﻿"))
        if not m:
            continue
        level, xref, tag, value = int(m[1]), (m[2] or "").strip(), m[3].upper(), m[4]
        if tag in ("CONT", "CONC") and out:
            out[-1][3] += ("\n" if tag == "CONT" else "") + value
            continue
        out.append([level, xref, tag, value])
    return out


def _name(value: str) -> dict:
    """ "John /Smith/ Jr" → given "John", surname "Smith"."""
    m = re.match(r"^(.*?)/(.*?)/(.*)$", value)
    if m:
        given, surname = m[1].strip(), m[2].strip()
    else:
        given, surname = value.strip(), ""
    return {"given": given, "surname": surname, "type": "birth"}


def parse(text: str) -> tuple[dict[str, GPerson], dict[str, GFamily]]:
    people: dict[str, GPerson] = {}
    families: dict[str, GFamily] = {}
    current = None  # GPerson | GFamily
    event = None
    name = None
    for level, xref, tag, value in _records(text):
        if level == 0:
            event = name = None
            if tag == "INDI" and xref:
                current = people.setdefault(xref, GPerson(xref))
            elif tag == "FAM" and xref:
                current = families.setdefault(xref, GFamily(xref))
            else:
                current = None
            if len(people) > MAX_PEOPLE:
                raise ImportError_(f"This file has more than {MAX_PEOPLE} people.")
            continue
        if current is None:
            continue
        if isinstance(current, GPerson):
            if level == 1:
                event = name = None
                if tag == "NAME":
                    name = _name(value)
                    current.names.append(name)
                elif tag == "SEX":
                    current.sex = {"M": Sex.MALE, "F": Sex.FEMALE}.get(
                        value.strip()[:1], Sex.UNKNOWN
                    )
                elif tag in INDIVIDUAL_EVENTS:
                    event = {
                        "type": INDIVIDUAL_EVENTS[tag],
                        "date": "",
                        "place": "",
                        "value": value.strip() if tag in ("OCCU", "EDUC", "RELI", "EVEN") else "",
                    }
                    current.events.append(event)
                elif tag == "FAMC":
                    current.famc.append((value.strip(), "birth"))
                elif tag == "NOTE" and not value.startswith("@"):
                    current.note = (current.note + "\n" + value).strip()
            elif level == 2 and name is not None and tag == "TYPE":
                kind = value.strip().lower()
                name["type"] = (
                    "married"
                    if "marr" in kind
                    else ("nickname" if "nick" in kind or "aka" in kind else "birth")
                )
            elif level == 2 and name is not None and tag in ("GIVN", "SURN") and value.strip():
                name["given" if tag == "GIVN" else "surname"] = value.strip()
            elif level == 2 and event is not None and tag in ("DATE", "PLAC"):
                event["date" if tag == "DATE" else "place"] = value.strip()
            elif level == 2 and tag == "PEDI" and current.famc:
                fam, _ = current.famc[-1]
                current.famc[-1] = (fam, value.strip().lower())
        else:
            if level == 1:
                event = None
                if tag == "HUSB":
                    current.husband = value.strip()
                elif tag == "WIFE":
                    current.wife = value.strip()
                elif tag == "CHIL":
                    current.children.append(value.strip())
                elif tag in FAMILY_EVENTS:
                    event = {"type": FAMILY_EVENTS[tag], "date": "", "place": "", "value": ""}
                    current.events.append(event)
            elif level == 2 and event is not None and tag in ("DATE", "PLAC"):
                event["date" if tag == "DATE" else "place"] = value.strip()
    if not people:
        raise ImportError_("We couldn't find anyone in this file. Is it a GEDCOM (.ged) file?")
    return people, families


def read_upload(uploaded) -> str:
    if uploaded.size > MAX_BYTES:
        raise ImportError_("That file is larger than 10 MB.")
    data = uploaded.read()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ImportError_("We couldn't read that file's text.")


# --- serialising for the preview (stored on the import record) -------------------------------
def to_data(people, families) -> dict:
    return {
        "people": {x: p.__dict__ for x, p in people.items()},
        "families": {x: f.__dict__ for x, f in families.items()},
    }


def from_data(data) -> tuple[dict[str, GPerson], dict[str, GFamily]]:
    people = {}
    for x, p in data["people"].items():
        p = dict(p)
        p["famc"] = [tuple(pair) for pair in p.get("famc", [])]
        people[x] = GPerson(**p)
    families = {x: GFamily(**f) for x, f in data["families"].items()}
    return people, families


def _clean_date(text: str) -> str:
    """GEDCOM dates mostly read as-is ("ABT 1890", "BET 1885 AND 1890", "12 MAR 1890").
    Calendar escapes (@#DJULIAN@) and "(phrases)" are dropped; "CAL"/"EST" become "about"."""
    t = re.sub(r"@#D[A-Z ]+@", "", text or "").strip()
    t = re.sub(r"\(.*?\)", "", t).strip()
    t = re.sub(r"^(CAL|EST)\b", "abt", t, flags=re.I)
    t = re.sub(r"^INT\b", "", t, flags=re.I).strip()
    return t


def fuzzy(text: str) -> FuzzyDate:
    try:
        return FuzzyDate.parse(_clean_date(text))
    except FuzzyDateError:
        return FuzzyDate.parse("")


def summary_line(p: GPerson) -> dict:
    n = p.name()
    birth, death = p.event(FactType.BIRTH), p.event(FactType.DEATH)
    return {
        "xref": p.xref,
        "name": " ".join(x for x in (n["given"], n["surname"]) if x) or "(no name)",
        "given": n["given"],
        "surname": n["surname"],
        "born": _clean_date(birth["date"]) if birth else "",
        "died": _clean_date(death["date"]) if death else "",
        "has_death": death is not None,
    }


# --- import ----------------------------------------------------------------------------------
def _living_status(p: GPerson) -> str:
    if p.event(FactType.DEATH) or p.event(FactType.BURIAL):
        return LivingStatus.DECEASED
    birth = p.event(FactType.BIRTH)
    year = fuzzy(birth["date"]).year() if birth else None
    if year and year < 1910:
        return LivingStatus.DECEASED  # born more than ~115 years ago
    return LivingStatus.UNKNOWN if not year else LivingStatus.LIVING


def _place(cache: dict, text: str):
    text = (text or "").strip()[:400]
    if not text:
        return None
    if text not in cache:
        cache[text] = Place.objects.filter(full_name__iexact=text).first() or Place.objects.create(
            name=text.split(",")[0].strip()[:200], full_name=text
        )
    return cache[text]


@transaction.atomic
def run_import(imp, user, decisions: dict[str, str]) -> dict:
    """``decisions``: xref → "new" | "skip" | <existing person uuid>. Returns created ids."""
    from .services import recompute_coverage, refresh_person

    people, families = from_data(imp.data)
    source = Source.objects.create(
        title=f"GEDCOM file “{imp.filename}” imported {imp.created_at:%Y-%m-%d} (unverified)",
        source_type=SourceType.ONLINE_TREE,
        derivation="derivative",
        notes="Imported records are unverified until checked against original sources.",
    )
    created = {
        "people": [],
        "facts": [],
        "links": [],
        "unions": [],
        "names": [],
        "source": str(source.pk),
    }
    persons: dict[str, Person] = {}
    places: dict = {}

    def cite(**target):
        Citation.objects.create(source=source, detail="From the imported GEDCOM file", **target)

    def add_fact(person=None, union=None, ev=None):
        fact = Fact(
            person=person,
            union=union,
            fact_type=ev["type"],
            value=(ev.get("value") or "")[:300],
            confidence=Confidence.UNVERIFIED,
            place=_place(places, ev.get("place", "")),
            # One preferred fact per person (or partnership) and type — a second residence or
            # occupation in the file is kept as an additional, non-preferred fact.
            is_preferred=not Fact.objects.filter(
                person=person, union=union, fact_type=ev["type"], is_preferred=True
            ).exists(),
        )
        set_fuzzy(fact, fuzzy(ev.get("date", "")))
        fact.save()
        cite(fact=fact)
        created["facts"].append(str(fact.pk))

    for xref, p in people.items():
        choice = decisions.get(xref, "new")
        if choice == "skip":
            continue
        if choice != "new":
            existing = Person.objects.filter(pk=choice).first()
            if existing is not None:
                from .merge import resolve

                existing = resolve(existing)  # a merged duplicate → the record it became
            if existing:
                persons[xref] = existing  # matched: add only what's new about them
                continue
        person = Person.objects.create(
            living_status=_living_status(p),
            sex=p.sex,
            summary=p.note[:500],
            visibility=Visibility.MEMBERS,
        )
        persons[xref] = person
        created["people"].append(str(person.pk))
        for i, n in enumerate(p.names or [{"given": "", "surname": "", "type": "birth"}]):
            name = PersonName.objects.create(
                person=person,
                given=n["given"][:150],
                surname=n["surname"][:150],
                name_type={"married": NameType.MARRIED, "nickname": NameType.NICKNAME}.get(
                    n.get("type"), NameType.BIRTH
                ),
                is_preferred=i == 0,
                confidence=Confidence.UNVERIFIED,
                sort_order=i,
            )
            created["names"].append(str(name.pk))
    for xref, p in people.items():
        person = persons.get(xref)
        if person is None:
            continue
        matched = str(person.pk) not in created["people"]
        for ev in p.events:
            if (
                matched
                and ev["type"] in SINGULAR
                and Fact.objects.filter(
                    person=person, fact_type=ev["type"], review_status=ReviewStatus.ACCEPTED
                ).exists()
            ):
                continue  # the archive already has this; don't add a competing claim silently
            add_fact(person=person, ev=ev)

    for fam in families.values():
        a, b = persons.get(fam.husband), persons.get(fam.wife)
        union = None
        if a and b and a.pk != b.pk:
            union = Union.objects.filter(
                partner_a__in=[a, b], partner_b__in=[a, b], review_status=ReviewStatus.ACCEPTED
            ).first()
            if union is None:
                union = Union.objects.create(
                    partner_a=a,
                    partner_b=b,
                    kind=UnionKind.MARRIAGE,
                    status=UnionStatus.DIVORCED
                    if any(e["type"] == FactType.DIVORCE for e in fam.events)
                    else UnionStatus.UNKNOWN,
                    confidence=Confidence.UNVERIFIED,
                )
                cite(union=union)
                created["unions"].append(str(union.pk))
                for ev in fam.events:
                    add_fact(union=union, ev=ev)
        for child_xref in fam.children:
            child = persons.get(child_xref)
            if child is None:
                continue
            pedigree = next((pedi for f, pedi in people[child_xref].famc if f == fam.xref), "birth")
            kind = {"adopted": ParentKind.ADOPTIVE, "foster": ParentKind.FOSTER}.get(
                pedigree, ParentKind.BIOLOGICAL
            )
            for parent in (a, b):
                if parent is None or parent.pk == child.pk:
                    continue
                if ParentChild.objects.filter(
                    parent=parent, child=child, review_status=ReviewStatus.ACCEPTED
                ).exists():
                    continue
                # Same checks as any other new relationship: no loops, no third birth parent,
                # plausible ages. A link that fails is left out and counted.
                if integrity.errors(integrity.check_parent_child(parent, child, kind)):
                    created.setdefault("skipped_links", 0)
                    created["skipped_links"] += 1
                    continue
                link = ParentChild.objects.create(
                    parent=parent, child=child, kind=kind, confidence=Confidence.UNVERIFIED
                )
                cite(parent_child=link)
                created["links"].append(str(link.pk))
    # Refresh only the people this import touched, not the whole archive.
    created["touched"] = sorted({str(p.pk) for p in persons.values()})
    for person in Person.objects.filter(pk__in=created["touched"]):
        refresh_person(person)
    recompute_coverage()
    record(
        actor=user,
        category=Category.GENEALOGY,
        action="genealogy.gedcom_imported",
        entity=imp,
        summary=f"{user.display_name} imported “{imp.filename}”: {len(created['people'])} "
        f"new people, {len(persons) - len(created['people'])} matched",
        after={k: len(v) if isinstance(v, list) else v for k, v in created.items()},
    )
    return created


@transaction.atomic
def undo_import(imp, user) -> None:
    from .services import recompute_coverage, refresh_person

    c = imp.created or {}
    Fact.objects.filter(pk__in=c.get("facts", [])).update(
        review_status=ReviewStatus.RETRACTED, is_preferred=False
    )
    ParentChild.objects.filter(pk__in=c.get("links", [])).update(
        review_status=ReviewStatus.RETRACTED
    )
    Union.objects.filter(pk__in=c.get("unions", [])).update(review_status=ReviewStatus.RETRACTED)
    # People stay (something may point at them by now) but are hidden from members.
    Person.objects.filter(pk__in=c.get("people", [])).update(visibility=Visibility.RESTRICTED)
    touched = c.get("touched") or c.get("people", [])
    for person in Person.objects.filter(pk__in=touched):
        refresh_person(person)
    recompute_coverage()
    record(
        actor=user,
        category=Category.GENEALOGY,
        action="genealogy.gedcom_import_undone",
        entity=imp,
        summary=f"{user.display_name} undid the import of “{imp.filename}”",
    )
