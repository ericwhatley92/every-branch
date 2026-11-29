"""Pedigree charts, descendant charts and family group sheets (SPEC §35).

Charts never shrink text to fit more people. A pedigree page shows four generations; ancestors
beyond that continue on numbered continuation charts ("continued on chart 3"). Someone who appears
twice (pedigree collapse) is drawn once and referenced elsewhere ("see chart 2").
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.utils import timezone

from everybranch.genealogy.models import Person

from . import render
from .data import PrintScope, children_by_partner, link_note, two_parents

GENS_PER_PAGE = 4
PAGE_W, PAGE_H = 1000, 700
BOX_W, BOX_H = 220, 52
COL_X = [10, 262, 514, 766]


@dataclass
class Box:
    card: dict
    gen: int
    slot: int
    note: str = ""
    uncertain: bool = False
    continued_on: int | None = None
    see_chart: int | None = None
    x: float = 0
    y: float = 0


@dataclass
class Chart:
    number: int
    root: dict
    boxes: list[Box] = field(default_factory=list)
    lines: list[dict] = field(default_factory=list)
    continued_from: int | None = None


def _place(box: Box) -> None:
    box.x = COL_X[box.gen]
    rows = 2**box.gen
    box.y = (box.slot + 0.5) * (PAGE_H / rows) - BOX_H / 2


def pedigree_charts(scope: PrintScope, root: Person, generations: int) -> list[Chart]:
    charts: list[Chart] = []
    drawn: dict = {}  # person id -> chart number where shown in full
    queue = [(root, 0, None)]  # (person, generations already above the original root, from chart)
    while queue:
        start, offset, from_chart = queue.pop(0)
        chart = Chart(number=len(charts) + 1, root=scope.card(start), continued_from=from_chart)
        charts.append(chart)
        frontier = [(start, 0, 0, None)]  # person, gen, slot, link
        while frontier:
            person, gen, slot, link = frontier.pop(0)
            card = scope.card(person)
            box = Box(
                card=card,
                gen=gen,
                slot=slot,
                note=link_note(link),
                uncertain=bool(link and link.is_uncertain),
            )
            _place(box)
            chart.boxes.append(box)
            if person is None or card.get("private"):
                continue
            if person.pk in drawn and gen > 0:
                box.see_chart = drawn[person.pk]
                continue
            drawn.setdefault(person.pk, chart.number)
            if offset + gen >= generations - 1:
                continue
            parents = two_parents(person)
            if gen == GENS_PER_PAGE - 1:
                if any(p and scope.shows(p) for p, _ in parents):
                    box.continued_on = -1  # filled in below
                    queue.append((person, offset + gen, chart.number))
                continue
            for i, (parent, plink) in enumerate(parents):
                frontier.append((parent, gen + 1, slot * 2 + i, plink))
        for box in chart.boxes:
            for parent_box in chart.boxes:
                if parent_box.gen == box.gen + 1 and parent_box.slot // 2 == box.slot:
                    chart.lines.append(
                        {
                            "x1": box.x + BOX_W,
                            "y1": box.y + BOX_H / 2,
                            "x2": parent_box.x,
                            "y2": parent_box.y + BOX_H / 2,
                            "uncertain": parent_box.uncertain,
                        }
                    )
    # Resolve continuation chart numbers (charts are created in queue order).
    next_number = 2
    for chart in charts:
        for box in chart.boxes:
            if box.continued_on == -1:
                box.continued_on = next_number
                next_number += 1
    return charts


def _context(job, scope, **extra) -> dict:
    return {
        "job": job,
        "generated": timezone.localtime(),
        "mode": job.get_privacy_mode_display(),
        "box_w": BOX_W,
        "box_h": BOX_H,
        "page_w": PAGE_W,
        "page_h": PAGE_H,
        **extra,
    }


def pedigree_pdf(job) -> tuple[bytes, int, int]:
    scope = PrintScope.for_job(job)
    root = Person.objects.get(pk=job.params["person_id"])
    if not scope.shows(root):
        raise ValueError("That person can't be included with the chosen privacy setting.")
    charts = pedigree_charts(scope, root, int(job.params.get("generations", 8)))
    people = {b.card["id"] for c in charts for b in c.boxes if b.card.get("id")}
    data, pages = render.pdf("printing/pedigree.html", _context(job, scope, charts=charts))
    return data, pages, len(people)


# --- descendants ---------------------------------------------------------------------------------
def descendant_outline(scope, person, generations, depth=0, seen=None):
    """Nested dicts: person card, partners, children; with continuation notes past the depth."""
    seen = seen if seen is not None else set()
    node = {
        "card": scope.card(person),
        "depth": depth,
        "families": [],
        "more": 0,
        "repeat": person.pk in seen,
    }
    if node["card"].get("private") or node["repeat"]:
        return node
    seen.add(person.pk)
    for union, partner, kids in children_by_partner(person):
        family = {
            "partner": scope.card(partner) if partner else None,
            "status": union.get_status_display()
            if union and union.status not in ("ongoing", "unknown")
            else "",
            "children": [],
        }
        for link in kids:
            if depth + 1 >= generations:
                node["more"] += 1
                continue
            child = descendant_outline(scope, link.child, generations, depth + 1, seen)
            child["note"] = link_note(link)
            family["children"].append(child)
        if family["children"] or partner:
            node["families"].append(family)
    return node


def descendants_pdf(job) -> tuple[bytes, int, int]:
    scope = PrintScope.for_job(job)
    root = Person.objects.get(pk=job.params["person_id"])
    if not scope.shows(root):
        raise ValueError("That person can't be included with the chosen privacy setting.")
    tree = descendant_outline(scope, root, int(job.params.get("generations", 5)))
    count = _count(tree)
    data, pages = render.pdf("printing/descendants.html", _context(job, scope, tree=tree))
    return data, pages, count


def _count(node) -> int:
    return 1 + sum(_count(c) for f in node["families"] for c in f["children"])


# --- family group sheets -------------------------------------------------------------------------
def group_sheets(scope, person) -> list[dict]:
    sheets = []
    detail = scope.detail(person)
    for union, partner, kids in children_by_partner(person) or [(None, None, [])]:
        sheets.append(
            {
                "head": detail or scope.card(person),
                "partner": (scope.detail(partner) or scope.card(partner)) if partner else None,
                "union_status": union.get_status_display() if union else "",
                "marriage": [
                    f
                    for f in (union.facts.filter(review_status="accepted") if union else [])
                    if not f.visibility == "restricted"
                ],
                "children": [
                    {
                        "card": scope.card(lk.child),
                        "note": link_note(lk),
                        "detail": scope.detail(lk.child),
                    }
                    for lk in kids
                ],
                "parents": [
                    {"card": scope.card(p), "note": link_note(lk)}
                    for p, lk in two_parents(person)
                    if p
                ],
            }
        )
    return sheets


def group_sheet_pdf(job) -> tuple[bytes, int, int]:
    scope = PrintScope.for_job(job)
    person = Person.objects.get(pk=job.params["person_id"])
    if not scope.shows(person):
        raise ValueError("That person can't be included with the chosen privacy setting.")
    sheets = group_sheets(scope, person)
    data, pages = render.pdf("printing/group_sheets.html", _context(job, scope, sheets=sheets))
    return data, pages, 1 + sum(len(s["children"]) for s in sheets)
