"""Bounded traversal of the relationship graph.

Traversal is breadth-first, one query per generation, with a visited set, so pedigree collapse
and any unexpected loop terminate. Nothing here loads the whole graph (SPEC §18, §50).
"""

from collections.abc import Iterable

from django.db import connection
from django.db.models import Q

from .models import UNCERTAIN, ParentChild, ReviewStatus, Union, Visibility

ACCEPTED = ReviewStatus.ACCEPTED
DEFAULT_MAX_DEPTH = 200  # safety bound for "unlimited" traversals


def accepted_links():
    return ParentChild.objects.filter(review_status=ACCEPTED)


def parent_links(child_ids: Iterable, certain_only: bool = False):
    qs = accepted_links().filter(child_id__in=list(child_ids))
    if certain_only:
        qs = qs.exclude(confidence__in=UNCERTAIN)
    return qs


def child_links(parent_ids: Iterable, certain_only: bool = False):
    qs = accepted_links().filter(parent_id__in=list(parent_ids))
    if certain_only:
        qs = qs.exclude(confidence__in=UNCERTAIN)
    return qs


def _walk(start_ids, step, max_depth):
    seen = set(start_ids)
    frontier = set(start_ids)
    depth = 0
    limit = DEFAULT_MAX_DEPTH if max_depth is None else max_depth
    while frontier and depth < limit:
        nxt = set(step(frontier)) - seen
        seen |= nxt
        frontier = nxt
        depth += 1
    return seen - set(start_ids)


def _shown(qs, shown_only: bool):
    """``shown_only``: leave out restricted relationships. Used wherever the result is shown
    or printed for others (branch membership, books), so a hidden link can't be inferred from
    who appears. Integrity checks keep seeing every link."""
    return qs.exclude(visibility=Visibility.RESTRICTED) if shown_only else qs


def descendant_ids(
    start_ids: Iterable, max_depth: int | None = None, shown_only: bool = False
) -> set:
    return _walk(
        set(start_ids),
        lambda ids: _shown(child_links(ids), shown_only).values_list("child_id", flat=True),
        max_depth,
    )


def ancestor_ids(
    start_ids: Iterable, max_depth: int | None = None, shown_only: bool = False
) -> set:
    return _walk(
        set(start_ids),
        lambda ids: _shown(parent_links(ids), shown_only).values_list("parent_id", flat=True),
        max_depth,
    )


def unions_of(person_ids: Iterable):
    ids = list(person_ids)
    return (
        Union.objects.filter(review_status=ACCEPTED)
        .filter(Q(partner_a_id__in=ids) | Q(partner_b_id__in=ids))
        .select_related("partner_a", "partner_b")
    )


def partner_ids(person_ids: Iterable, shown_only: bool = False) -> set:
    ids = set(person_ids)
    found = set()
    for union in _shown(unions_of(ids), shown_only):
        for pid in (union.partner_a_id, union.partner_b_id):
            if pid and pid not in ids:
                found.add(pid)
    return found


def is_ancestor(candidate_id, of_id) -> bool:
    """True if ``candidate_id`` is an accepted ancestor of ``of_id`` (recursive CTE)."""
    sql = """
        WITH RECURSIVE anc(id, depth) AS (
            SELECT parent_id, 1 FROM genealogy_parentchild
             WHERE child_id = %s AND review_status = 'accepted'
            UNION
            SELECT pc.parent_id, anc.depth + 1 FROM genealogy_parentchild pc
              JOIN anc ON pc.child_id = anc.id
             WHERE pc.review_status = 'accepted' AND anc.depth < %s
        )
        SELECT EXISTS (SELECT 1 FROM anc WHERE id = %s)
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [of_id, DEFAULT_MAX_DEPTH, candidate_id])
        return cursor.fetchone()[0]
