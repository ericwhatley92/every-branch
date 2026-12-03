"""What each kind of proposed change means: validation, description, apply and revert.

``apply`` runs inside the caller's transaction, re-checks genealogy integrity against the
*current* archive, and returns a record of exactly what it created or changed. ``revert`` uses
that record to undo an approval by retracting what it added and restoring what it replaced.
Nothing is deleted from history: retracted claims stay in the database and the audit log.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.db.models import Q

from everybranch.core.fuzzydate import FuzzyDate, FuzzyDateError
from everybranch.core.models import set_fuzzy
from everybranch.evidence.models import Citation, Derivation, Source, SourceType
from everybranch.genealogy import integrity
from everybranch.genealogy.models import (
    SINGULAR_FACT_TYPES,
    Confidence,
    Fact,
    FactType,
    LivingStatus,
    NameType,
    ParentChild,
    ParentKind,
    Person,
    PersonName,
    Place,
    ReviewStatus,
    Sex,
    Union,
    UnionKind,
    UnionStatus,
)

from .models import Op, ProposedChange


class ChangeError(Exception):
    """The change can't be applied as it stands (message is shown to the reviewer)."""


class ApplyMode:
    PREFER_NEW = (
        "prefer_new"  # new value becomes the displayed one; the old one stays as an alternative
    )
    ALTERNATIVE = "alternative"  # keep the current value displayed; record the new one alongside
    REPLACE = "replace"  # the old claim was simply wrong: supersede it

    CHOICES = [
        (PREFER_NEW, "Show the new value; keep the old one as an alternative"),
        (ALTERNATIVE, "Keep the current value; record the new one as an alternative"),
        (REPLACE, "Replace the old value (it was a mistake)"),
    ]


@dataclass
class Decision:
    mode: str = ApplyMode.PREFER_NEW
    confidence: str = Confidence.PROBABLE
    mark_disputed: bool = False
    acknowledge_stale: bool = False


# --- helpers ------------------------------------------------------------------------------
def parse_date(text: str) -> FuzzyDate:
    try:
        return FuzzyDate.parse(text or "")
    except FuzzyDateError as exc:
        raise ChangeError(str(exc)) from exc


def resolve_place(text: str) -> Place | None:
    text = (text or "").strip()
    if not text:
        return None
    found = Place.objects.filter(Q(full_name__iexact=text) | Q(name__iexact=text)).first()
    if found:
        return found
    # Never longer than the columns (the form limits full names to 400 already).
    return Place.objects.create(name=text.split(",")[0].strip()[:200], full_name=text[:400])


def fact_summary(fact_type: str, date: str, place: str, value: str = "") -> str:
    label = FactType(fact_type).label if fact_type in FactType.values else fact_type
    parts = [label]
    if value:
        parts.append(f"“{value}”")
    fd = parse_date(date) if date else FuzzyDate.unknown()
    if fd.is_known:
        parts.append(fd.display())
    if place:
        parts.append(f"in {place}")
    return " ".join(parts)


def describe_fact(fact: Fact) -> str:
    return fact_summary(
        fact.fact_type,
        fact.date.display() if fact.date.is_known else "",
        str(fact.place) if fact.place else "",
        fact.value,
    )


NAME_PARTS = ("prefix", "given", "middle", "surname", "suffix")


def name_text(parts: dict) -> str:
    """A name from its parts, e.g. Dr. Hannah Ruth Brennan, Jr."""
    text = " ".join(parts.get(k) or "" for k in NAME_PARTS[:4] if parts.get(k))
    if parts.get("suffix"):
        text = f"{text}, {parts['suffix']}" if text else parts["suffix"]
    return text or "(no name)"


def corrected_name(change: ProposedChange) -> PersonName | None:
    """The name a CORRECT_NAME change is about (it must belong to the change's person)."""
    return PersonName.objects.filter(
        pk=change.payload.get("name_id"), person_id=change.target_person_id
    ).first()


def _bump(obj) -> None:
    obj.row_version = (obj.row_version or 0) + 1


