"""Derived relationships (SPEC §14): computed from ParentChild and Union records, never stored."""

from dataclasses import dataclass, field

from .graph import accepted_links, unions_of
from .models import ParentChild, ParentKind, Person, Union

BLOOD_KINDS = frozenset({ParentKind.BIOLOGICAL, ParentKind.UNKNOWN})


@dataclass
class SiblingInfo:
    person: Person
    kind: str  # "full", "half", "adoptive", "step"
    via: list[Person] = field(default_factory=list)


@dataclass
class PartnerGroup:
    union: Union | None
    partner: Person | None
    children: list[ParentChild]  # links from the focal person to each child


@dataclass
class Relatives:
    parents: list[ParentChild]
    step_parents: list[tuple[Person, Union]]  # inferred through a parent's union
    partner_groups: list[PartnerGroup]
    siblings: list[SiblingInfo]


def _birth_key(person: Person):
    return (person.birth_sort_lo is None, person.birth_sort_lo or 0, person.sort_name)


def classify_sibling(
    mine_blood: set, mine_all: set, theirs_blood: set, theirs_all: set
) -> str | None:
    """Relationship between two people from their parent sets (blood = biological/unspecified)."""
    shared_blood = mine_blood & theirs_blood
    if shared_blood:
        if (mine_blood - theirs_blood) or (theirs_blood - mine_blood):
            return "half"
        return "full"
    if mine_all & theirs_all:
        return "adoptive"
    return None


def relatives_of(person: Person, visible=None) -> Relatives:
    """``visible``: a ``policy.people.RelationshipFilter``. Relationships it hides are left out
    entirely, including as the basis for siblings and step-parents, so they can't be inferred."""

    def link_ok(link):
        return visible is None or visible.link(link)

    def union_ok(union):
        return visible is None or visible.union(union)

    def links(qs):
        return [link for link in qs if link_ok(link)]

    parent_links = links(
        accepted_links().filter(child=person).select_related("parent").order_by("kind")
    )
    parent_ids = {link.parent_id for link in parent_links}
    blood_ids = {link.parent_id for link in parent_links if link.kind in BLOOD_KINDS}

    # Step-parents: partners of my parents who aren't themselves my parents.
    step_parents: list[tuple[Person, Union]] = []
    step_ids: set = set()
    for union in unions_of(parent_ids):
        if not union_ok(union):
            continue
        for partner in (union.partner_a, union.partner_b):
            if partner and partner.pk not in parent_ids and partner.pk not in step_ids:
                step_ids.add(partner.pk)
                step_parents.append((partner, union))

    # Partners, and my children grouped by their other parent.
    child_links = links(accepted_links().filter(parent=person).select_related("child"))
    other_parents: dict = {}
    for link in links(
        accepted_links()
        .filter(child_id__in=[c.child_id for c in child_links])
        .exclude(parent=person)
    ):
        other_parents.setdefault(link.child_id, set()).add(link.parent_id)

    groups: list[PartnerGroup] = []
    placed: set = set()
    for union in unions_of([person.pk]):
        if not union_ok(union):
            continue
        partner = union.partner_of(person.pk)
        kids = [
            link
            for link in child_links
            if partner is not None and partner.pk in other_parents.get(link.child_id, set())
        ]
        placed.update(link.child_id for link in kids)
        groups.append(PartnerGroup(union, partner, sorted(kids, key=lambda k: _birth_key(k.child))))
    rest = [link for link in child_links if link.child_id not in placed]
    if rest:
        groups.append(PartnerGroup(None, None, sorted(rest, key=lambda k: _birth_key(k.child))))

    # Siblings share at least one parent; step-siblings share a step-parent only.
    candidate_links = links(
        accepted_links()
        .filter(parent_id__in=parent_ids | step_ids)
        .exclude(child=person)
        .select_related("child", "parent")
    )
    candidate_ids = {link.child_id for link in candidate_links}
    their_parents: dict = {cid: {"all": set(), "blood": set()} for cid in candidate_ids}
    for link in links(accepted_links().filter(child_id__in=candidate_ids)):
        their_parents[link.child_id]["all"].add(link.parent_id)
        if link.kind in BLOOD_KINDS:
            their_parents[link.child_id]["blood"].add(link.parent_id)

    siblings: dict = {}
    for link in candidate_links:
        sets = their_parents[link.child_id]
        kind = classify_sibling(blood_ids, parent_ids, sets["blood"], sets["all"])
        if kind is None:
            kind = "step"
        info = siblings.setdefault(link.child_id, SiblingInfo(link.child, kind))
        if link.parent not in info.via:
            info.via.append(link.parent)

    return Relatives(
        parents=parent_links,
        step_parents=step_parents,
        partner_groups=groups,
        siblings=sorted(siblings.values(), key=lambda s: _birth_key(s.person)),
    )
