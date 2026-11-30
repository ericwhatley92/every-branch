"""Genealogical registers and configurable family history books (SPEC §35–36).

Page numbers, the table of contents, cross-references ("see p. 12") and the surname index are
produced by the layout engine itself (CSS ``target-counter``), so they're always right.
"""

from __future__ import annotations

from django.conf import settings
from django.utils import timezone

from everybranch.evidence.models import Citation
from everybranch.genealogy import graph
from everybranch.genealogy.branches import member_ids
from everybranch.genealogy.models import Branch, Person, PrivacyTier, Visibility
from everybranch.policy.items import visible_items
from everybranch.policy.people import Level
from everybranch.publishing.models import Kind, Publication
from everybranch.scrapbook.models import (
    ItemVisibility,
    MediaItem,
    Memory,
    Moderation,
    QuestionStatus,
    Recipe,
    ResearchQuestion,
)

from . import render
from .charts import BOX_H, BOX_W, PAGE_H, PAGE_W, descendant_outline, group_sheets, pedigree_charts
from .data import PrintScope, children_by_partner, link_note
from .models import PrivacyMode

ROMAN = [
    "i",
    "ii",
    "iii",
    "iv",
    "v",
    "vi",
    "vii",
    "viii",
    "ix",
    "x",
    "xi",
    "xii",
    "xiii",
    "xiv",
    "xv",
    "xvi",
    "xvii",
    "xviii",
    "xix",
    "xx",
]
ALL_SECTIONS = [
    "introduction",
    "pedigree",
    "descendants",
    "group_sheets",
    "biographies",
    "photos",
    "memories",
    "recipes",
    "articles",
    "sources",
    "research",
    "index",
]
MAX_PHOTOS = 40


def _sources_for(scope: PrintScope, person: Person) -> list[str]:
    if scope.mode == PrivacyMode.PUBLIC:
        return []
    cites = (
        Citation.objects.filter(fact__person=person, fact__review_status="accepted")
        .exclude(fact__visibility=Visibility.RESTRICTED)
        .exclude(source__visibility=Visibility.RESTRICTED)
        .select_related("source")
    )
    return sorted({c.source.title for c in cites})


def register_entries(scope: PrintScope, root: Person, generations: int) -> list[dict]:
    numbers = {root.pk: 1}
    queue = [(root, 1)]
    entries = []
    while queue:
        person, gen = queue.pop(0)
        families = []
        for union, partner, kids in children_by_partner(person):
            children = []
            for i, link in enumerate(kids):
                child = link.child
                has_line = (
                    gen < generations
                    and scope.level(child) >= Level.BASIC
                    and any(kids for _, _, kids in children_by_partner(child))
                )
                if has_line and child.pk not in numbers:
                    numbers[child.pk] = len(numbers) + 1
                    queue.append((child, gen + 1))
                children.append(
                    {
                        "roman": ROMAN[i] if i < len(ROMAN) else str(i + 1),
                        "card": scope.card(child),
                        "note": link_note(link),
                        "number": numbers.get(child.pk) if has_line else None,
                    }
                )
            families.append(
                {
                    "partner": scope.card(partner) if partner else None,
                    "status": union.get_status_display()
                    if union and union.status not in ("ongoing", "unknown")
                    else "",
                    "children": children,
                }
            )
        entries.append(
            {
                "number": numbers[person.pk],
                "generation": gen,
                "card": scope.card(person),
                "detail": scope.detail(person),
                "families": families,
                "sources": _sources_for(scope, person),
            }
        )
    return entries


def _generations(entries):
    grouped: dict = {}
    for e in entries:
        grouped.setdefault(e["generation"], []).append(e)
    return sorted(grouped.items())


def _base_context(job, scope, **extra):
    return {
        "job": job,
        "generated": timezone.localtime(),
        "mode": job.get_privacy_mode_display(),
        "demo": settings.DEMO_NOTICE,
        "box_w": BOX_W,
        "box_h": BOX_H,
        "page_w": PAGE_W,
        "page_h": PAGE_H,
        **extra,
    }


