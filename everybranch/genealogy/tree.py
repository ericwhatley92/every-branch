"""Focal-person family trees (SPEC §18), laid out top-to-bottom on the server.

Ancestors are drawn above the focal person, descendants below. Only the bounded neighbourhood of
the focal person is loaded, and every box goes through the privacy presenter. A placeholder
("Private") box is never expanded further, so a hidden person can't reveal their relatives.

For people the viewer may contribute to, missing parents appear as "+ Add parent" gap boxes, and
the viewer's own pending suggestions appear in place as "waiting for review" boxes, so gaps can
be found and filled from the tree itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from everybranch.policy.people import Level, RelationshipFilter, Viewer, access_levels

from . import graph
from .models import UNCERTAIN, ParentKind, Person, Sex
from .presenters import PersonRef, person_ref

MAX_NODES = 400
BOX_W, BOX_H = 196, 70
H_GAP, V_GAP = 18, 56
MARGIN = 24
ANCESTOR_GENERATIONS = range(1, 9)
DESCENDANT_GENERATIONS = range(1, 7)

PARENT_ORDER = {Sex.MALE: 0, Sex.FEMALE: 1}
KIND_ORDER = {ParentKind.BIOLOGICAL: 0, ParentKind.UNKNOWN: 1}


@dataclass
class Node:
    key: str
    ref: PersonRef | None
    generation: int
    kind: str = "person"  # person | gap | pending
    children: list[Node] = field(default_factory=list)  # layout children (parents or kids)
    edge_kind: str = ""
    edge_uncertain: bool = False
    duplicate_of: str | None = None
    has_more: bool = False
    partners: list[PersonRef] = field(default_factory=list)
    can_edit: bool = False  # viewer may suggest changes about this person
    for_person: str = ""  # gap/pending: whose relative this is
    for_name: str = ""
    label: str = ""  # gap/pending text
    link: str = ""  # pending: the contribution page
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
    box_w: int = BOX_W
    box_h: int = BOX_H
    gaps: int = 0


def _pending(viewer: Viewer, person_ids, relationship: str) -> dict:
    """Pending "add a relative" suggestions the viewer may see, by target person."""
    from everybranch.contributions.models import OPEN_STATUSES, ChangeStatus, Op, ProposedChange

    if not person_ids or not viewer.user_id:
        return {}
    qs = ProposedChange.objects.filter(
        op=Op.ADD_PERSON,
        status=ChangeStatus.PENDING,
        target_person_id__in=list(person_ids),
        changeset__status__in=list(OPEN_STATUSES),
        payload__relationship=relationship,
    ).select_related("changeset")
    if not viewer.archive_wide:
        qs = qs.filter(changeset__submitter_id=viewer.user_id)
    found: dict = {}
    for change in qs:
        found.setdefault(change.target_person_id, []).append(change)
    return found


def _pending_node(key, change, gen) -> Node:
    from django.urls import reverse

    p = change.payload
    name = " ".join(x for x in (p.get("given"), p.get("surname")) if x) or "Unnamed"
    return Node(
        key,
        None,
        gen,
        kind="pending",
        label=name,
        link=reverse("contributions:detail", args=[change.changeset_id]),
        for_person=str(change.target_person_id),
    )


def _bfs(viewer, root, generations, certain_only, direction, editable):
    levels = access_levels(viewer, [root])
    root_node = Node("n0", person_ref(root, levels[root.pk]), 0)
    root_node.can_edit = editable and levels[root.pk] == Level.FULL
    nodes = [root_node]
    visible = RelationshipFilter(viewer)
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
        # Restricted relationships the viewer may not see are left out, and don't count
        # towards "missing parent" gaps either (a gap mustn't hint at a hidden parent's absence).
        if direction == "ancestors":
            links = graph.parent_links(ids, certain_only).select_related("parent")
            pairs = [(lk.child_id, lk.parent, lk) for lk in links if visible.link(lk)]
            all_counts: dict = {}
            for lk in graph.parent_links(ids):
                if visible.link(lk):
                    all_counts[lk.child_id] = all_counts.get(lk.child_id, 0) + 1
        else:
            links = graph.child_links(ids, certain_only).select_related("child")
            pairs = [(lk.parent_id, lk.child, lk) for lk in links if visible.link(lk)]
        if gen > generations:
            has_more = {owner for owner, _, _ in pairs}
            for node, person in expandable:
                node.has_more = person.pk in has_more
            break
        pending = _pending(
            viewer,
            [p.pk for n, p in expandable if n.can_edit],
            "parent" if direction == "ancestors" else "child",
        )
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
                child.can_edit = editable and found[other.pk] == Level.FULL
                if other.pk in first_seen:
                    child.duplicate_of = first_seen[other.pk]
                else:
                    first_seen[other.pk] = child.key
                    next_frontier.append((child, other))
                node.children.append(child)
                nodes.append(child)
            # Pending suggestions and gaps, so the tree shows where to fill in.
            for change in pending.get(person.pk, []):
                extra = _pending_node(f"n{len(nodes)}", change, gen)
                node.children.append(extra)
                nodes.append(extra)
            if direction == "ancestors" and node.can_edit:
                missing = 2 - all_counts.get(person.pk, 0) - len(pending.get(person.pk, []))
                for _ in range(max(missing, 0)):
                    gap = Node(
                        f"n{len(nodes)}",
                        None,
                        gen,
                        kind="gap",
                        label="Add a parent",
                        for_person=str(person.pk),
                        for_name=node.ref.name,
                    )
                    node.children.append(gap)
                    nodes.append(gap)
        frontier = next_frontier
    return root_node, nodes, truncated


def _attach_partners(viewer: Viewer, nodes: list[Node]) -> None:
    ids = [n.ref.id for n in nodes if n.ref and n.ref.id and n.duplicate_of is None]
    partners: dict = {}
    visible = RelationshipFilter(viewer)
    for union in graph.unions_of(ids):
        if not visible.union(union):
            continue
        for me, other in ((union.partner_a, union.partner_b), (union.partner_b, union.partner_a)):
            if me and other and str(me.pk) in ids:
                partners.setdefault(str(me.pk), []).append(other)
    every = {p.pk: p for group in partners.values() for p in group}
    levels = access_levels(viewer, every.values())
    for node in nodes:
        if node.ref and node.ref.level > Level.PLACEHOLDER:
            node.partners = [person_ref(p, levels[p.pk]) for p in partners.get(node.ref.id, [])]


def _layout(root: Node, upward: bool) -> tuple[float, float]:
    """Tidy top-to-bottom layout: leaves take consecutive columns, parents centre above/below."""
    col = [0]
    max_gen = [0]

    def place(node: Node) -> float:
        max_gen[0] = max(max_gen[0], node.generation)
        if not node.children:
            node.x = MARGIN + col[0] * (BOX_W + H_GAP)
            col[0] += 1
        else:
            xs = [place(c) for c in node.children]
            node.x = (xs[0] + xs[-1]) / 2
        return node.x

    place(root)
    stack = [root]
    while stack:
        n = stack.pop()
        row = (max_gen[0] - n.generation) if upward else n.generation
        n.y = MARGIN + row * (BOX_H + V_GAP)
        stack.extend(n.children)
    width = MARGIN * 2 + max(col[0], 1) * (BOX_W + H_GAP) - H_GAP
    height = MARGIN * 2 + (max_gen[0] + 1) * (BOX_H + V_GAP) - V_GAP
    return width, height


def build_tree(
    viewer: Viewer,
    root: Person,
    view: str,
    generations: int,
    certain_only: bool = False,
    editable: bool = False,
) -> Tree:
    allowed = ANCESTOR_GENERATIONS if view == "ancestors" else DESCENDANT_GENERATIONS
    generations = min(max(generations, allowed.start), allowed.stop - 1)
    root_node, nodes, truncated = _bfs(viewer, root, generations, certain_only, view, editable)
    if view == "descendants":
        _attach_partners(viewer, nodes)
    upward = view == "ancestors"
    width, height = _layout(root_node, upward)
    edges = []
    for parent in nodes:
        for child in parent.children:
            if upward:  # the person is below; their parents above
                x1, y1 = parent.x + BOX_W / 2, parent.y
                x2, y2 = child.x + BOX_W / 2, child.y + BOX_H
                mid = parent.y - V_GAP / 2
            else:
                x1, y1 = parent.x + BOX_W / 2, parent.y + BOX_H
                x2, y2 = child.x + BOX_W / 2, child.y
                mid = child.y - V_GAP / 2
            edges.append(
                {
                    "d": f"M{x1:.0f},{y1:.0f} V{mid:.0f} H{x2:.0f} V{y2:.0f}",
                    "uncertain": child.edge_uncertain or child.kind == "pending",
                    "kind": child.edge_label,
                    "ghost": child.kind != "person",
                }
            )
    return Tree(
        root_node,
        view,
        generations,
        certain_only,
        width,
        height,
        nodes,
        edges,
        truncated,
        gaps=sum(1 for n in nodes if n.kind == "gap"),
    )
