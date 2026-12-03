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

The "cousins" view starts from each grandparent and goes two generations down: their children
(parents, aunts and uncles) and grandchildren (the focal person, brothers and sisters, cousins).
It stays small: a few grandparents, their children and grandchildren, under the usual cap.

Partners get their own boxes beside the person, joined by a short line, unless they're already
in the diagram (a mother beside a father). That's how a step-parent or a descendant's husband
or wife can be selected from the tree. They can be switched off.
"""

from __future__ import annotations

import math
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
    partner_nodes: list[Node] = field(default_factory=list)  # boxes beside this person
    is_partner: bool = False  # this box is someone's partner, placed beside them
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
    partners_shown: bool = False
    family_roots: list[Node] = field(default_factory=list)  # cousins: one per grandparent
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


def _partner_boxes(
    viewer: Viewer,
    owners: list[Node],
    present: set,
    editable: bool,
    budget: int = MAX_NODES,
    shown_above: dict | None = None,
) -> list:
    """Give each person box its partners as boxes beside it. ``present``: ids already drawn
    (they aren't repeated). ``budget``: at most this many boxes. ``shown_above``: for
    ancestors, owner key -> id of the person they're drawn above; a partner who is that
    person's parent in any way (even through a link the viewer can't see) is left out, so a
    hidden parent isn't revealed as "the mother's husband". Returns the new boxes."""
    owners = [
        n
        for n in owners
        if n.kind == "person"
        and n.ref
        and n.ref.id
        and n.duplicate_of is None
        and n.ref.level > Level.PLACEHOLDER
    ]
    ids = [n.ref.id for n in owners]
    visible = RelationshipFilter(viewer)
    found: dict = {}
    for union in graph.unions_of(ids):
        if not visible.union(union):
            continue
        for me, other in ((union.partner_a, union.partner_b), (union.partner_b, union.partner_a)):
            if me and other and str(me.pk) in ids and not other.merged_into_id:
                found.setdefault(str(me.pk), []).append((other, union))
    levels = access_levels(viewer, [o for group in found.values() for o, _ in group])
    hidden_parents: set = set()
    if shown_above:
        from .models import ParentChild

        children = set(shown_above.values())
        for parent_id, child_id in ParentChild.objects.filter(child_id__in=children).values_list(
            "parent_id", "child_id"
        ):
            hidden_parents.add((str(parent_id), str(child_id)))
    made = []
    for owner in owners:
        below = (shown_above or {}).get(owner.key)
        for other, union in found.get(owner.ref.id, []):
            if str(other.pk) in present or levels[other.pk] <= Level.NONE:
                continue
            if below and (str(other.pk), below) in hidden_parents:
                continue
            if len(made) >= budget:
                return made
            present.add(str(other.pk))
            box = Node(
                f"{owner.key}p{len(owner.partner_nodes)}",
                person_ref(other, levels[other.pk]),
                owner.generation,
                is_partner=True,
                edge_uncertain=union.confidence in UNCERTAIN,
            )
            box.can_edit = editable and levels[other.pk] == Level.FULL
            owner.partner_nodes.append(box)
            made.append(box)
    return made


def _shown_above(root: Node) -> dict:
    """Ancestor layout: each parent box's key -> the id of the person drawn below it."""
    above = {}
    stack = [root]
    while stack:
        node = stack.pop()
        for parent in node.children:
            if node.ref and node.ref.id:
                above[parent.key] = node.ref.id
            stack.append(parent)
    return above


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

    step = BOX_W + H_GAP

    def place(node: Node) -> float:
        if not node.children:
            node.x = col[0] * step
            col[0] += 1
        else:
            xs = [place(c) for c in node.children]
            node.x = (xs[0] + xs[-1]) / 2
        # Partner boxes sit to the right; whoever comes next starts after them.
        for i, partner in enumerate(node.partner_nodes, start=1):
            partner.x = node.x + i * step
        if node.partner_nodes:
            # The next box must start a whole step after the last partner box.
            last = node.partner_nodes[-1].x
            col[0] = max(col[0], math.ceil(last / step - 1e-9) + 1)
        return node.x

    place(root)