def _new_fact(*, person=None, union=None, data: dict, confidence: str, preferred: bool) -> Fact:
    fact = Fact(
        person=person,
        union=union,
        fact_type=data["fact_type"],
        value=data.get("value", ""),
        description=data.get("description", ""),
        place=resolve_place(data.get("place", "")),
        confidence=confidence,
        is_preferred=False,
    )
    set_fuzzy(fact, parse_date(data.get("date", "")))
    fact.save()
    if preferred:
        make_preferred(fact)
    return fact


def make_preferred(fact: Fact) -> list:
    """Make ``fact`` the displayed claim of its type; returns ids of facts that lost the flag."""
    siblings = Fact.objects.filter(fact_type=fact.fact_type, is_preferred=True).exclude(pk=fact.pk)
    siblings = (
        siblings.filter(person=fact.person) if fact.person_id else siblings.filter(union=fact.union)
    )
    previous = list(siblings.values_list("pk", flat=True))
    for other in siblings:
        other.is_preferred = False
        _bump(other)
        other.save(update_fields=["is_preferred", "row_version"])
    fact.is_preferred = True
    fact.save(update_fields=["is_preferred"])
    return [str(pk) for pk in previous]


def _cite(change: ProposedChange, *, fact=None, link=None, union=None, name=None) -> dict:
    evidence = change.payload.get("evidence") or {}
    if not (evidence.get("source_id") or evidence.get("new_source")):
        return {}
    created = {}
    if evidence.get("source_id"):
        source = Source.objects.get(pk=evidence["source_id"])
    else:
        spec = evidence["new_source"]
        source = Source(
            title=spec["title"],
            source_type=spec.get("source_type") or SourceType.OTHER,
            derivation=spec.get("derivation") or Derivation.ORIGINAL,
            author=spec.get("author", ""),
            transcription=spec.get("transcription", ""),
            url=spec.get("url", ""),
            created_by=change.changeset.submitter,
        )
        set_fuzzy(source, parse_date(spec.get("date", "")))
        source.save()
        created["source"] = str(source.pk)
    citation = Citation.objects.create(
        source=source,
        fact=fact,
        parent_child=link,
        union=union,
        person_name=name,
        detail=evidence.get("detail", ""),
        note=evidence.get("note", ""),
        created_by=change.changeset.submitter,
    )
    created["citation"] = citation.pk
    return created


# --- descriptions (shown to reviewers and submitters) ---------------------------------------
def describe(change: ProposedChange) -> str:
    p = change.payload
    if change.op == Op.ADD_FACT:
        return f"Add to {change.target_person}: {fact_summary(**_fact_fields(p))}"
    if change.op == Op.CORRECT_FACT:
        return (
            f"Change {change.target_fact.get_fact_type_display().lower()} of "
            f"{change.target_fact.person or 'a couple'} to: {fact_summary(**_fact_fields(p))}"
        )
    if change.op == Op.ADD_PERSON:
        name = " ".join(x for x in (p.get("given"), p.get("middle"), p.get("surname")) if x)
        if not p.get("relationship"):
            return f"Add {name or 'an unnamed person'} to the family tree"
        rel = {"parent": "a parent of", "child": "a child of", "partner": "a partner of"}[
            p["relationship"]
        ]
        text = f"Add {name or 'an unnamed person'} as {rel} {change.target_person}"
        other = Person.objects.filter(pk=p.get("other_parent") or None).first()
        return f"{text} and {other}" if other and p["relationship"] == "child" else text
    if change.op == Op.ADD_PARENT_LINK:
        parent, child = Person.objects.get(pk=p["parent_id"]), Person.objects.get(pk=p["child_id"])
        kind = ParentKind(p.get("kind", ParentKind.BIOLOGICAL)).label.lower()
        return f"Record {parent} as a {kind} parent of {child}"
    if change.op == Op.ADD_UNION:
        a, b = Person.objects.get(pk=p["partner_a"]), Person.objects.get(pk=p["partner_b"])
        return f"Record {a} and {b} as {UnionKind(p.get('kind', 'marriage')).label.lower()}"
    if change.op == Op.ADD_NAME:
        name = " ".join(x for x in (p.get("given"), p.get("surname")) if x)
        return (
            f"Add the {NameType(p['name_type']).label.lower()} “{name}” for {change.target_person}"
        )
    if change.op == Op.CORRECT_NAME:
        name = corrected_name(change)
        kind = name.get_name_type_display().lower() if name else "name"
        return f"Change {change.target_person}'s {kind} to “{name_text(p)}”"
    if change.op == Op.ADD_SOURCE:
        title = (p.get("evidence") or {}).get("new_source", {}).get("title", "a source")
        about = (
            f" for {change.target_fact.get_fact_type_display().lower()} of "
            f"{change.target_fact.person}"
            if change.target_fact
            else ""
        )
        return f"Add the source “{title}”{about}"
    return change.get_op_display()


