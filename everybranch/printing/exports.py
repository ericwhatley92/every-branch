"""Archive exports that outlive the application (SPEC §37).

* ``archive_zip`` — the complete archive in documented, portable formats: one JSON-Lines file per
  record type, every original media file, a GEDCOM file, a manifest with counts and SHA-256
  checksums, and a README explaining the layout. Administrators only.
* ``gedcom`` — GEDCOM 5.5.1 for other genealogy programs, respecting the chosen privacy mode.
  GEDCOM can't express EveryBranch's claims, confidence or circles; the archive export can.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile

from django.core.serializers.json import DjangoJSONEncoder
from django.forms.models import model_to_dict
from django.utils import timezone

from everybranch.core.fuzzydate import FuzzyDate, FuzzyDateError, Qualifier
from everybranch.genealogy.models import (
    Fact,
    FactType,
    ParentChild,
    ParentKind,
    Person,
    ReviewStatus,
    Sex,
    Union,
)

from .data import PrintScope
from .models import PrivacyMode

FORMAT_VERSION = 1


def _record(obj) -> dict:
    if isinstance(obj, dict):  # a .values() row with explicitly chosen fields
        return {k: str(v) if k == "id" else v for k, v in obj.items()}
    data = model_to_dict(obj)
    data["id"] = str(obj.pk)
    for f in obj._meta.fields:
        if f.get_internal_type() in ("FileField", "ImageField"):
            data[f.name] = getattr(obj, f.name).name or ""
    for f in obj._meta.many_to_many:
        data[f.name] = [str(related.pk) for related in data.get(f.name) or []]
    return data


def _datasets():
    from everybranch.accounts.models import User
    from everybranch.evidence.models import Citation, Repository, Source
    from everybranch.genealogy.models import (
        AccountLink,
        Branch,
        Circle,
        CircleMembership,
        PersonName,
        Place,
    )
    from everybranch.publishing.models import Article, Publication, PublishedRevision
    from everybranch.scrapbook.models import (
        Comment,
        MediaItem,
        Memory,
        PersonTag,
        Recipe,
        ResearchQuestion,
    )

    return {
        "people": Person.objects.all(),
        "person_names": PersonName.objects.all(),
        "facts": Fact.objects.all(),
        "parent_child": ParentChild.objects.all(),
        "unions": Union.objects.all(),
        "places": Place.objects.all(),
        "repositories": Repository.objects.all(),
        "sources": Source.objects.all(),
        "citations": Citation.objects.all(),
        "branches": Branch.objects.all(),
        "circles": Circle.objects.all(),
        "circle_memberships": CircleMembership.objects.all(),
        "account_links": AccountLink.objects.all(),
        "media": MediaItem.objects.all(),
        "person_tags": PersonTag.objects.all(),
        "memories": Memory.objects.all(),
        "recipes": Recipe.objects.all(),
        "research_questions": ResearchQuestion.objects.all(),
        "comments": Comment.objects.all(),
        "articles": Article.objects.all(),
        "publications": Publication.objects.all(),
        "published_revisions": PublishedRevision.objects.all(),
        # Contributors by name only: no emails, password hashes or other account data.
        # Explicit fields: never serialize whole user rows (password hashes, emails).
        "contributors": User.objects.values("id", "display_name", "username"),
    }


README = """EveryBranch archive export
==========================

This folder is a complete copy of a family archive, readable without EveryBranch.

data/<type>.jsonl   One JSON object per line. Ids are stable UUIDs; fields named like
                    "person", "source", "parent", "child" refer to those ids.
                    Dates: *_qualifier (exact/about/before/after/between/estimated/unknown),
                    *_precision (day/month/year/decade), *_year/_month/_day as stated
                    (missing parts are null — nothing is invented), *_text as typed, and
                    *_sort_lo/_sort_hi, the range of possible dates.
                    Claims: facts.jsonl holds every claim, including alternatives;
                    is_preferred marks the one shown, confidence is the research judgement
                    (verified/probable/unverified/disputed), review_status shows whether
                    it was accepted, superseded or retracted.
media/originals/    Every uploaded file exactly as it was uploaded, named <media id>.<ext>.
family.ged          GEDCOM 5.5.1 for other genealogy programs (claims, confidence,
                    memories and recipes are not representable in GEDCOM).
manifest.json       What's here, how many records, and SHA-256 checksums of every file.

