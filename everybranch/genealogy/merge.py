"""Finding and merging duplicate people (Editor's Desk → Possible Duplicates).

Merging moves everything attached to the duplicate onto the person you keep: names (as other
names), facts (as alternative claims — never overwriting), parents, children, partners, photo
tags, stories, recipes, branches, circles, pending suggestions and account links. Every move is
recorded on the ``PersonMerge`` so the merge can be undone exactly. The merged record stays,
hidden, pointing at the survivor (old links redirect).

A merge is refused when it can't be done safely: both people have member accounts, the
duplicate has a published public page, or one is recorded as the other's ancestor.
"""

from __future__ import annotations

import re
from collections import defaultdict

from django.apps import apps
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from everybranch.audit.models import Category
from everybranch.audit.services import record

from . import graph
from .models import (
    AccountLink,
    DuplicateDismissal,
    Fact,
    ParentChild,
    Person,
    PersonMerge,
    PersonName,
    ReviewStatus,
    Union,
    Visibility,
)

# Common English given-name variants, both ways (fictional families use ordinary names).
NICKNAMES = {
    "margaret": {"maggie", "meg", "peggy", "madge", "greta"},
    "elizabeth": {"liz", "beth", "betty", "eliza", "lizzie", "bess"},
    "william": {"will", "bill", "billy", "willie"},
    "robert": {"rob", "bob", "bobby", "bert"},
    "john": {"jack", "johnny"},
    "james": {"jim", "jimmy", "jamie"},
    "catherine": {"kate", "katie", "kitty", "cathy"},
    "katherine": {"kate", "katie", "kitty", "kathy"},
    "mary": {"molly", "polly", "mae", "mamie"},
    "dorothy": {"dot", "dottie", "dolly"},
    "harold": {"hal", "harry"},
    "edward": {"ed", "eddie", "ned", "ted"},
    "thomas": {"tom", "tommy"},
    "joseph": {"joe", "joey"},
    "patrick": {"pat", "paddy"},
    "bridget": {"biddy", "bridie"},
    "hannah": {"anna", "annie"},
    "benjamin": {"ben", "benny"},
    "samuel": {"sam", "sammy"},
}
_VARIANTS: dict[str, set] = defaultdict(set)
for _full, _nicks in NICKNAMES.items():
    for _name in {_full, *_nicks}:
        _VARIANTS[_name] |= {_full, *_nicks}

MAX_YEARS_APART = 3


class MergeError(Exception):
    pass


def resolve(person: Person | None) -> Person | None:
    """A merged duplicate → the record it was merged into (following any chain)."""
    seen = set()
    while person is not None and person.merged_into_id and person.pk not in seen:
        seen.add(person.pk)
        person = person.merged_into
    return person


def _norm(text: str) -> str:
    return re.sub(r"[^a-z]", "", (text or "").lower())


def _given_match(a: str, b: str) -> bool:
    a, b = _norm(a.split()[0] if a else ""), _norm(b.split()[0] if b else "")
    if not a or not b:
        return False
    return a == b or b in _VARIANTS.get(a, ()) or (len(a) >= 3 and len(b) >= 3 and a[:3] == b[:3])


def _surnames(person: Person) -> set:
    return {_norm(n.surname) for n in person.names.all() if n.surname}


def candidates(limit: int = 100) -> list[tuple[Person, Person]]:
    """Pairs that may be the same person: a shared surname (any of their names), matching
    first names (or a common nickname), and birth years within a few years (or unknown)."""
    people = list(Person.objects.filter(merged_into__isnull=True).prefetch_related("names"))
    by_surname: dict[str, list[Person]] = defaultdict(list)
    for p in people:
        for s in _surnames(p):
            by_surname[s].append(p)
    dismissed = {
        frozenset((a, b))
        for a, b in DuplicateDismissal.objects.values_list("person_a_id", "person_b_id")
    }
    seen, pairs = set(), []
    for group in by_surname.values():
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                key = frozenset((a.pk, b.pk))
                if key in seen or key in dismissed:
                    continue
                seen.add(key)
                if not _given_match(a.given_name or a.display_name, b.given_name or b.display_name):
                    continue
                ya, yb = a.birth.year(), b.birth.year()
                if ya and yb and abs(ya - yb) > MAX_YEARS_APART:
                    continue
                if graph.is_ancestor(a.pk, b.pk) or graph.is_ancestor(b.pk, a.pk):
                    continue  # e.g. a father and son with the same name
                pairs.append((a, b))
                if len(pairs) >= limit:
                    return pairs
    return pairs


