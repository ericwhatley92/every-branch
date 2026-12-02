"""Focal-person family trees (SPEC §18), laid out top-to-bottom on the server.

Ancestors are drawn above the focal person, descendants below. Only the bounded neighbourhood of
the focal person is loaded, and every box goes through the privacy presenter. A placeholder
("Private") box is never expanded further, so a hidden person can't reveal their relatives.

For people the viewer may contribute to, missing parents appear as "+ Add a parent" gap boxes
(and in descendant views, "+ Add a child"), and the viewer's own pending suggestions appear in
place as "waiting for review" boxes, so gaps can be found and filled from the tree itself. The
gap boxes can be switched off.

The default "hourglass" view combines both directions: ancestors above the focal person,
descendants below, and the focal person's brothers and sisters beside them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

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
    relationship: str = ""  # gap: "parent" or "child"
    born: date | None = None  # sorting key only (siblings beside the focal person)
    more_up: bool = False  # the "more" marker sits at the top (ancestors) or bottom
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
    up_root: Node | None = None  # hourglass: the ancestors half (for the list view)
    siblings: list[Node] = field(default_factory=list)  # hourglass: brothers and sisters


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


def _bfs(viewer, root, generations, certain_only, direction, editable, gaps=True, prefix="n"):
    levels = access_levels(viewer, [root])
    root_node = Node(f"{prefix}0", person_ref(root, levels[root.pk]), 0)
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
                    f"{prefix}{len(nodes)}",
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
                extra = _pending_node(f"{prefix}{len(nodes)}", change, gen)
                node.children.append(extra)
                nodes.append(extra)
            if not (gaps and node.can_edit):
                continue
            if direction == "ancestors":
                missing = 2 - all_counts.get(person.pk, 0) - len(pending.get(person.pk, []))
            else:
                missing = 1  # anyone may have another child
            for _ in range(max(missing, 0)):
                rel = "parent" if direction == "ancestors" else "child"
                gap = Node(
                    f"{prefix}{len(nodes)}",
                    None,
                    gen,
                    kind="gap",
                    label=f"Add a {rel}",
                    relationship=rel,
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


def _siblings(viewer, root: Person, certain_only: bool, editable: bool) -> list[Node]:
    """Brothers and sisters the viewer may see, through parents the viewer may see."""
    visible = RelationshipFilter(viewer)
    parents = {
        lk.parent_id for lk in graph.parent_links([root.pk], certain_only) if visible.link(lk)
    }
    if not parents:
        return []
    shared: dict = {}
    people: dict = {}
    edge: dict = {}
    for lk in graph.child_links(list(parents), certain_only).select_related("child"):
        if lk.child_id == root.pk or not visible.link(lk) or lk.child.merged_into_id:
            continue
        shared.setdefault(lk.child_id, set()).add(lk.parent_id)
        people[lk.child_id] = lk.child
        edge[lk.child_id] = edge.get(lk.child_id) or lk
    levels = access_levels(viewer, people.values())
    found = []
    for pk, person in people.items():
        if levels[pk] <= Level.NONE:
            continue
        link = edge[pk]
        node = Node(
            f"s{len(found)}",
            person_ref(person, levels[pk]),
            0,
            edge_kind="half-sibling" if len(parents) > 1 and len(shared[pk]) < len(parents) else "",
            edge_uncertain=link.confidence in UNCERTAIN,
        )
        node.can_edit = editable and levels[pk] == Level.FULL
        node.born = person.birth_sort_lo
        found.append((person.birth_sort_lo, node))
    found.sort(key=lambda r: (r[0] is None, r[0] or 0))
    return [node for _, node in found]


def _columns(root: Node) -> None:
    """Assign x: leaves take consecutive columns, parents centre over/under their children."""
    col = [0]

    def place(node: Node) -> float:
        if not node.children:
            node.x = col[0] * (BOX_W + H_GAP)
            col[0] += 1
        else:
            xs = [place(c) for c in node.children]
            node.x = (xs[0] + xs[-1]) / 2
        return node.x

    place(root)


def _walk(root: Node):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(node.children)


def _edges(parent: Node, upward: bool, edges: list) -> None:
    for owner in _walk(parent):
        for child in owner.children:
            if upward:  # the person is below; their parents above
                x1, y1 = owner.x + BOX_W / 2, owner.y
                x2, y2 = child.x + BOX_W / 2, child.y + BOX_H
                mid = owner.y - V_GAP / 2
            else:
                x1, y1 = owner.x + BOX_W / 2, owner.y + BOX_H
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


def _hourglass(viewer, root, generations, certain_only, editable, gaps):
    up, up_nodes, up_cut = _bfs(
        viewer, root, generations, certain_only, "ancestors", editable, gaps, prefix="a"
    )
    down, down_nodes, down_cut = _bfs(
        viewer, root, generations, certain_only, "descendants", editable, gaps, prefix="d"
    )
    siblings = _siblings(viewer, root, certain_only, editable) if up.children else []
    _attach_partners(viewer, down_nodes + siblings)

    # The focal row: older siblings, the focal person (with descendants below), younger ones.
    birth = root.birth_sort_lo
    before = [s for s in siblings if birth is not None and s.born is not None and s.born < birth]
    after = [s for s in siblings if s not in before]
    row = Node("row", None, -1, children=[*before, down, *after])
    _columns(row)
    _columns(up)
    shift = down.x - up.x
    for node in _walk(up):
        node.x += shift
        node.more_up = True

    top = max((n.generation for n in up_nodes), default=0)
    for node in _walk(up):
        node.y = (top - node.generation) * (BOX_H + V_GAP)
    for node in [*_walk(down), *siblings]:
        node.y = (top + node.generation) * (BOX_H + V_GAP)

    # Everything into the canvas, with a margin.
    everyone = [*_walk(down), *siblings, *[n for n in _walk(up) if n is not up]]
    left = min(n.x for n in everyone)
    for node in [*everyone, up]:
        node.x += MARGIN - left
        node.y += MARGIN
    width = max(n.x for n in everyone) + BOX_W + MARGIN
    height = max(n.y for n in everyone) + BOX_H + MARGIN

    edges: list = []
    _edges(up, True, edges)
    _edges(down, False, edges)
    mid = down.y - V_GAP / 2
    for sib in siblings:  # each joins the line up to the parents
        edges.append(
            {
                "d": f"M{sib.x + BOX_W / 2:.0f},{sib.y:.0f} V{mid:.0f} H{down.x + BOX_W / 2:.0f}",
                "uncertain": sib.edge_uncertain,
                "kind": "",  # half-siblings are labelled on the box, not drawn as non-biological
                "ghost": False,
            }
        )
    down.has_more = down.has_more or up.has_more
    nodes = [down, *[n for n in down_nodes if n is not down], *siblings]
    nodes += [n for n in up_nodes if n is not up]
    return down, up, siblings, nodes, edges, width, height, up_cut or down_cut


def build_tree(
    viewer: Viewer,
    root: Person,
    view: str,
    generations: int,
    certain_only: bool = False,
    editable: bool = False,
    gaps: bool = True,
) -> Tree:
    allowed = ANCESTOR_GENERATIONS if view == "ancestors" else DESCENDANT_GENERATIONS
    generations = min(max(generations, allowed.start), allowed.stop - 1)
    if view == "hourglass":
        down, up, siblings, nodes, edges, width, height, truncated = _hourglass(
            viewer, root, generations, certain_only, editable, gaps
        )
        return Tree(
            down,
            view,
            generations,
            certain_only,
            width,
            height,
            nodes,
            edges,
            truncated,
            gaps=sum(1 for n in nodes if n.kind == "gap"),
            up_root=up,
            siblings=siblings,
        )
    root_node, nodes, truncated = _bfs(
        viewer, root, generations, certain_only, view, editable, gaps
    )
    if view == "descendants":
        _attach_partners(viewer, nodes)
    upward = view == "ancestors"
    _columns(root_node)
    top = max((n.generation for n in nodes), default=0)
    for node in nodes:
        node.x += MARGIN
        row = (top - node.generation) if upward else node.generation
        node.y = MARGIN + row * (BOX_H + V_GAP)
        node.more_up = upward
    width = MARGIN * 2 + max(n.x for n in nodes) - MARGIN + BOX_W
    height = MARGIN * 2 + (top + 1) * (BOX_H + V_GAP) - V_GAP
    edges: list = []
    _edges(root_node, upward, edges)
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