Contributor accounts are listed by name only. No passwords, emails or sign-in data
are included. Keep this export private: it contains information about living people.
"""


def archive_zip(job) -> bytes:
    buffer = io.BytesIO()
    manifest = {
        "format": "everybranch-archive",
        "format_version": FORMAT_VERSION,
        "generated_at": timezone.now().isoformat(),
        "generated_by": job.requested_by.display_name,
        "files": {},
    }

    def add(name: str, data: bytes, count: int | None = None):
        archive.writestr(name, data)
        entry = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        if count is not None:
            entry["records"] = count
        manifest["files"][name] = entry

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, qs in _datasets().items():
            rows = [
                json.dumps(_record(obj), cls=DjangoJSONEncoder, ensure_ascii=False)
                for obj in qs.iterator()
            ]
            add(f"data/{name}.jsonl", ("\n".join(rows) + "\n").encode(), len(rows))
        from everybranch.scrapbook.models import MediaItem

        for item in MediaItem.objects.all():
            if not item.original:
                continue
            ext = item.original.name.rsplit(".", 1)[-1]
            try:
                with item.original.open("rb") as handle:
                    add(f"media/originals/{item.pk}.{ext}", handle.read())
            except FileNotFoundError:
                manifest.setdefault("missing_media", []).append(str(item.pk))
        add("family.ged", gedcom(job, full=True).encode("utf-8"))
        add("README.txt", README.encode())
        archive.writestr("manifest.json", json.dumps(manifest, indent=2))
    return buffer.getvalue()


# --- GEDCOM ------------------------------------------------------------------------------------
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def _gdate_point(p) -> str:
    parts = []
    if p.day:
        parts.append(str(p.day))
    if p.month:
        parts.append(MONTHS[p.month - 1])
    parts.append(str(p.year))
    return " ".join(parts)


def gedcom_date(fd) -> str:
    if not fd.is_known:
        return ""
    s = _gdate_point(fd.start)
    return {
        Qualifier.EXACT: s,
        Qualifier.ABOUT: f"ABT {s}",
        Qualifier.ESTIMATED: f"EST {s}",
        Qualifier.BEFORE: f"BEF {s}",
        Qualifier.AFTER: f"AFT {s}",
        Qualifier.BETWEEN: f"BET {s} AND {_gdate_point(fd.end) if fd.end else s}",
    }.get(fd.qualifier, s)


EVENT_TAGS = {
    FactType.BIRTH: "BIRT",
    FactType.BAPTISM: "BAPM",
    FactType.DEATH: "DEAT",
    FactType.BURIAL: "BURI",
    FactType.RESIDENCE: "RESI",
    FactType.OCCUPATION: "OCCU",
    FactType.IMMIGRATION: "IMMI",
    FactType.EMIGRATION: "EMIG",
    FactType.MILITARY: "EVEN",
    FactType.EDUCATION: "EDUC",
    FactType.GRADUATION: "GRAD",
    FactType.RETIREMENT: "RETI",
    FactType.ADOPTION: "ADOP",
}


def _family_lines(person, families, fam_ids, lines) -> None:
    for key, fam in families.items():
        if person.pk in fam["parents"]:
            lines.append(f"1 FAMS {fam_ids[key]}")
        for child_id, kinds in fam["children"]:
            if child_id == person.pk:
                lines.append(f"1 FAMC {fam_ids[key]}")
                if ParentKind.ADOPTIVE in kinds:
                    lines.append("2 PEDI adopted")
                elif ParentKind.FOSTER in kinds:
                    lines.append("2 PEDI foster")


def gedcom(job, full: bool = False) -> str:
    scope = None if full else PrintScope.for_job(job)
    people = [
        p
        for p in Person.objects.prefetch_related("names")
        if full or scope.level(p) >= (3 if job.privacy_mode == PrivacyMode.PERMITTED else 4)
    ]
    ids = {p.pk: f"@I{i}@" for i, p in enumerate(people, start=1)}
    lines = [
        "0 HEAD",
        "1 SOUR EVERYBRANCH",
        "2 NAME EveryBranch",
        "1 GEDC",
        "2 VERS 5.5.1",
        "2 FORM LINEAGE-LINKED",
        "1 CHAR UTF-8",
        f"1 DATE {timezone.now().strftime('%d %b %Y').upper()}",
    ]
    families: dict = {}

    def family_key(parents):
        return tuple(sorted(str(p) for p in parents))

    links = ParentChild.objects.filter(
        review_status=ReviewStatus.ACCEPTED, child_id__in=ids, parent_id__in=ids
    )
    unions = Union.objects.filter(review_status=ReviewStatus.ACCEPTED)
    if not full:  # shared GEDCOM files, like printouts, never carry restricted relationships
        links = links.exclude(visibility="restricted")
        unions = unions.exclude(visibility="restricted")
    by_child: dict = {}
    for link in links:
        by_child.setdefault(link.child_id, []).append(link)
    for child_id, plinks in by_child.items():
        key = family_key([lk.parent_id for lk in plinks])
        fam = families.setdefault(
            key, {"parents": {lk.parent_id for lk in plinks}, "children": [], "union": None}
        )
        fam["children"].append((child_id, {lk.kind for lk in plinks}))
    for union in unions:
        partners = {p for p in (union.partner_a_id, union.partner_b_id) if p in ids}
        if not partners:
            continue
        fam = families.setdefault(
            family_key(partners), {"parents": partners, "children": [], "union": None}
        )
        fam["union"] = union
    fam_ids = {key: f"@F{i}@" for i, key in enumerate(families, start=1)}

    public = not full and job.privacy_mode == PrivacyMode.PUBLIC
    by_label = {label: value for value, label in FactType.choices}

    for person in people:
        tag = ids[person.pk]
        lines.append(f"0 {tag} INDI")
        detailed = full or scope.level(person) == 4
        if public:
            # Public mode: only what the published page says, never the live record.
            page = scope.public_pages()[str(person.pk)]
            lines.append(f"1 NAME {page.title}")
            lines.append("1 SEX " + {Sex.MALE: "M", Sex.FEMALE: "F"}.get(person.sex, "U"))
            for item in (page.content or {}).get("timeline", []):
                gtag = EVENT_TAGS.get(by_label.get(item.get("label"), ""), "EVEN")
                value = item.get("value") or ""
                lines.append(f"1 {gtag}" + (f" {value}" if value and gtag == "OCCU" else ""))
                if gtag == "EVEN":
                    lines.append(f"2 TYPE {item.get('label', '')}")
                if item.get("date"):
                    try:
                        date = gedcom_date(FuzzyDate.parse(item["date"]))
                    except FuzzyDateError:
                        date = ""
                    if date:
                        lines.append(f"2 DATE {date}")
                if item.get("place"):
                    lines.append(f"2 PLAC {item['place']}")
            _family_lines(person, families, fam_ids, lines)
            continue
        for name in [n for n in person.names.all() if detailed or n.is_preferred]:
            lines.append(f"1 NAME {name.given} {name.middle} /{name.surname}/".replace("  ", " "))
            if not name.is_preferred:
                lines.append(f"2 TYPE {name.get_name_type_display().lower()}")
        lines.append("1 SEX " + {Sex.MALE: "M", Sex.FEMALE: "F"}.get(person.sex, "U"))
        # People the requester sees only at a basic level get their name, nothing more.
        show_facts = detailed
        facts = (
            Fact.objects.filter(person=person, review_status=ReviewStatus.ACCEPTED)
            .exclude(visibility="restricted")
            .exclude(fact_type=FactType.CONTACT)
        )
        if not show_facts:
            facts = facts.none()
        for fact in facts.select_related("place"):
            gtag = EVENT_TAGS.get(fact.fact_type, "EVEN")
            lines.append(f"1 {gtag}" + (f" {fact.value}" if fact.value and gtag == "OCCU" else ""))
            if gtag == "EVEN":
                lines.append(f"2 TYPE {fact.get_fact_type_display()}")
            if date := gedcom_date(fact.date):
                lines.append(f"2 DATE {date}")
            if fact.place:
                lines.append(f"2 PLAC {fact.place}")
            if fact.confidence in ("unverified", "disputed") or not fact.is_preferred:
                lines.append(
                    f"2 NOTE EveryBranch confidence: {fact.confidence}"
                    + ("" if fact.is_preferred else " (alternative record)")
                )
        _family_lines(person, families, fam_ids, lines)
    people_by_id = {p.pk: p for p in people}
    for key, fam in families.items():
        lines.append(f"0 {fam_ids[key]} FAM")
        parents = sorted(fam["parents"], key=lambda pid: people_by_id[pid].sex != Sex.MALE)
        for i, pid in enumerate(parents):
            role = (
                "HUSB"
                if people_by_id[pid].sex == Sex.MALE
                else (
                    "WIFE"
                    if people_by_id[pid].sex == Sex.FEMALE
                    else ("HUSB" if i == 0 else "WIFE")
                )
            )
            lines.append(f"1 {role} {ids[pid]}")
        for child_id, _ in fam["children"]:
            lines.append(f"1 CHIL {ids[child_id]}")
        if fam["union"]:
            for fact in fam["union"].facts.filter(review_status=ReviewStatus.ACCEPTED):
                gtag = {FactType.MARRIAGE: "MARR", FactType.DIVORCE: "DIV"}.get(fact.fact_type)
                if gtag:
                    lines.append(f"1 {gtag}")
                    if date := gedcom_date(fact.date):
                        lines.append(f"2 DATE {date}")
    lines.append("0 TRLR")
    # A line break inside a value would start a forged GEDCOM record: fold any to a space.
    safe = (" ".join(line.replace("\r", "\n").split("\n")) for line in lines)
    return "\n".join(safe) + "\n"