def proposed_value(change: ProposedChange) -> str:
    if change.op in (Op.ADD_FACT, Op.CORRECT_FACT):
        return fact_summary(**_fact_fields(change.payload))
    if change.op == Op.CORRECT_NAME:
        return name_text(change.payload)
    return ""


def current_value(change: ProposedChange, fact_ok=None) -> str:
    """What the archive says now. ``fact_ok(fact)`` decides which facts the reader may see
    (restricted facts and contact details stay hidden from ordinary members)."""
    fact_ok = fact_ok or (lambda fact: True)
    if change.op == Op.CORRECT_FACT and change.target_fact:
        fact = change.target_fact
        if not fact_ok(fact):
            return "Not shown (restricted)"
        return f"{describe_fact(fact)} ({fact.get_confidence_display().lower()})"
    if change.op == Op.CORRECT_NAME:
        name = corrected_name(change)
        return f"{name.full()} ({name.get_name_type_display().lower()})" if name else ""
    if change.op == Op.ADD_FACT and change.target_person:
        existing = [
            f
            for f in Fact.objects.filter(
                person=change.target_person,
                fact_type=change.payload.get("fact_type"),
                review_status=ReviewStatus.ACCEPTED,
            )
            if fact_ok(f)
        ]
        if existing:
            return "; ".join(describe_fact(f) for f in existing)
        return "Nothing recorded yet"
    return ""


def _fact_fields(p: dict) -> dict:
    return {
        "fact_type": p["fact_type"],
        "date": p.get("date", ""),
        "place": p.get("place", ""),
        "value": p.get("value", ""),
    }


# One-line payload values and their database limits. Checked for every change, however it
# arrived (forms, the tree's JSON endpoints), so nothing too long or spanning lines reaches a
# reviewer only to fail when approved.
LINE_LIMITS = {
    "given": 150, "middle": 150, "surname": 150, "married_surname": 150, "nickname": 150,
    "prefix": 50, "suffix": 50, "value": 300,
    "date": 100, "born": 100, "died": 100, "married": 100,
    "place": 400, "born_place": 400, "died_place": 400, "married_place": 400,
}  # fmt: skip
SOURCE_LIMITS = {"title": 400, "author": 300, "date": 100}


def _line_issues(values: dict, limits: dict) -> list[integrity.Issue]:
    issues = []
    for key, limit in limits.items():
        value = values.get(key)
        if not isinstance(value, str):
            continue
        if "\n" in value or "\r" in value:
            issues.append(integrity.error(key, f"“{key.replace('_', ' ')}” must be on one line."))
        elif len(value) > limit:
            issues.append(
                integrity.error(
                    key, f"“{key.replace('_', ' ')}” is too long (at most {limit} characters)."
                )
            )
    return issues