def register_pdf(job) -> tuple[bytes, int, int]:
    scope = PrintScope.for_job(job)
    root = Person.objects.get(pk=job.params["person_id"])
    if not scope.shows(root):
        raise ValueError("That person can't be included with the chosen privacy setting.")
    entries = register_entries(scope, root, int(job.params.get("generations", 4)))
    data, pages = render.pdf(
        "printing/register.html",
        _base_context(job, scope, generations=_generations(entries), root=scope.card(root)),
    )
    return data, pages, len(entries)


# --- the family book ---------------------------------------------------------------------------
def book_people(scope: PrintScope, params: dict) -> tuple[list[Person], Person | None, str]:
    generations = int(params.get("generations", 5))
    root = (
        Person.objects.filter(pk=params.get("person_id")).first()
        if params.get("person_id")
        else None
    )
    if params.get("branch"):
        branch = Branch.objects.get(slug=params["branch"])
        ids = member_ids(branch)
        root = root or branch.anchor
        subtitle = branch.name
    else:
        ids = {root.pk}
        direction = params.get("direction", "ancestors")
        if direction in ("ancestors", "both"):
            ids |= graph.ancestor_ids({root.pk}, generations, shown_only=True)
        if direction in ("descendants", "both"):
            desc = graph.descendant_ids({root.pk}, generations, shown_only=True)
            ids |= desc | graph.partner_ids(desc | {root.pk}, shown_only=True)
        subtitle = {
            "ancestors": f"The ancestors of {scope.card(root)['name']}",
            "descendants": f"The descendants of {scope.card(root)['name']}",
            "both": f"The family of {scope.card(root)['name']}",
        }[direction]
    people = [
        p
        for p in Person.objects.filter(pk__in=ids).prefetch_related("names")
        if scope.level(p) >= Level.BASIC
    ]
    people.sort(key=lambda p: p.sort_name)
    return people, root, subtitle


def _photos(scope, job, ids) -> list[dict]:
    if scope.mode == PrivacyMode.PUBLIC:
        pubs = Publication.objects.filter(
            kind=Kind.PHOTO, status="published", current__isnull=False
        ).select_related("current")
        out = []
        for p in pubs:
            people_ids = {r.get("person_id") for r in p.current.content.get("people", [])}
            if people_ids & {str(i) for i in ids} and p.current.image:
                out.append(
                    {
                        "title": p.current.title,
                        "src": render.data_uri(p.current.image),
                        "caption": p.current.content.get("date", ""),
                        "people": [r["name"] for r in p.current.content.get("people", [])],
                    }
                )
        return out[:MAX_PHOTOS]
    qs = (
        visible_items(scope.viewer, MediaItem)
        .filter(kind="photo", moderation=Moderation.VISIBLE, person_tags__person__in=ids)
        .exclude(display="")
        .distinct()
    )
    out = []
    for item in qs[: MAX_PHOTOS * 2]:
        tagged = [t.person for t in item.person_tags.select_related("person") if t.person]
        if scope.mode == PrivacyMode.DECEASED and (
            item.visibility != ItemVisibility.MEMBERS
            or any(p.privacy_tier != PrivacyTier.HISTORICAL for p in tagged)
        ):
            continue
        out.append(
            {
                "title": item.title or "Photograph",
                "src": render.data_uri(item.display),
                "caption": item.date.display() if item.date.is_known else "",
                "people": [scope.card(p)["name"] for p in tagged if scope.shows(p)],
            }
        )
        if len(out) >= MAX_PHOTOS:
            break
    return out


def _scrapbook(scope, model, ids, person_paths):
    if scope.mode == PrivacyMode.PUBLIC:
        return []
    from django.db.models import Q

    cond = Q(pk__in=[])
    for path in person_paths:
        cond |= Q(**{f"{path}__in": ids})
    qs = visible_items(scope.viewer, model).filter(cond, moderation=Moderation.VISIBLE).distinct()
    out = []
    for item in qs:
        people = list(item.people.all())
        if scope.mode == PrivacyMode.DECEASED and (
            item.visibility != ItemVisibility.MEMBERS
            or any(p.privacy_tier != PrivacyTier.HISTORICAL for p in people)
        ):
            continue
        out.append(item)
    return out


