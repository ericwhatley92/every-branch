"""What a viewer may see of a person (ADR-0002).

Disclosure levels, lowest to highest:

* NONE         — the viewer can't use the archive at all.
* PLACEHOLDER  — a "Private" box in the tree, with no name, dates or link.
* MINIMAL      — first name and relationships (living children, to their family circle).
* BASIC        — preferred name, relationships, birth year (living adults outside their circle).
* FULL         — everything that isn't individually restricted.

``access_level`` (Python, for one record) and ``visible_people`` / ``search_people`` (SQL, for
lists, search and counts) implement the same rules. Tests check that they agree person by person,
so a list can never show more than a profile page would.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from django.db.models import Case, Exists, IntegerField, OuterRef, Q, QuerySet, Value, When

from everybranch.genealogy.models import (
    ParentChild,
    ParentKind,
    Person,
    PersonCircle,
    PrivacyTier,
    ReviewStatus,
    Visibility,
)

from .capabilities import Cap, capabilities_for


class Level(IntEnum):
    NONE = 0
    PLACEHOLDER = 1
    MINIMAL = 2
    BASIC = 3
    FULL = 4


CARE_KINDS = (
    ParentKind.BIOLOGICAL,
    ParentKind.ADOPTIVE,
    ParentKind.GUARDIAN,
    ParentKind.FOSTER,
    ParentKind.STEP,
)


@dataclass(frozen=True)
class Viewer:
    user_id: object | None
    can_view_archive: bool
    archive_wide: bool  # genealogy reviewers and administrators
    circle_ids: frozenset
    steward_circle_ids: frozenset
    person_id: object | None
    cared_for_ids: frozenset  # people this viewer is a parent/guardian of

    @property
    def is_privileged_for_everything(self) -> bool:
        return self.archive_wide

    @classmethod
    def anonymous(cls) -> Viewer:
        return cls(None, False, False, frozenset(), frozenset(), None, frozenset())

    @classmethod
    def for_user(cls, user) -> Viewer:
        caps = capabilities_for(user)
        if Cap.VIEW_ARCHIVE not in caps:
            return cls.anonymous()
        memberships = list(user.circle_memberships.values_list("circle_id", "is_steward"))
        link = getattr(user, "person_link", None) if hasattr(user, "person_link") else None
        person_id = link.person_id if link else None
        cared_for = frozenset()
        if person_id:
            cared_for = frozenset(
                ParentChild.objects.filter(
                    parent_id=person_id, review_status=ReviewStatus.ACCEPTED, kind__in=CARE_KINDS
                ).values_list("child_id", flat=True)
            )
        return cls(
            user_id=user.pk,
            can_view_archive=True,
            archive_wide=bool({Cap.REVIEW_GENEALOGY, Cap.MANAGE_MEMBERS} & caps),
            circle_ids=frozenset(c for c, _ in memberships),
            steward_circle_ids=frozenset(c for c, steward in memberships if steward),
            person_id=person_id,
            cared_for_ids=cared_for,
        )


def viewer_for(request) -> Viewer:
    cached = getattr(request, "_everybranch_viewer", None)
    if cached is None:
        user = request.user
        try:
            cached = Viewer.for_user(user) if user.is_authenticated else Viewer.anonymous()
        except Person.DoesNotExist:
            cached = Viewer.anonymous()
        request._everybranch_viewer = cached
    return cached


# --- one record --------------------------------------------------------------------------
def access_level(viewer: Viewer, person: Person, person_circle_ids=None) -> Level:
    if not viewer.can_view_archive:
        return Level.NONE
    if person_circle_ids is None:
        person_circle_ids = frozenset(
            PersonCircle.objects.filter(person=person).values_list("circle_id", flat=True)
        )
    if (
        viewer.archive_wide
        or person.pk == viewer.person_id
        or (person_circle_ids & viewer.steward_circle_ids)
        or (person.privacy_tier == PrivacyTier.MINOR and person.pk in viewer.cared_for_ids)
    ):
        return Level.FULL
    if person.visibility == Visibility.RESTRICTED:
        return Level.PLACEHOLDER
    covered = bool(person_circle_ids & viewer.circle_ids)
    if person.privacy_tier == PrivacyTier.HISTORICAL:
        return Level.FULL
    if person.privacy_tier == PrivacyTier.LIVING_ADULT:
        return Level.FULL if covered else Level.BASIC
    return Level.MINIMAL if covered else Level.PLACEHOLDER


def access_levels(viewer: Viewer, people) -> dict:
    """Levels for many people with a single coverage query."""
    people = list(people)
    circles: dict = {p.pk: set() for p in people}
    for pid, cid in PersonCircle.objects.filter(person__in=[p.pk for p in people]).values_list(
        "person_id", "circle_id"
    ):
        circles[pid].add(cid)
    return {p.pk: access_level(viewer, p, frozenset(circles[p.pk])) for p in people}


# --- lists, search, counts ---------------------------------------------------------------
def _covered_by(circle_ids) -> Exists:
    return Exists(
        PersonCircle.objects.filter(person=OuterRef("pk"), circle_id__in=list(circle_ids))
    )


def level_conditions(viewer: Viewer) -> dict[Level, Q]:
    """SQL conditions selecting the people a viewer sees at exactly each level ≥ MINIMAL."""
    if not viewer.can_view_archive:
        nothing = Q(pk__in=[])
        return {Level.FULL: nothing, Level.BASIC: nothing, Level.MINIMAL: nothing}
    if viewer.archive_wide:
        return {
            Level.FULL: Q(pk__isnull=False),
            Level.BASIC: Q(pk__in=[]),
            Level.MINIMAL: Q(pk__in=[]),
        }
    covered = Q(_covered_by(viewer.circle_ids))
    stewarded = Q(_covered_by(viewer.steward_circle_ids))
    open_ = ~Q(visibility=Visibility.RESTRICTED)
    privileged = (
        Q(pk=viewer.person_id)
        | stewarded
        | Q(privacy_tier=PrivacyTier.MINOR, pk__in=list(viewer.cared_for_ids))
    )
    full = privileged | (
        open_
        & (
            Q(privacy_tier=PrivacyTier.HISTORICAL)
            | (Q(privacy_tier=PrivacyTier.LIVING_ADULT) & covered)
        )
    )
    basic = ~privileged & open_ & Q(privacy_tier=PrivacyTier.LIVING_ADULT) & ~covered
    minimal = ~privileged & open_ & Q(privacy_tier=PrivacyTier.MINOR) & covered
    return {Level.FULL: full, Level.BASIC: basic, Level.MINIMAL: minimal}


def visible_people(viewer: Viewer, min_level: Level = Level.MINIMAL) -> QuerySet[Person]:
    """People shown in lists (directory, search, branch pages) — never placeholders."""
    conds = level_conditions(viewer)
    q = Q(pk__in=[])
    for level, cond in conds.items():
        if level >= min_level:
            q |= cond
    # A record merged into another (a duplicate) is never listed; its links redirect.
    return Person.objects.filter(q, merged_into__isnull=True)


def annotate_level(qs: QuerySet[Person], viewer: Viewer) -> QuerySet[Person]:
    conds = level_conditions(viewer)
    return qs.annotate(
        disclosure=Case(
            When(conds[Level.FULL], then=Value(int(Level.FULL))),
            When(conds[Level.BASIC], then=Value(int(Level.BASIC))),
            When(conds[Level.MINIMAL], then=Value(int(Level.MINIMAL))),
            default=Value(int(Level.PLACEHOLDER)),
            output_field=IntegerField(),
        )
    )


def search_condition(viewer: Viewer, words: list[str]) -> Q:
    """Each word must match the search text *at the level the viewer may see* (SPEC §19)."""
    conds = level_conditions(viewer)
    q = Q()
    for word in words:
        w = word.lower()
        q &= (
            (conds[Level.FULL] & Q(search_full__contains=w))
            | (conds[Level.BASIC] & Q(search_basic__contains=w))
            | (conds[Level.MINIMAL] & Q(search_minimal__contains=w))
        )
    return q


def link_visible(viewer: Viewer, link, person_levels: dict) -> bool:
    """A relationship record is shown if both ends are at least placeholders and it isn't
    individually restricted (restricted links: privileged viewers only)."""
    if link.visibility == Visibility.RESTRICTED:
        return (
            viewer.archive_wide
            or viewer.person_id in (link.parent_id, link.child_id)
            or (
                person_levels.get(link.child_id) == Level.FULL
                and person_levels.get(link.parent_id) == Level.FULL
                and bool(viewer.steward_circle_ids)
            )
        )
    return True


def union_visible(viewer: Viewer | None, union, person_levels: dict) -> bool:
    """Same rule as ``link_visible``, for partnerships."""
    if union.visibility != Visibility.RESTRICTED:
        return True
    if viewer is None:
        return False
    return (
        viewer.archive_wide
        or viewer.person_id in (union.partner_a_id, union.partner_b_id)
        or (
            person_levels.get(union.partner_a_id) == Level.FULL
            and person_levels.get(union.partner_b_id) == Level.FULL
            and bool(viewer.steward_circle_ids)
        )
    )


class RelationshipFilter:
    """Which parent-child links and unions a viewer may see (``None``: the public / print-safe
    view, where restricted relationships are never shown).

    Restricted relationships are rare, so levels are only looked up for those.
    """

    def __init__(self, viewer: Viewer | None):
        self.viewer = viewer
        self._levels: dict = {}

    def _levels_for(self, ids) -> dict:
        missing = [i for i in ids if i and i not in self._levels]
        if missing and self.viewer is not None:
            people = Person.objects.filter(pk__in=missing)
            self._levels.update(access_levels(self.viewer, people))
        return self._levels

    def link(self, link) -> bool:
        if link.visibility != Visibility.RESTRICTED:
            return True
        if self.viewer is None:
            return False
        return link_visible(self.viewer, link, self._levels_for([link.parent_id, link.child_id]))

    def union(self, union) -> bool:
        if union.visibility != Visibility.RESTRICTED:
            return True
        if self.viewer is None:
            return False
        levels = self._levels_for([union.partner_a_id, union.partner_b_id])
        return union_visible(self.viewer, union, levels)


def fact_visible(viewer: Viewer, fact, level: Level, privileged: bool) -> bool:
    from everybranch.genealogy.models import SENSITIVE_FACT_TYPES

    if level < Level.FULL:
        return False
    if fact.fact_type in SENSITIVE_FACT_TYPES and not privileged:
        return False
    if fact.visibility == Visibility.RESTRICTED and not privileged:
        return False
    return True


def is_privileged_for(viewer: Viewer, person: Person, person_circle_ids=None) -> bool:
    """Self, stewards of a covering circle, and archive-wide roles see restricted details."""
    if viewer.archive_wide or person.pk == viewer.person_id:
        return True
    if person_circle_ids is None:
        person_circle_ids = frozenset(
            PersonCircle.objects.filter(person=person).values_list("circle_id", flat=True)
        )
    return bool(person_circle_ids & viewer.steward_circle_ids)


def source_visible(viewer: Viewer, source, privileged: bool) -> bool:
    return source.visibility != Visibility.RESTRICTED or privileged or viewer.archive_wide