# --- validation (at submission and again before applying) -----------------------------------
def validate(change: ProposedChange) -> list[integrity.Issue]:
    """Errors block submission and approval; warnings are shown to the reviewer."""
    p = change.payload
    issues: list[integrity.Issue] = _line_issues(p, LINE_LIMITS)
    evidence = p.get("evidence") or {}
    issues += _line_issues(evidence.get("new_source") or {}, SOURCE_LIMITS)
    if len(evidence.get("detail") or "") > 300:
        issues.append(integrity.error("detail", "The source detail is too long (at most 300)."))
    if change.op in (Op.ADD_FACT, Op.CORRECT_FACT):
        if p.get("fact_type") not in FactType.values:
            issues.append(integrity.error("fact_type", "Choose what kind of event this is."))
        try:
            parse_date(p.get("date", ""))
        except ChangeError as exc:
            issues.append(integrity.error("date", str(exc)))
        if not any(p.get(k) for k in ("date", "place", "value", "description")):
            issues.append(integrity.error("empty", "Add at least a date, a place or a detail."))
    elif change.op == Op.ADD_PERSON:
        if not (p.get("given") or p.get("surname")):
            issues.append(integrity.error("name", "Add at least a first name or a surname."))
        if bool(p.get("relationship")) != bool(change.target_person_id):
            issues.append(
                integrity.error("relationship", "Say how this person is related, and to whom.")
            )
        for key in ("born", "died"):
            try:
                parse_date(p.get(key, ""))
            except ChangeError as exc:
                issues.append(integrity.error(key, str(exc)))
        if p.get("other_parent"):
            other = Person.objects.filter(pk=p["other_parent"]).first()
            if p.get("relationship") != "child":
                issues.append(integrity.error("other_parent", "Only a child has another parent."))
            elif other is None or str(other.pk) == str(change.target_person_id):
                message = "Choose a different person as the other parent."
                issues.append(integrity.error("other_parent", message))
    elif change.op == Op.ADD_PARENT_LINK:
        parent = Person.objects.filter(pk=p.get("parent_id")).first()
        child = Person.objects.filter(pk=p.get("child_id")).first()
        if not parent or not child:
            issues.append(integrity.error("missing", "Both people must exist in the archive."))
        else:
            issues.extend(
                integrity.check_parent_child(parent, child, p.get("kind", ParentKind.BIOLOGICAL))
            )
    elif change.op == Op.ADD_UNION:
        if p.get("partner_a") == p.get("partner_b"):
            issues.append(integrity.error("self_union", "A person can't be their own partner."))
        elif (
            Union.objects.filter(review_status=ReviewStatus.ACCEPTED)
            .filter(
                Q(partner_a=p.get("partner_a"), partner_b=p.get("partner_b"))
                | Q(partner_a=p.get("partner_b"), partner_b=p.get("partner_a"))
            )
            .exists()
        ):
            issues.append(
                integrity.error("duplicate", "These two are already recorded as partners.")
            )
    elif change.op == Op.ADD_NAME:
        if not (p.get("given") or p.get("surname")):
            issues.append(integrity.error("name", "Add the name."))
    elif change.op == Op.CORRECT_NAME:
        name = corrected_name(change)
        if name is None:
            issues.append(integrity.error("missing", "That name is no longer in the archive."))
        elif not (p.get("given") or p.get("surname")):
            issues.append(integrity.error("name", "Keep at least a first name or a surname."))
        elif all((p.get(k) or "") == getattr(name, k) for k in NAME_PARTS):
            issues.append(integrity.error("unchanged", "Nothing has changed in the name."))
    elif change.op == Op.ADD_SOURCE:
        if not (p.get("evidence") or {}).get("new_source", {}).get("title"):
            issues.append(integrity.error("title", "Give the source a title."))
    return issues


def stale_reason(change: ProposedChange) -> str:
    """Non-empty if the record changed after this proposal was written (SPEC §23)."""
    if change.base_version is None:
        return ""
    if change.op == Op.CORRECT_FACT and change.target_fact:
        fact = Fact.objects.get(pk=change.target_fact_id)
        if fact.row_version != change.base_version or fact.review_status != ReviewStatus.ACCEPTED:
            return "This detail has been changed since the suggestion was made."
    elif change.target_person_id:
        person = Person.objects.get(pk=change.target_person_id)
        if person.row_version != change.base_version:
            return f"{person}'s record has been changed since the suggestion was made."
    return ""


