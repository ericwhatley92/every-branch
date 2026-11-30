"""Branch membership, computed from the branch definition (bounded traversal)."""

from . import graph
from .models import Branch


def member_ids(branch: Branch) -> set:
    if branch.definition == Branch.Definition.CURATED:
        return set(branch.curated_people.values_list("id", flat=True))
    if branch.anchor_id is None:
        return set()
    start = {branch.anchor_id}
    if branch.definition == Branch.Definition.DESCENDANTS:
        ids = start | graph.descendant_ids(start, branch.generations, shown_only=True)
    else:
        ids = start | graph.ancestor_ids(start, branch.generations, shown_only=True)
    if branch.include_partners:
        ids |= graph.partner_ids(ids, shown_only=True)
    return ids