def blockers(survivor: Person, dup: Person) -> list[str]:
    from everybranch.publishing.models import Kind, Publication

    problems = []
    if survivor.pk == dup.pk:
        problems.append("That's the same record.")
    if survivor.merged_into_id or dup.merged_into_id:
        problems.append("One of them has already been merged.")
    if (
        AccountLink.objects.filter(person=survivor).exists()
        and AccountLink.objects.filter(person=dup).exists()
    ):
        problems.append("Both are linked to member accounts. Unlink one account first.")
    if Publication.objects.filter(
        kind=Kind.PERSON, target_id=dup.pk, status=Publication.Status.PUBLISHED
    ).exists():
        problems.append(
            "The record being merged away has a published public page. Unpublish it first."
        )
    if graph.is_ancestor(dup.pk, survivor.pk) or graph.is_ancestor(survivor.pk, dup.pk):
        problems.append("One is recorded as the other's ancestor. Correct that relationship first.")
    return problems


def _relations():
    """Every foreign key and many-to-many that points at Person (including hidden ones)."""
    handled = {
        ("genealogy.PersonName", "person"),
        ("genealogy.Fact", "person"),
        ("genealogy.ParentChild", "parent"),
        ("genealogy.ParentChild", "child"),
        ("genealogy.Union", "partner_a"),
        ("genealogy.Union", "partner_b"),
        ("genealogy.AccountLink", "person"),
        ("genealogy.PersonCircle", "person"),  # recomputed from the tree afterwards
        ("genealogy.Person", "merged_into"),
        ("genealogy.PersonMerge", "survivor"),
        ("genealogy.PersonMerge", "merged"),
        ("genealogy.DuplicateDismissal", "person_a"),
        ("genealogy.DuplicateDismissal", "person_b"),
    }
    for rel in Person._meta.get_fields(include_hidden=True):
        if not (rel.auto_created and not rel.concrete):
            continue
        model, name = rel.related_model, rel.field.name
        if (model._meta.label, name) in handled:
            continue
        yield model, name, rel.many_to_many


@transaction.atomic
def merge(survivor: Person, dup: Person, user, reason: str = "") -> PersonMerge:
    from .services import recompute_coverage, refresh_person

    survivor = Person.objects.select_for_update().get(pk=survivor.pk)
    dup = Person.objects.select_for_update().get(pk=dup.pk)
    if problems := blockers(survivor, dup):
        raise MergeError(" ".join(problems))
    moves: dict = {
        "fk": [],
        "m2m": [],
        "unpreferred": [],
        "retracted": [],
        "retracted_unions": [],
        "visibility": dup.visibility,
    }

    moves["removed"] = []  # rows that clashed with the survivor's: saved, removed, restorable

    def remove_row(model, pk):
        row = model.objects.get(pk=pk)
        data = {f.attname: f.value_to_string(row) for f in model._meta.concrete_fields}
        moves["removed"].append([model._meta.label, data])
        row.delete()

    def move_fk(model, field, qs):
        moved = []
        for pk in qs.values_list("pk", flat=True):
            try:
                with transaction.atomic():  # savepoint: a uniqueness clash affects just this row
                    model.objects.filter(pk=pk).update(**{field: survivor})
                moved.append(str(pk))
            except IntegrityError:
                # e.g. both were already in the same circle's manual list: the survivor's row
                # stands; the duplicate's is kept in the merge record (restored on undo) rather
                # than left on the hidden record, where it could still hide or include things.
                remove_row(model, pk)
        if moved:
            moves["fk"].append([model._meta.label, field, moved])

    # Names: all become other names of the survivor.
    preferred = list(dup.names.filter(is_preferred=True).values_list("pk", flat=True))
    dup.names.filter(is_preferred=True).update(is_preferred=False)
    moves["unpreferred"] += [["genealogy.PersonName", str(pk)] for pk in preferred]
    move_fk(PersonName, "person", dup.names.all())

    # Facts: become alternative claims where the survivor already has a preferred one.
    for fact in dup.facts.filter(is_preferred=True):
        if Fact.objects.filter(
            person=survivor, fact_type=fact.fact_type, is_preferred=True
        ).exists():
            fact.is_preferred = False
            fact.save(update_fields=["is_preferred"])
            moves["unpreferred"].append(["genealogy.Fact", str(fact.pk)])
    move_fk(Fact, "person", dup.facts.all())

    # Parent-child links: a link the survivor already has is retracted, not doubled.
    for field, other in (("parent", "child"), ("child", "parent")):
        for link in ParentChild.objects.filter(**{field: dup}, review_status=ReviewStatus.ACCEPTED):
            if ParentChild.objects.filter(
                **{field: survivor, other: getattr(link, f"{other}_id")},
                review_status=ReviewStatus.ACCEPTED,
            ).exists():
                link.review_status = ReviewStatus.RETRACTED
                link.save(update_fields=["review_status"])
                moves["retracted"].append(str(link.pk))
        move_fk(ParentChild, field, ParentChild.objects.filter(**{field: dup}))

    # Partnerships: one between the two records themselves, or with someone the survivor is
    # already recorded as partnered with, is retracted rather than doubled. Only accepted
    # ones are touched, so undo can't promote a pending or retracted union.
    survivor_partners = set()
    for union in Union.objects.filter(
        Q(partner_a=survivor) | Q(partner_b=survivor), review_status=ReviewStatus.ACCEPTED
    ):
        survivor_partners.add(
            union.partner_b_id if union.partner_a_id == survivor.pk else union.partner_a_id
        )
    for union in Union.objects.filter(
        Q(partner_a=dup) | Q(partner_b=dup), review_status=ReviewStatus.ACCEPTED
    ):
        other = union.partner_b_id if union.partner_a_id == dup.pk else union.partner_a_id
        if other == survivor.pk or other in survivor_partners:
            union.review_status = ReviewStatus.RETRACTED
            union.save(update_fields=["review_status"])
            moves["retracted_unions"].append(str(union.pk))
    own = moves["retracted_unions"]
    move_fk(Union, "partner_a", Union.objects.filter(partner_a=dup).exclude(pk__in=own))
    move_fk(Union, "partner_b", Union.objects.filter(partner_b=dup).exclude(pk__in=own))

    move_fk(AccountLink, "person", AccountLink.objects.filter(person=dup))

    # Records merged into the duplicate earlier now point straight at the survivor.
    move_fk(Person, "merged_into", Person.objects.filter(merged_into=dup))

    # A photo tagged with both people keeps one tag (the survivor's).
    from everybranch.scrapbook.models import PersonTag

    for tag in PersonTag.objects.filter(person=dup):
        if PersonTag.objects.filter(media_id=tag.media_id, person=survivor).exists():
            remove_row(PersonTag, tag.pk)

    # Everything else that points at a person: photos, stories, recipes, branches, circles…
    for model, field, many in _relations():
        if many:
            for obj in model.objects.filter(**{field: dup}):
                manager = getattr(obj, field)
                had = manager.filter(pk=survivor.pk).exists()
                manager.remove(dup)
                manager.add(survivor)
                moves["m2m"].append([model._meta.label, field, str(obj.pk), had])
        else:
            move_fk(model, field, model.objects.filter(**{field: dup}))

    dup.merged_into = survivor
    dup.visibility = Visibility.RESTRICTED
    dup.save(update_fields=["merged_into", "visibility"])
    merge_record = PersonMerge.objects.create(
        survivor=survivor, merged=dup, merged_by=user, reason=reason, moves=moves
    )
    refresh_person(survivor)
    refresh_person(dup)
    recompute_coverage()
    record(
        actor=user,
        category=Category.GENEALOGY,
        action="genealogy.people_merged",
        entity=survivor,
        summary=f"{user.display_name} merged a duplicate record of {survivor.display_name}",
        before={"merged": str(dup.pk)},
        reason=reason,
    )
    return merge_record