# --- apply ----------------------------------------------------------------------------------
def apply(change: ProposedChange, decision: Decision) -> tuple[dict, set]:
    """Apply one approved change. Returns (applied record, ids of people affected)."""
    errors = integrity.errors(validate(change))
    if errors:
        raise ChangeError(" ".join(str(e) for e in errors))
    stale = stale_reason(change)
    if stale and not decision.acknowledge_stale:
        raise ChangeError(f"{stale} Review the current record, then confirm to apply anyway.")

    p = change.payload
    applied: dict = {"op": change.op}
    affected: set = set()

    if change.op == Op.ADD_FACT:
        person = Person.objects.select_for_update().get(pk=change.target_person_id)
        singular = p["fact_type"] in SINGULAR_FACT_TYPES
        has_preferred = Fact.objects.filter(
            person=person, fact_type=p["fact_type"], is_preferred=True
        ).exists()
        preferred = singular and (decision.mode != ApplyMode.ALTERNATIVE or not has_preferred)
        before = list(
            Fact.objects.filter(
                person=person, fact_type=p["fact_type"], is_preferred=True
            ).values_list("pk", flat=True)
        )
        fact = _new_fact(person=person, data=p, confidence=decision.confidence, preferred=preferred)
        applied.update(fact=str(fact.pk), unpreferred=[str(x) for x in before] if preferred else [])
        applied.update(_cite(change, fact=fact))
        _bump(person)
        person.save(update_fields=["row_version"])
        affected.add(person.pk)

    elif change.op == Op.CORRECT_FACT:
        old = Fact.objects.select_for_update().get(pk=change.target_fact_id)
        applied.update(
            old_fact=str(old.pk),
            old_preferred=old.is_preferred,
            old_status=old.review_status,
            old_confidence=old.confidence,
        )
        new = _new_fact(
            person=old.person,
            union=old.union,
            data=p,
            confidence=decision.confidence,
            preferred=False,
        )
        unpreferred: list = []
        if decision.mode in (ApplyMode.PREFER_NEW, ApplyMode.REPLACE):
            unpreferred = make_preferred(new)
            # make_preferred cleared the flag in the database; don't write the stale copy back.
            old.refresh_from_db(fields=["is_preferred", "row_version"])
        if decision.mode == ApplyMode.REPLACE:
            old.review_status = ReviewStatus.SUPERSEDED
            old.is_preferred = False
        if decision.mark_disputed and decision.mode != ApplyMode.REPLACE:
            old.confidence = Confidence.DISPUTED
            new.confidence = Confidence.DISPUTED
            new.save(update_fields=["confidence"])
        _bump(old)
        old.save()
        applied.update(fact=str(new.pk), unpreferred=unpreferred)
        applied.update(_cite(change, fact=new))
        if old.person_id:
            affected.add(old.person_id)
        else:
            affected |= {old.union.partner_a_id, old.union.partner_b_id} - {None}

    elif change.op == Op.ADD_PERSON:
        # No relative: someone new, not yet connected to anyone (e.g. the tree's first person).
        anchor = Person.objects.get(pk=change.target_person_id) if change.target_person_id else None
        person = Person.objects.create(
            living_status=p.get("living_status") or LivingStatus.UNKNOWN,
            sex=p.get("sex") or Sex.UNKNOWN,
            created_by=change.changeset.submitter,
        )
        PersonName.objects.create(
            person=person,
            given=p.get("given", ""),
            middle=p.get("middle", ""),
            surname=p.get("surname", ""),
            name_type=NameType.BIRTH,
            is_preferred=True,
            confidence=decision.confidence,
        )
        if p.get("married_surname"):
            PersonName.objects.create(
                person=person,
                given=p.get("given", ""),
                surname=p["married_surname"],
                name_type=NameType.MARRIED,
            )
        if (p.get("nickname") or "").strip():
            PersonName.objects.create(
                person=person, given=p["nickname"].strip(), name_type=NameType.NICKNAME
            )
        facts = []
        for key, fact_type, where in (
            ("born", FactType.BIRTH, "born_place"),
            ("died", FactType.DEATH, "died_place"),
        ):
            if p.get(key) or p.get(where):
                facts.append(
                    _new_fact(
                        person=person,
                        data={
                            "fact_type": fact_type,
                            "date": p.get(key, ""),
                            "place": p.get(where, ""),
                        },
                        confidence=decision.confidence,
                        preferred=True,
                    )
                )
        applied.update(person=str(person.pk), facts=[str(f.pk) for f in facts])
        rel = p.get("relationship") or ""
        if anchor is None:
            pass
        elif rel in ("parent", "child"):
            parent, child = (person, anchor) if rel == "parent" else (anchor, person)
            errors = integrity.errors(integrity.check_parent_child(parent, child))
            if errors:
                raise ChangeError(" ".join(str(e) for e in errors))
            link = ParentChild.objects.create(
                parent=parent,
                child=child,
                kind=p.get("parent_kind") or ParentKind.BIOLOGICAL,
                confidence=decision.confidence,
                created_by=change.changeset.submitter,
            )
            applied["link"] = str(link.pk)
            applied.update(_cite(change, link=link))
            if rel == "child" and p.get("other_parent"):
                # The child's other parent, already in the tree (e.g. the anchor's partner).
                other = Person.objects.get(pk=p["other_parent"])
                errors = integrity.errors(integrity.check_parent_child(other, person))
                if errors:
                    raise ChangeError(" ".join(str(e) for e in errors))
                second = ParentChild.objects.create(
                    parent=other,
                    child=person,
                    kind=p.get("parent_kind") or ParentKind.BIOLOGICAL,
                    confidence=decision.confidence,
                    created_by=change.changeset.submitter,
                )
                applied["other_link"] = str(second.pk)
                affected.add(other.pk)
        else:
            union = Union.objects.create(
                partner_a=anchor,
                partner_b=person,
                kind=p.get("union_kind") or UnionKind.MARRIAGE,
                status=p.get("union_status") or UnionStatus.UNKNOWN,
                confidence=decision.confidence,
                created_by=change.changeset.submitter,
            )
            applied["union"] = str(union.pk)
            applied.update(_cite(change, union=union))
        affected |= {person.pk, anchor.pk} if anchor else {person.pk}

    elif change.op == Op.ADD_PARENT_LINK:
        link = ParentChild.objects.create(
            parent_id=p["parent_id"],
            child_id=p["child_id"],
            kind=p.get("kind") or ParentKind.BIOLOGICAL,
            confidence=decision.confidence,
            created_by=change.changeset.submitter,
        )
        applied["link"] = str(link.pk)
        applied.update(_cite(change, link=link))
        affected |= {link.parent_id, link.child_id}

    elif change.op == Op.ADD_UNION:
        union = Union.objects.create(
            partner_a_id=p["partner_a"],
            partner_b_id=p["partner_b"],
            kind=p.get("kind") or UnionKind.MARRIAGE,
            status=p.get("status") or UnionStatus.UNKNOWN,
            confidence=decision.confidence,
            created_by=change.changeset.submitter,
        )
        applied["union"] = str(union.pk)
        if p.get("married"):
            fact = _new_fact(
                union=union,
                data={
                    "fact_type": FactType.MARRIAGE,
                    "date": p["married"],
                    "place": p.get("married_place", ""),
                },
                confidence=decision.confidence,
                preferred=True,
            )
            applied["facts"] = [str(fact.pk)]
        applied.update(_cite(change, union=union))
        affected |= {union.partner_a_id, union.partner_b_id}

    elif change.op == Op.ADD_NAME:
        person = Person.objects.select_for_update().get(pk=change.target_person_id)
        name = PersonName.objects.create(
            person=person,
            name_type=p["name_type"],
            given=p.get("given", ""),
            middle=p.get("middle", ""),
            surname=p.get("surname", ""),
            confidence=decision.confidence,
            sort_order=person.names.count(),
        )
        applied["name"] = name.pk
        applied.update(_cite(change, name=name))
        _bump(person)
        person.save(update_fields=["row_version"])
        affected.add(person.pk)

    elif change.op == Op.CORRECT_NAME:
        person = Person.objects.select_for_update().get(pk=change.target_person_id)
        name = PersonName.objects.select_for_update().get(pk=p["name_id"], person=person)
        applied["name_before"] = {"id": name.pk, **{k: getattr(name, k) for k in NAME_PARTS}}
        for key in NAME_PARTS:
            setattr(name, key, (p.get(key) or "").strip())
        _bump(name)
        name.save()
        applied.update(_cite(change, name=name))
        _bump(person)
        person.save(update_fields=["row_version"])
        affected.add(person.pk)

    elif change.op == Op.ADD_SOURCE:
        applied.update(_cite(change, fact=change.target_fact) if change.target_fact else {})
        if not change.target_fact:
            spec = p["evidence"]["new_source"]
            source = Source(
                title=spec["title"],
                source_type=spec.get("source_type") or "other",
                derivation=spec.get("derivation") or Derivation.ORIGINAL,
                transcription=spec.get("transcription", ""),
                created_by=change.changeset.submitter,
            )
            set_fuzzy(source, parse_date(spec.get("date", "")))
            source.save()
            applied["source"] = str(source.pk)
        if change.target_fact and change.target_fact.person_id:
            affected.add(change.target_fact.person_id)

    return applied, affected