def _articles(scope, ids) -> list[dict]:
    pubs = Publication.objects.filter(
        kind=Kind.ARTICLE, status="published", current__isnull=False
    ).select_related("current")
    wanted = {str(i) for i in ids}
    return [
        {
            "title": p.current.title,
            "summary": p.current.summary,
            "body_html": p.current.content.get("body_html", ""),
            "author": p.current.content.get("author", ""),
        }
        for p in pubs
        if {r.get("person_id") for r in p.current.content.get("people", [])} & wanted
    ]


def _index(scope, people) -> list[tuple[str, list[dict]]]:
    """Surname index, including maiden, married and alternate names (SPEC §36)."""
    entries: dict = {}
    for person in people:
        detail_names = [
            (n.surname, n.given, n.get_name_type_display(), n.is_preferred)
            for n in person.names.all()
        ]
        if scope.level(person) < Level.FULL:
            detail_names = [n for n in detail_names if n[3]]  # basic level: preferred name only
        for surname, given, kind, preferred in detail_names:
            key = surname or "(surname unknown)"
            entries.setdefault(key, []).append(
                {
                    "given": given or "",
                    "pid": str(person.pk),
                    "note": "" if preferred else kind.lower(),
                    "life": scope.card(person)["life"],
                }
            )
    return sorted(
        ((k, sorted(v, key=lambda e: e["given"])) for k, v in entries.items()),
        key=lambda kv: kv[0].lower(),
    )


def book_pdf(job) -> tuple[bytes, int, int]:
    scope = PrintScope.for_job(job)
    params = job.params
    people, root, subtitle = book_people(scope, params)
    if not people or (root and not scope.shows(root)):
        raise ValueError("No one can be included with the chosen people and privacy setting.")
    ids = [p.pk for p in people]
    sections = [s for s in params.get("sections") or ALL_SECTIONS if s in ALL_SECTIONS]
    generations = int(params.get("generations", 5))
    ctx = _base_context(
        job,
        scope,
        title=job.title,
        subtitle=subtitle,
        # Contributors are living people: name them only when the book may name the living.
        name_contributors=scope.mode == PrivacyMode.PERMITTED,
        sections=sections,
        people=[
            {"card": scope.card(p), "detail": scope.detail(p), "sources": _sources_for(scope, p)}
            for p in people
        ],
    )
    if root and "pedigree" in sections:
        ctx["charts"] = pedigree_charts(scope, root, min(generations, 8))
    if root and "descendants" in sections:
        ctx["tree"] = descendant_outline(scope, root, min(generations, 6))
    if root and "group_sheets" in sections:
        ctx["sheets"] = [
            s
            for p in people[:60]
            if scope.level(p) == Level.FULL
            for s in group_sheets(scope, p)
            if s["children"] or s["partner"]
        ]
    if "photos" in sections:
        ctx["photos"] = _photos(scope, job, ids)
    if "memories" in sections:
        ctx["memories"] = _scrapbook(scope, Memory, ids, ["people"])
    if "recipes" in sections:
        ctx["recipes"] = _scrapbook(scope, Recipe, ids, ["people", "credited_person"])
    if "articles" in sections:
        ctx["articles"] = _articles(scope, ids)
    if "sources" in sections:
        ctx["sources"] = sorted({s for p in people for s in _sources_for(scope, p)})
    if "research" in sections:
        ctx["research"] = [
            q
            for q in _scrapbook(scope, ResearchQuestion, ids, ["people"])
            if q.status != QuestionStatus.RESOLVED
        ] + [
            q
            for q in _scrapbook(scope, ResearchQuestion, ids, ["people"])
            if q.status == QuestionStatus.RESOLVED
        ]
    if "index" in sections:
        ctx["index"] = _index(scope, people)
    data, pages = render.pdf("printing/book.html", ctx)
    return data, pages, len(people)
