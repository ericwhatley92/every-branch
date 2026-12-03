"""Turn people into exactly what one viewer may see (ADR-0002).

Every page, tree and list that shows a person goes through ``person_ref`` or ``person_profile``.
Templates never touch Person fields directly, so nothing private can slip into HTML.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.urls import reverse

from everybranch.evidence.models import Citation
from everybranch.policy.people import (
    Level,
    Viewer,
    access_levels,
    fact_visible,
    is_privileged_for,
    link_visible,
    source_visible,
)

from .models import (
    CONFIDENCE_HELP,
    SINGULAR_FACT_TYPES,
    UNCERTAIN,
    Fact,
    LivingStatus,
    ParentKind,
    Person,
    PersonCircle,
    PrivacyTier,
    ReviewStatus,
    Sex,
)
from .relatives import relatives_of

PARENT_WORDS = {Sex.FEMALE: "Mother", Sex.MALE: "Father"}
CHILD_WORDS = {Sex.FEMALE: "Daughter", Sex.MALE: "Son"}
PARTNER_WORDS = {Sex.FEMALE: "Wife", Sex.MALE: "Husband"}


@dataclass
class PersonRef:
    id: str
    level: Level
    name: str
    life: str
    url: str | None
    sex: str = Sex.UNKNOWN
    known_as: str = ""  # with nickname; only at full access, like other names

    @property
    def shown(self) -> str:
        """The name to display: with the nickname when there is one."""
        return self.known_as or self.name

    @property
    def is_placeholder(self) -> bool:
        return self.level <= Level.PLACEHOLDER


def life_summary(person: Person, level: Level) -> str:
    if level <= Level.PLACEHOLDER:
        return ""
    living = person.privacy_tier != PrivacyTier.HISTORICAL
    if level == Level.MINIMAL:
        return "Living"
    if level == Level.BASIC:
        year = person.birth.display_year_only()
        return f"Born {year}" if year else "Living"
    birth = person.birth.display_year_only()
    death = person.death.display_year_only()
    if living and person.living_status != LivingStatus.DECEASED:
        return f"Born {birth}" if birth else "Living"
    if birth or death:
        return f"{birth or '?'} – {death or '?'}"
    return "Dates unknown"


def person_ref(person: Person, level: Level) -> PersonRef:
    if level <= Level.PLACEHOLDER:
        return PersonRef(id="", level=level, name="Private", life="", url=None)
    url = reverse("genealogy:person", args=[person.pk])
    if level == Level.MINIMAL:
        return PersonRef(str(person.pk), level, person.given_name or "Living child", "Living", url)
    return PersonRef(
        str(person.pk),
        level,
        person.display_name,
        life_summary(person, level),
        url,
        person.sex,
        known_as=person.known_as if level == Level.FULL else "",
    )


def refs_for(viewer: Viewer, people) -> dict:
    people = list(people)
    levels = access_levels(viewer, people)
    return {p.pk: person_ref(p, levels[p.pk]) for p in people}


@dataclass
class EvidenceItem:
    title: str
    kind: str
    derivation: str
    detail: str
    stance: str
    note: str


@dataclass
class FactView:
    id: str
    label: str
    date: str
    place: str
    value: str
    description: str
    confidence: str
    confidence_label: str
    confidence_help: str
    is_uncertain: bool
    is_restricted: bool
    evidence: list[EvidenceItem]
    burial: dict
    alternatives: list[FactView] = field(default_factory=list)
    sort_key: object = None
    about_person: bool = True  # False for marriage/divorce facts, which belong to a union


@dataclass
class RelativeView:
    ref: PersonRef
    role: str
    note: str = ""
    uncertain: bool = False


@dataclass
class PartnerView:
    ref: PersonRef | None
    role: str
    status: str
    uncertain: bool
    children: list[RelativeView]


@dataclass
class ProfileView:
    ref: PersonRef
    level: Level
    privileged: bool
    living_label: str
    is_minor: bool
    other_names: list[tuple[str, str, int]]  # (kind, name, id)
    summary: str
    biography: str
    timeline: list[FactView]
    parents: list[RelativeView]
    step_parents: list[RelativeView]
    partners: list[PartnerView]
    siblings: list[RelativeView]
    created_at: object = None
    updated_at: object = None
    world: object = None  # world.WorldView: history around their life (full access only)


def _evidence(viewer, fact, privileged) -> list[EvidenceItem]:
    items = []
    for c in fact.citations.all():
        if not source_visible(viewer, c.source, privileged):
            continue
        items.append(
            EvidenceItem(
                title=c.source.title,
                kind=c.source.get_source_type_display(),
                derivation=c.source.get_derivation_display(),
                detail=c.detail,
                stance=c.get_stance_display(),
                note=c.note,
            )
        )
    return items


def _fact_view(viewer, fact: Fact, privileged: bool, label: str | None = None) -> FactView:
    burial = {}
    if fact.details:
        burial = {k: v for k, v in fact.details.items() if k in {"cemetery", "section", "plot"}}
    return FactView(
        id=str(fact.pk),
        label=label or fact.get_fact_type_display(),
        date=fact.date.display() if fact.date.is_known else "",
        place=str(fact.place) if fact.place else "",
        value=fact.value,
        description=fact.description,
        confidence=fact.confidence,
        confidence_label=fact.get_confidence_display(),
        confidence_help=CONFIDENCE_HELP.get(fact.confidence, ""),
        is_uncertain=fact.is_uncertain,
        is_restricted=fact.visibility == "restricted",
        evidence=_evidence(viewer, fact, privileged),
        burial=burial,
        sort_key=fact.date.sort_key(),
    )


def _visible_facts(viewer, person, privileged) -> list[Fact]:
    return [
        f
        for f in Fact.objects.filter(person=person, review_status=ReviewStatus.ACCEPTED)
        .select_related("place")
        .prefetch_related("citations__source")
        if fact_visible(viewer, f, Level.FULL, privileged)
    ]


def _timeline(viewer, person, privileged, union_facts, facts=None) -> list[FactView]:
    if facts is None:
        facts = _visible_facts(viewer, person, privileged)
    views: list[FactView] = []
    by_type: dict = {}
    for fact in facts:
        by_type.setdefault(fact.fact_type, []).append(fact)
    for fact_type, group in by_type.items():
        if fact_type in SINGULAR_FACT_TYPES:
            preferred = next((f for f in group if f.is_preferred), group[0])
            view = _fact_view(viewer, preferred, privileged)
            view.alternatives = [
                _fact_view(viewer, f, privileged) for f in group if f is not preferred
            ]
            views.append(view)
        else:
            views.extend(_fact_view(viewer, f, privileged) for f in group)
    views.extend(union_facts)
    return sorted(views, key=lambda v: (v.sort_key is None, v.sort_key or 0))


def person_profile(viewer: Viewer, person: Person) -> ProfileView | None:
    """None means the viewer may not open this profile (render a 404)."""
    circle_ids = frozenset(
        PersonCircle.objects.filter(person=person).values_list("circle_id", flat=True)
    )
    from everybranch.policy.people import access_level

    level = access_level(viewer, person, circle_ids)
    if level < Level.MINIMAL:
        return None
    privileged = is_privileged_for(viewer, person, circle_ids)
    from everybranch.policy.people import RelationshipFilter

    rel = relatives_of(person, RelationshipFilter(viewer))

    everyone = {person.pk: person}
    for link in rel.parents:
        everyone[link.parent_id] = link.parent
    for partner, _ in rel.step_parents:
        everyone[partner.pk] = partner
    for group in rel.partner_groups:
        if group.partner:
            everyone[group.partner.pk] = group.partner
        for link in group.children:
            everyone[link.child_id] = link.child
    for sib in rel.siblings:
        everyone[sib.person.pk] = sib.person
    levels = access_levels(viewer, everyone.values())
    refs = {pid: person_ref(p, levels[pid]) for pid, p in everyone.items()}

    def kind_note(kind):
        return "" if kind in (ParentKind.BIOLOGICAL, ParentKind.UNKNOWN) else kind

    parents = [
        RelativeView(
            refs[link.parent_id],
            PARENT_WORDS.get(link.parent.sex, "Parent")
            if levels[link.parent_id] > Level.PLACEHOLDER
            else "Parent",
            kind_note(link.kind),
            link.is_uncertain,
        )
        for link in rel.parents
        if link_visible(viewer, link, levels)
    ]
    step_parents = [
        RelativeView(refs[p.pk], "Step-parent", "through marriage")
        for p, _ in rel.step_parents
        if levels[p.pk] >= Level.PLACEHOLDER
    ]
    partners = []
    for group in rel.partner_groups:
        children = [
            RelativeView(
                refs[link.child_id],
                CHILD_WORDS.get(link.child.sex, "Child")
                if levels[link.child_id] > Level.PLACEHOLDER
                else "Child",
                kind_note(link.kind),
                link.is_uncertain,
            )
            for link in group.children
            if link_visible(viewer, link, levels)
        ]
        if group.union is None:
            partners.append(
                PartnerView(None, "Children with an unrecorded parent", "", False, children)
            )
            continue
        partner_ref = refs[group.partner.pk] if group.partner else None
        role = group.union.get_kind_display()
        if group.partner and levels[group.partner.pk] > Level.PLACEHOLDER:
            role = (
                PARTNER_WORDS.get(group.partner.sex, "Spouse")
                if group.union.kind == "marriage"
                else "Partner"
            )
        status = (
            group.union.get_status_display()
            if group.union.status not in ("ongoing", "unknown")
            else ""
        )
        partners.append(
            PartnerView(partner_ref, role, status, group.union.confidence in UNCERTAIN, children)
        )
    siblings = [
        RelativeView(
            refs[s.person.pk],
            {
                "full": "Sibling",
                "half": "Half-sibling",
                "adoptive": "Adoptive sibling",
                "step": "Step-sibling",
            }[s.kind],
        )
        for s in rel.siblings
    ]

    union_facts = []
    if level == Level.FULL:
        for group in rel.partner_groups:
            if group.union is None:
                continue
            partner_name = refs[group.partner.pk].name if group.partner else "an unknown partner"
            for fact in (
                group.union.facts.filter(review_status=ReviewStatus.ACCEPTED)
                .select_related("place")
                .prefetch_related("citations__source")
            ):
                if fact_visible(viewer, fact, level, privileged):
                    view = _fact_view(
                        viewer,
                        fact,
                        privileged,
                        label=f"{fact.get_fact_type_display()} — {partner_name}",
                    )
                    view.about_person = False
                    union_facts.append(view)

    is_minor = person.privacy_tier == PrivacyTier.MINOR
    living_label = {
        PrivacyTier.HISTORICAL: "",
        PrivacyTier.LIVING_ADULT: "Living",
        PrivacyTier.MINOR: "Living child",
    }[person.privacy_tier]
    if (
        person.living_status == LivingStatus.UNKNOWN
        and person.privacy_tier != PrivacyTier.HISTORICAL
    ):
        living_label = "Possibly living"

    # Built from the same facts the viewer may see, so it follows the privacy rules too.
    facts = _visible_facts(viewer, person, privileged) if level == Level.FULL else None
    world_view = None
    if facts is not None:
        from .world import lifetime

        world_view = lifetime(facts, living=person.living_status == LivingStatus.LIVING)

    other_names = []
    if level == Level.FULL:
        other_names = [
            (n.get_name_type_display(), n.full(), n.pk)
            for n in person.names.all()
            if not n.is_preferred
        ]

    return ProfileView(
        ref=refs[person.pk],
        level=level,
        privileged=privileged,
        living_label=living_label,
        is_minor=is_minor,
        other_names=other_names,
        summary=person.summary if level == Level.FULL else "",
        biography=person.biography if level == Level.FULL else "",
        timeline=(
            _timeline(viewer, person, privileged, union_facts, facts) if facts is not None else []
        ),
        world=world_view,
        parents=parents,
        step_parents=step_parents,
        partners=partners,
        siblings=siblings,
        created_at=person.created_at if level == Level.FULL else None,
        updated_at=person.updated_at if level == Level.FULL else None,
    )


__all__ = ["Citation", "PersonRef", "ProfileView", "person_profile", "person_ref", "refs_for"]