# --- revert -------------------------------------------------------------------------------
def revert(change: ProposedChange) -> set:
    """Undo an approval using its ``applied`` record. Returns ids of people affected."""
    a = change.applied or {}
    affected: set = set()

    def retract_fact(fact_id):
        fact = Fact.objects.filter(pk=fact_id).first()
        if fact:
            fact.review_status = ReviewStatus.RETRACTED
            fact.is_preferred = False
            _bump(fact)
            fact.save()
            if fact.person_id:
                affected.add(fact.person_id)

    for fact_id in [a.get("fact"), *(a.get("facts") or [])]:
        if fact_id:
            retract_fact(fact_id)
    for fact_id in a.get("unpreferred") or []:
        fact = Fact.objects.filter(pk=fact_id, review_status=ReviewStatus.ACCEPTED).first()
        if fact:
            make_preferred(fact)
    if a.get("old_fact"):
        old = Fact.objects.get(pk=a["old_fact"])
        old.review_status = a.get("old_status", ReviewStatus.ACCEPTED)
        old.confidence = a.get("old_confidence", old.confidence)
        _bump(old)
        old.save()
        if a.get("old_preferred"):
            make_preferred(old)
        if old.person_id:
            affected.add(old.person_id)
    for key in ("link", "other_link"):
        if a.get(key):
            link = ParentChild.objects.get(pk=a[key])
            link.review_status = ReviewStatus.RETRACTED
            _bump(link)
            link.save()
            affected |= {link.parent_id, link.child_id}
    if a.get("union"):
        union = Union.objects.get(pk=a["union"])
        union.review_status = ReviewStatus.RETRACTED
        _bump(union)
        union.save()
        affected |= {union.partner_a_id, union.partner_b_id} - {None}
    if a.get("name"):
        name = PersonName.objects.filter(pk=a["name"]).first()
        if name:
            affected.add(name.person_id)
            name.delete()
    if a.get("name_before"):  # a corrected name goes back to what it said before
        before = dict(a["name_before"])
        name = PersonName.objects.filter(pk=before.pop("id")).first()
        if name:
            for key, value in before.items():
                setattr(name, key, value)
            _bump(name)
            name.save()
            affected.add(name.person_id)
    if a.get("citation"):
        Citation.objects.filter(pk=a["citation"]).delete()
    if a.get("source"):
        # A source this approval created goes too, unless something else now cites it.
        source = Source.objects.filter(pk=a["source"]).first()
        if (
            source
            and not Citation.objects.filter(source=source).exists()
            and not source.articles.exists()
        ):
            source.delete()
    if a.get("person"):
        # The person stays (other records may point at them) but is hidden from members.
        Person.objects.filter(pk=a["person"]).update(visibility="restricted")
        affected.add(a["person"])
    return {pk for pk in affected if pk}
