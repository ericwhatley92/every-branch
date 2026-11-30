"""Build the frozen public version of an item, and the privacy checklist for the publisher.

This is the only code that decides what may appear on the public website (SPEC §30–31):

* living adults are never named — they appear as "a living relative";
* children (and individually restricted people) are left out entirely, and a photo showing a
  child cannot be published at all;
* only deceased people can have public life pages (ADR-0003);
* restricted or circle-only items, restricted facts and contact details are never included;
* uncertain facts keep their confidence label.

``blockers`` stop publication. ``warnings`` must be acknowledged by the publisher.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from everybranch.core import richtext
from everybranch.genealogy.models import (
    SENSITIVE_FACT_TYPES,
    SINGULAR_FACT_TYPES,
    Fact,
    Person,
    PrivacyTier,
    ReviewStatus,
    Visibility,
)
from everybranch.genealogy.relatives import relatives_of
from everybranch.scrapbook.models import ItemVisibility, MediaItem, Moderation, Recipe

from .models import Article, Kind

LIVING_LABEL = "a living relative"


@dataclass
class Draft:
    title: str
    summary: str = ""
    content: dict = field(default_factory=dict)
    image_media_id: str | None = None
    image_alt: str = ""
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def as_snapshot(self) -> dict:
        return {
            "title": self.title,
            "summary": self.summary,
            "content": self.content,
            "image_media_id": self.image_media_id,
            "image_alt": self.image_alt,
        }

    def as_checklist(self) -> dict:
        return {"blockers": self.blockers, "warnings": self.warnings}


def public_person(person: Person | None) -> dict | None:
    """How a person may be referred to publicly. None = leave them out entirely."""
    if person is None:
        return None
    if person.visibility == Visibility.RESTRICTED or person.privacy_tier == PrivacyTier.MINOR:
        return None
    if person.privacy_tier == PrivacyTier.LIVING_ADULT:
        return {"name": LIVING_LABEL, "person_id": None, "living": True}
    return {
        "name": person.display_name,
        "person_id": str(person.pk),
        "living": False,
        "life": _life(person),
    }


def _life(person: Person) -> str:
    b, d = person.birth.display_year_only(), person.death.display_year_only()
    return f"{b or '?'} – {d or '?'}" if (b or d) else ""


def _item_blockers(item, label: str) -> list[str]:
    problems = []
    if item.visibility != ItemVisibility.MEMBERS:
        problems.append(f"The {label} is shared only with some family members, not everyone.")
    if item.moderation == Moderation.HIDDEN:
        problems.append(f"The {label} has been hidden by a moderator.")
    return problems


def _media_people(media: MediaItem) -> tuple[list[dict], list[str], list[str]]:
    shown, blockers, warnings = [], [], []
    living = 0
    for tag in media.person_tags.select_related("person"):
        if tag.person is None:
            shown.append(
                {"name": tag.label or "Unidentified", "person_id": None, "position": tag.position}
            )
            continue
        ref = public_person(tag.person)
        if ref is None:
            blockers.append("It shows a child or a person whose details are restricted.")
        elif ref["living"]:
            living += 1
        else:
            shown.append({**ref, "position": tag.position})
    if living:
        shown.append(
            {
                "name": f"{living} living relative{'s' if living > 1 else ''}",
                "person_id": None,
                "position": "",
            }
        )
        warnings.append(
            f"Shows {living} living relative(s); their faces will be public, though "
            "their names won't. Make sure they're happy with that."
        )
    return shown, sorted(set(blockers)), warnings


def _living_names_in(text: str) -> list[str]:
    lowered = text.lower()
    names = []
    for p in Person.objects.exclude(privacy_tier=PrivacyTier.HISTORICAL).only("display_name"):
        name = p.display_name
        if name and len(name) > 3 and re.search(rf"\b{re.escape(name.lower())}\b", lowered):
            names.append(name)
    return sorted(set(names))


def _image(draft: Draft, media: MediaItem | None, label: str) -> None:
    if media is None:
        return
    if not media.display:
        draft.warnings.append(f"The {label} is a document without a picture; it won't be shown.")
        return
    problems = _item_blockers(media, label)
    _, tag_blockers, tag_warnings = _media_people(media)
    draft.blockers += problems + tag_blockers
    draft.warnings += tag_warnings
    draft.image_media_id = str(media.pk)
    draft.image_alt = media.title or label


# --- per kind -----------------------------------------------------------------------------------
def article(obj: Article, requester=None) -> Draft:
    d = Draft(title=obj.title, summary=obj.summary)
    people = [r for r in (public_person(p) for p in obj.people.all()) if r]
    # Authors are living people: their name is a byline only if they asked to publish.
    by_author = requester is not None and requester.pk == obj.author_id
    if not by_author:
        d.warnings.append(
            "The author didn't ask for this themselves, so the byline will read “a family member”."
        )
    d.content = {
        "body_html": richtext.render(obj.body),
        "category": obj.category,
        "tags": [t.strip() for t in obj.tags.split(",") if t.strip()],
        "author": obj.author.display_name if by_author else "a family member",
        "people": people,
        "places": [str(p) for p in obj.places.all()],
        "sources": [
            {"title": s.title, "kind": s.get_source_type_display()}
            for s in obj.sources.exclude(visibility=Visibility.RESTRICTED)
        ],
    }
    mentioned = _living_names_in(" ".join([obj.title, obj.summary, obj.body]))
    if mentioned:
        d.warnings.append(
            "The text names living people: "
            + ", ".join(mentioned)
            + ". Make sure they agree, or edit the article to leave their names out."
        )
    if obj.status != Article.Status.SHARED:
        d.warnings.append("This article is still a draft in the family archive.")
    _image(d, obj.featured_image, "featured image")
    return d


def recipe(obj: Recipe) -> Draft:
    d = Draft(title=obj.title, summary=obj.description)
    d.blockers += _item_blockers(obj, "recipe")
    credited = public_person(obj.credited_person) if obj.credited_person else None
    credit = (
        (credited or {}).get("name")
        if credited
        else ("a family member" if obj.credited_person else obj.credited_text)
    )
    d.content = {
        "credit": credit or "",
        "credited_person_id": (credited or {}).get("person_id"),
        "ingredients": obj.ingredient_lines,
        "steps": obj.instruction_steps,
        "prep_time": obj.prep_time,
        "cook_time": obj.cook_time,
        "servings": obj.servings,
        "category": obj.category,
        "story_html": richtext.render(obj.story),
        "notes_html": richtext.render(obj.notes),
    }
    mentioned = _living_names_in(" ".join([obj.title, obj.description, obj.story, obj.notes]))
    if mentioned:
        d.warnings.append("The story names living people: " + ", ".join(mentioned) + ".")
    _image(d, obj.card, "original recipe card")
    return d


def photo(obj: MediaItem) -> Draft:
    d = Draft(title=obj.title or "Untitled photograph", summary=obj.description[:300])
    if not obj.display:
        d.blockers.append("Only photographs can be published (this is a document).")
    d.blockers += _item_blockers(obj, "photograph")
    people, blockers, warnings = _media_people(obj)
    d.blockers += blockers
    d.warnings += warnings
    d.content = {
        "description_html": richtext.render(obj.description),
        "date": obj.date.display() if obj.date.is_known else "",
        "place": str(obj.place) if obj.place else "",
        "creator": obj.creator,
        "people": people,
    }
    d.image_media_id = str(obj.pk) if obj.display else None
    d.image_alt = obj.title or "Historical photograph"
    return d


def person(obj: Person) -> Draft:
    d = Draft(title=obj.display_name, summary=obj.summary)
    if obj.privacy_tier != PrivacyTier.HISTORICAL:
        d.blockers.append("Only relatives who have died can have a public life page.")
    if obj.visibility == Visibility.RESTRICTED:
        d.blockers.append("This person's record is restricted.")
    timeline = []
    facts = (
        Fact.objects.filter(person=obj, review_status=ReviewStatus.ACCEPTED)
        .exclude(visibility=Visibility.RESTRICTED)
        .exclude(fact_type__in=SENSITIVE_FACT_TYPES)
        .select_related("place")
    )
    by_type: dict = {}
    for f in facts:
        by_type.setdefault(f.fact_type, []).append(f)
    for fact_type, group in by_type.items():
        chosen = (
            [next((f for f in group if f.is_preferred), group[0])]
            if fact_type in SINGULAR_FACT_TYPES
            else group
        )
        for f in chosen:
            timeline.append(
                {
                    "label": f.get_fact_type_display(),
                    "value": f.value,
                    "date": f.date.display() if f.date.is_known else "",
                    "sort": f.date.sort_key().isoformat() if f.date.sort_key() else "9999",
                    "place": str(f.place) if f.place else "",
                    "confidence": f.get_confidence_display(),
                    "uncertain": f.is_uncertain,
                    "disagreement": fact_type in SINGULAR_FACT_TYPES and len(group) > 1,
                }
            )
            if f.is_uncertain:
                d.warnings.append(
                    f"The {f.get_fact_type_display().lower()} is marked "
                    f"{f.get_confidence_display().lower()}; it will be shown with "
                    "that label."
                )
    timeline.sort(key=lambda t: t["sort"])
    from everybranch.policy.people import RelationshipFilter

    # Public pages never show restricted relationships (nor siblings inferred through them).
    rel = relatives_of(obj, RelationshipFilter(None))

    def refs(people):
        return [r for r in (public_person(p) for p in people) if r]

    living_named = sum(
        1
        for p in [link.parent for link in rel.parents]
        + [g.partner for g in rel.partner_groups if g.partner]
        + [c.child for g in rel.partner_groups for c in g.children]
        if p and p.privacy_tier == PrivacyTier.LIVING_ADULT
    )
    if living_named:
        d.warnings.append(
            f"{living_named} close relative(s) are living; they'll appear only as “{LIVING_LABEL}”."
        )
    d.content = {
        "names": [n.full() for n in obj.names.all() if not n.is_preferred],
        "birth": obj.birth.display() if obj.birth.is_known else "",
        "birth_place": obj.birth_place,
        "death": obj.death.display() if obj.death.is_known else "",
        "death_place": obj.death_place,
        "life": _life(obj),
        "biography_html": richtext.render(obj.biography),
        "timeline": timeline,
        "parents": refs(link.parent for link in rel.parents if link.review_status == "accepted"),
        "partners": refs(g.partner for g in rel.partner_groups if g.partner),
        "children": refs(c.child for g in rel.partner_groups for c in g.children),
        "siblings": refs(s.person for s in rel.siblings),
    }
    return d


BUILDERS = {
    Kind.ARTICLE: (Article, article),
    Kind.RECIPE: (Recipe, recipe),
    Kind.PHOTO: (MediaItem, photo),
    Kind.PERSON: (Person, person),
}


def build(kind: str, target_id, requester=None) -> tuple[object, Draft]:
    model, builder = BUILDERS[kind]
    obj = model.objects.get(pk=target_id)
    if kind == Kind.ARTICLE:
        return obj, builder(obj, requester)
    return obj, builder(obj)


def search_text(snapshot: dict) -> str:
    content = snapshot.get("content", {})
    parts = [snapshot.get("title", ""), snapshot.get("summary", "")]
    for key in ("body_html", "biography_html", "description_html", "story_html"):
        if content.get(key):
            parts.append(re.sub(r"<[^>]+>", " ", content[key]))
    parts += content.get("ingredients", [])
    return " ".join(p for p in parts if p).lower()