@transaction.atomic
def undo(merge_record: PersonMerge, user) -> None:
    from .services import recompute_coverage, refresh_person

    if merge_record.undone_at:
        raise MergeError("This merge was already undone.")
    m, survivor, dup = merge_record.moves, merge_record.survivor, merge_record.merged
    for label, field, pk, had in reversed(m.get("m2m", [])):
        obj = apps.get_model(label).objects.filter(pk=pk).first()
        if obj is None:
            continue
        manager = getattr(obj, field)
        if not had:
            manager.remove(survivor)
        manager.add(dup)
    for label, field, pks in reversed(m.get("fk", [])):
        apps.get_model(label).objects.filter(pk__in=pks).update(**{field: dup})
    for label, data in m.get("removed", []):
        model = apps.get_model(label)
        values = {}
        for f in model._meta.concrete_fields:
            if f.attname in data:
                raw = data[f.attname]
                values[f.attname] = None if raw in ("", "None") and f.null else f.to_python(raw)
        model.objects.create(**values)
    ParentChild.objects.filter(pk__in=m.get("retracted", [])).update(
        review_status=ReviewStatus.ACCEPTED
    )
    Union.objects.filter(pk__in=m.get("retracted_unions", [])).update(
        review_status=ReviewStatus.ACCEPTED
    )
    for label, pk in m.get("unpreferred", []):
        apps.get_model(label).objects.filter(pk=pk).update(is_preferred=True)
    dup.merged_into = None
    dup.visibility = m.get("visibility", Visibility.MEMBERS)
    dup.save(update_fields=["merged_into", "visibility"])
    merge_record.undone_at = timezone.now()
    merge_record.save(update_fields=["undone_at"])
    refresh_person(survivor)
    refresh_person(dup)
    recompute_coverage()
    record(
        actor=user,
        category=Category.GENEALOGY,
        action="genealogy.merge_undone",
        entity=survivor,
        summary=f"{user.display_name} undid a merge into {survivor.display_name}",
    )
