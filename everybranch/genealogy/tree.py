"""Focal-person family trees (SPEC §18), laid out on the server.

The same layout is used for the interactive SVG, the accessible nested-list view and, in
slice 6, printed charts. Only the bounded neighbourhood of the focal person is loaded, and every
box goes through the privacy presenter. A placeholder ("Private") box is never expanded further,
so a hidden person can't be used to reveal their relatives.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from everybranch.policy.people import Level, Viewer, access_levels

from . import graph
from .models import UNCERTAIN, ParentKind, Person, Sex
from .presenters import PersonRef, person_ref

MAX_NODES = 400
BOX_W, BOX_H = 210, 64
COL_GAP, ROW_GAP = 70, 14
MARGIN = 20
ANCESTOR_GENERATIONS = range(1, 9)
DESCENDANT_GENERATIONS = range(1, 7)

PARENT_ORDER = {Sex.MALE: 0, Sex.FEMALE: 1}
KIND_ORDER = {ParentKind.BIOLOGICAL: 0, ParentKind.UNKNOWN: 1}


@dataclass
class Node:
    key: str
    ref: PersonRef
    generation: int
    children: list[Node] = field(default_factory=list)  # layout children (parents or kids)
    edge_kind: str = ""  # relationship to the layout parent
    edge_uncertain: bool = False
    duplicate_of: str | None = None  # pedigree collapse: shown in full elsewhere
    has_more: bool = False  # more generations exist beyond the chosen depth
    partners: list[PersonRef] = field(default_factory=list)
    x: float = 0
    y: float = 0

    @property
    def edge_label(self) -> str:
        return (
            ""
            if self.edge_kind in ("", ParentKind.BIOLOGICAL, ParentKind.UNKNOWN)
            else self.edge_kind
        )


@dataclass
class Tree:
    root: Node
    view: str
    generations: int
    certain_only: bool
    width: float
    height: float
    nodes: list[Node]
    edges: list[dict]
    truncated: bool


def _bfs(viewer: Viewer, root: Person, generations: int, certain_only: bool, direction: str):
    """Breadth-first expansion; returns (root Node, nodes list, truncated flag)."""
    levels = access_levels(viewer, [root])
    root_node = Node("n0", person_ref(root, levels[root.pk]), 0)
    nodes = [root_node]
    first_seen = {root.pk: root_node.key}
    frontier: list[tuple[Node, Person]] = [(root_node, root)]
    truncated = False

    for gen in range(1, generations + 2):
        expandable = [
            (n, p)
            for n, p in frontier
            if n.ref.level > Level.PLACEHOLDER and n.duplicate_of is None
        ]
        if not expandable:
            break
        ids = [p.pk for _, p in expandable]
        if direction == "ancestors":
            links = graph.parent_links(ids, certain_only).select_related("parent")
            pairs = [(lk.child_id, lk.parent, lk) for lk in links]
        else:
            links = graph.child_links(ids, certain_only).select_related("child")
            pairs = [(lk.parent_id, lk.child, lk) for lk in links]
        if gen > generations:
            has_more = {owner for owner, _, _ in pairs}
            for node, person in expandable:
                node.has_more = person.pk in has_more
            break
        found = access_levels(viewer, [other for _, other, _ in pairs])
        by_owner: dict = {}
        for owner, other, link in pairs:
            by_owner.setdefault(owner, []).append((other, link))
        next_frontier = []
        for node, person in expandable:
            related = by_owner.get(person.pk, [])
            if direction == "ancestors":
                related.sort(
                    key=lambda r: (KIND_ORDER.get(r[1].kind, 2), PARENT_ORDER.get(r[0].sex, 2))
                )
            else:
                related.sort(key=lambda r: (r[0].birth_sort_lo is None, r[0].birth_sort_lo or 0))
            for other, link in related:
                if len(nodes) >= MAX_NODES:
                    truncated = True
                    break
                child = Node(
                    f"n{len(nodes)}",
                    person_ref(other, found[other.pk]),
                    gen,
                    edge_kind=link.kind,
                    edge_uncertain=link.confidence in UNCERTAIN,
                )
                if other.pk in first_seen:
                    child.duplicate_of = first_seen[other.pk]
                else:
                    first_seen[other.pk] = child.key
                    next_frontier.append((child, other))
                node.children.append(child)
                nodes.append(child)
        frontier = next_frontier
    return root_node, nodes, truncated


def _attach_partners(viewer: Viewer, nodes: list[Node]) -> None:
    ids = [n.ref.id for n in nodes if n.ref.id and n.duplicate_of is None]
    unions = list(graph.unions_of(ids))
    partners = {}
    for union in unions:
        for me, other in ((union.partner_a, union.partner_b), (union.partner_b, union.partner_a)):
            if me and other and str(me.pk) in ids:
                partners.setdefault(str(me.pk), []).append(other)
    every = {p.pk: p for group in partners.values() for p in group}
    levels = access_levels(viewer, every.values())
    for node in nodes:
        if node.ref.level > Level.PLACEHOLDER:
            node.partners = [person_ref(p, levels[p.pk]) for p in partners.get(node.ref.id, [])]


def _layout(root: Node) -> tuple[float, float]:
    """Tidy horizontal layout: leaves take consecutive rows, parents centre on their children."""
    row = [0]

    def place(node: Node) -> float:
        node.x = MARGIN + node.generation * (BOX_W + COL_GAP)
        if not node.children:
            node.y = MARGIN + row[0] * (BOX_H + ROW_GAP)
            row[0] += 1
        else:
            ys = [place(c) for c in node.children]
            node.y = (ys[0] + ys[-1]) / 2
        return node.y

    place(root)
    max_gen = 0
    stack = [root]
    while stack:
        n = stack.pop()
        max_gen = max(max_gen, n.generation)
        stack.extend(n.children)
    width = MARGIN * 2 + (max_gen + 1) * BOX_W + max_gen * COL_GAP
    height = MARGIN * 2 + max(row[0], 1) * (BOX_H + ROW_GAP) - ROW_GAP
    return width, height


def build_tree(
    viewer: Viewer, root: Person, view: str, generations: int, certain_only: bool = False
) -> Tree:
    allowed = ANCESTOR_GENERATIONS if view == "ancestors" else DESCENDANT_GENERATIONS
    generations = min(max(generations, allowed.start), allowed.stop - 1)
    root_node, nodes, truncated = _bfs(viewer, root, generations, certain_only, view)
    if view == "descendants":
        _attach_partners(viewer, nodes)
    width, height = _layout(root_node)
    edges = []
    for parent in nodes:
        for child in parent.children:
            x1, y1 = parent.x + BOX_W, parent.y + BOX_H / 2
            x2, y2 = child.x, child.y + BOX_H / 2
            mid = x2 - COL_GAP / 2
            edges.append(
                {
                    "d": f"M{x1:.0f},{y1:.0f} H{mid:.0f} V{y2:.0f} H{x2:.0f}",
                    "uncertain": child.edge_uncertain,
                    "kind": child.edge_label,
                }
            )
    return Tree(root_node, view, generations, certain_only, width, height, nodes, edges, truncated)