def _walk(root: Node):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(node.children)
        stack.extend(node.partner_nodes)


def _partner_edges(owner: Node, edges: list) -> None:
    """A short line from a person to each partner box beside them."""
    y = owner.y + BOX_H / 2
    for partner in owner.partner_nodes:
        edges.append(
            {
                "d": f"M{owner.x + BOX_W:.0f},{y:.0f} H{partner.x:.0f}",
                "uncertain": partner.edge_uncertain,
                "kind": "",
                "ghost": False,
                "partner": True,
            }
        )


def _edges(parent: Node, upward: bool, edges: list) -> None:
    for owner in _walk(parent):
        _partner_edges(owner, edges)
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


def _hourglass(viewer, root, generations, certain_only, editable, gaps, partners=True):
    up, up_nodes, up_cut = _bfs(
        viewer, root, generations, certain_only, "ancestors", editable, gaps, prefix="a"
    )
    down, down_nodes, down_cut = _bfs(
        viewer, root, generations, certain_only, "descendants", editable, gaps, prefix="d"
    )
    siblings = _siblings(viewer, root, certain_only, editable) if up.children else []
    _attach_partners(viewer, down_nodes + siblings)
    partner_boxes = []
    if partners:
        drawn = {n.ref.id for n in [*down_nodes, *siblings, *up_nodes] if n.ref and n.ref.id}
        # The focal person is drawn twice (top of the descendants, bottom of the ancestors):
        # their partners go beside the descendants' copy only.
        owners = [*down_nodes, *siblings, *[n for n in up_nodes if n is not up]]
        budget = MAX_NODES - len(down_nodes) - len(up_nodes) - len(siblings)
        partner_boxes = _partner_boxes(viewer, owners, drawn, editable, budget, _shown_above(up))
    sibling_partners = [p for s in siblings for p in s.partner_nodes]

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
    for node in [*_walk(down), *siblings, *sibling_partners]:
        node.y = (top + node.generation) * (BOX_H + V_GAP)

    # Everything into the canvas, with a margin.
    everyone = [
        *_walk(down),
        *siblings,
        *sibling_partners,
        *[n for n in _walk(up) if n is not up],
    ]
    left = min(n.x for n in everyone)
    for node in [*everyone, up]:
        node.x += MARGIN - left
        node.y += MARGIN
    width = max(n.x for n in everyone) + BOX_W + MARGIN
    height = max(n.y for n in everyone) + BOX_H + MARGIN

    edges: list = []
    _edges(up, True, edges)
    _edges(down, False, edges)
    for sib in siblings:
        _partner_edges(sib, edges)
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
    nodes += partner_boxes
    return down, up, siblings, nodes, edges, width, height, up_cut or down_cut


def _grandparents(viewer, root: Person, certain_only: bool) -> list[tuple[Person, int]]:
    """One grandparent per parent (the father's side first), to show each side's family.
    A side with no grandparent recorded adds nothing (the parent shows as a partner), so it
    is left out."""
    visible = RelationshipFilter(viewer)

    def parents_of(person):
        links = [
            lk
            for lk in graph.parent_links([person.pk], certain_only).select_related("parent")
            if visible.link(lk) and not lk.parent.merged_into_id
        ]
        links.sort(key=lambda lk: (KIND_ORDER.get(lk.kind, 2), PARENT_ORDER.get(lk.parent.sex, 2)))
        return [lk.parent for lk in links]

    tops = []
    for parent in parents_of(root):
        if access_levels(viewer, [parent])[parent.pk] <= Level.PLACEHOLDER:
            continue  # a private parent's family isn't opened up
        grand = parents_of(parent)
        if grand and grand[0].pk not in {t.pk for t, _ in tops}:
            tops.append((grand[0], 2))
    return tops


def _cousins(viewer, root, certain_only, editable, gaps, partners):
    tops = _grandparents(viewer, root, certain_only)
    if not tops:
        return None
    trees, nodes, truncated, rows_down = [], [], False, {}
    for i, (top, depth) in enumerate(tops):
        tree_root, tree_nodes, cut = _bfs(
            viewer, top, depth, certain_only, "descendants", editable, gaps, prefix=f"g{i}n"
        )
        # Someone on both sides (the focal family, when both have grandparents recorded) is
        # drawn in full once; the second copy says "Also shown elsewhere", as elsewhere.
        seen = {n.ref.id: n.key for n in nodes if n.ref and n.ref.id and not n.duplicate_of}
        for node in tree_nodes:
            if node.ref and node.ref.id in seen and node.duplicate_of is None:
                node.duplicate_of = seen[node.ref.id]
                node.children = []
        tree_nodes = [n for t in [tree_root] for n in _walk(t)]
        trees.append(tree_root)
        rows_down[tree_root.key] = 2 - depth
        nodes += tree_nodes
        truncated = truncated or cut
    _attach_partners(viewer, nodes)
    if partners:
        drawn = {n.ref.id for n in nodes if n.ref and n.ref.id}
        nodes += _partner_boxes(viewer, list(nodes), drawn, editable, MAX_NODES - len(nodes))
    row = Node("row", None, -1, children=trees)
    _columns(row)
    everyone = []
    for t in trees:
        for node in _walk(t):
            node.x += MARGIN
            node.y = MARGIN + (node.generation + rows_down[t.key]) * (BOX_H + V_GAP)
            everyone.append(node)
    edges: list = []
    for t in trees:
        _edges(t, False, edges)
    # The focal person's box comes first (it's highlighted and the view starts there).
    focal = next(
        (n for n in nodes if n.ref and n.ref.id == str(root.pk) and not n.is_partner), None
    )
    if focal is not None:
        nodes = [focal, *[n for n in nodes if n is not focal]]
    width = max(n.x for n in everyone) + BOX_W + MARGIN
    height = max(n.y for n in everyone) + BOX_H + MARGIN
    return trees, focal or trees[0], nodes, edges, width, height, truncated


def build_tree(
    viewer: Viewer,
    root: Person,
    view: str,
    generations: int,
    certain_only: bool = False,
    editable: bool = False,
    gaps: bool = True,
    partners: bool = True,
) -> Tree:
    allowed = ANCESTOR_GENERATIONS if view == "ancestors" else DESCENDANT_GENERATIONS
    generations = min(max(generations, allowed.start), allowed.stop - 1)
    if view == "cousins":
        found = _cousins(viewer, root, certain_only, editable, gaps, partners)
        if found is not None:
            trees, focal, nodes, edges, width, height, truncated = found
            return Tree(
                focal,
                view,
                2,
                certain_only,
                width,
                height,
                nodes,
                edges,
                truncated,
                gaps=sum(1 for n in nodes if n.kind == "gap"),
                partners_shown=partners,
                family_roots=trees,
            )
        view = "descendants"  # no parents recorded: just their own family below them
    if view == "hourglass":
        down, up, siblings, nodes, edges, width, height, truncated = _hourglass(
            viewer, root, generations, certain_only, editable, gaps, partners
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
            partners_shown=partners,
        )
    root_node, nodes, truncated = _bfs(
        viewer, root, generations, certain_only, view, editable, gaps
    )
    if view == "descendants":
        _attach_partners(viewer, nodes)
    if partners:
        drawn = {n.ref.id for n in nodes if n.ref and n.ref.id}
        above = _shown_above(root_node) if view == "ancestors" else None
        nodes = nodes + _partner_boxes(
            viewer, list(nodes), drawn, editable, MAX_NODES - len(nodes), above
        )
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
        partners_shown=partners,
    )
