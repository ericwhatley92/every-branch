"""The review workflow (SPEC §23). Every step checks permission on the server and is audited."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.genealogy import integrity
from everybranch.genealogy.models import Person
from everybranch.genealogy.services import recompute_coverage, refresh_person
from everybranch.policy import Cap, has_cap

from . import ops
from .models import (
    OPEN_STATUSES,
    ChangeSet,
    ChangeSetStatus,
    ChangeStatus,
    Message,
    Op,
    ProposedChange,
)

GRAPH_OPS = frozenset({Op.ADD_PERSON, Op.ADD_PARENT_LINK, Op.ADD_UNION})


def _require_reviewer(user) -> None:
    if not has_cap(user, Cap.REVIEW_GENEALOGY):
        raise PermissionDenied("Only genealogy reviewers can do this.")


def _require_contributor(user) -> None:
    if not has_cap(user, Cap.CONTRIBUTE):
        raise PermissionDenied("Your account can't make contributions.")


def _audit(actor, changeset, action, summary, **extra):
    record(
        actor=actor,
        category=Category.GENEALOGY,
        action=action,
        entity=changeset,
        summary=summary,
        context={"changeset": str(changeset.pk)},
        **extra,
    )


def base_version_for(op: str, target_person=None, target_fact=None):
    if op == Op.CORRECT_FACT and target_fact is not None:
        return target_fact.row_version
    if target_person is not None and op in (Op.ADD_FACT, Op.ADD_NAME, Op.CORRECT_NAME):
        return target_person.row_version
    return None


@transaction.atomic
def create_changeset(
    *,
    submitter,
    title: str,
    reason: str,
    changes: list[dict],
    subject: Person | None = None,
    draft: bool = False,
) -> ChangeSet:
    """``changes``: dicts with op, payload and optional target_person / target_fact."""
    _require_contributor(submitter)
    if len(title) > 300:  # titles are built from names; keep them within the column
        title = title[:299] + "…"
    changeset = ChangeSet.objects.create(
        submitter=submitter,
        title=title,
        reason=reason,
        subject=subject,
        status=ChangeSetStatus.DRAFT if draft else ChangeSetStatus.SUBMITTED,
        submitted_at=None if draft else timezone.now(),
    )
    for i, spec in enumerate(changes):
        change = ProposedChange(
            changeset=changeset,
            op=spec["op"],
            payload=spec.get("payload", {}),
            target_person=spec.get("target_person"),
            target_fact=spec.get("target_fact"),
            base_version=base_version_for(
                spec["op"], spec.get("target_person"), spec.get("target_fact")
            ),
            sort_order=i,
        )
        errors = integrity.errors(ops.validate(change))
        if errors:
            raise ops.ChangeError(" ".join(str(e) for e in errors))
        change.save()
    _audit(
        submitter,
        changeset,
        "genealogy.contribution_drafted" if draft else "genealogy.contribution_submitted",
        f"{submitter.display_name} {'drafted' if draft else 'submitted'} “{title}”",
        reason=reason,
    )
    return changeset


@transaction.atomic
def submit_draft(changeset: ChangeSet, actor) -> None:
    if changeset.submitter_id != actor.pk or changeset.status != ChangeSetStatus.DRAFT:
        raise PermissionDenied
    changeset.status = ChangeSetStatus.SUBMITTED
    changeset.submitted_at = timezone.now()
    changeset.save(update_fields=["status", "submitted_at"])
    _audit(
        actor,
        changeset,
        "genealogy.contribution_submitted",
        f"{actor.display_name} submitted “{changeset.title}”",
    )


@transaction.atomic
def withdraw(changeset: ChangeSet, actor) -> None:
    if changeset.submitter_id != actor.pk:
        raise PermissionDenied
    if changeset.status not in OPEN_STATUSES | {ChangeSetStatus.DRAFT}:
        raise ops.ChangeError("This contribution has already been decided.")
    if changeset.changes.exclude(status=ChangeStatus.PENDING).exists():
        raise ops.ChangeError("Part of this contribution has already been decided.")
    changeset.status = ChangeSetStatus.WITHDRAWN
    changeset.decided_at = timezone.now()
    changeset.save(update_fields=["status", "decided_at"])
    _audit(
        actor,
        changeset,
        "genealogy.contribution_withdrawn",
        f"{actor.display_name} withdrew “{changeset.title}”",
    )


@transaction.atomic
def start_review(changeset: ChangeSet, reviewer) -> None:
    _require_reviewer(reviewer)
    if changeset.status != ChangeSetStatus.SUBMITTED:
        return
    changeset.status = ChangeSetStatus.UNDER_REVIEW
    changeset.reviewer = reviewer
    changeset.save(update_fields=["status", "reviewer"])
    _audit(
        reviewer,
        changeset,
        "genealogy.review_started",
        f"{reviewer.display_name} started reviewing “{changeset.title}”",
    )


def changeset_url(changeset: ChangeSet) -> str:
    return settings.SITE_URL.rstrip("/") + reverse("contributions:detail", args=[changeset.pk])


@transaction.atomic
def request_info(changeset: ChangeSet, reviewer, question: str) -> None:
    _require_reviewer(reviewer)
    if not changeset.is_open:
        raise ops.ChangeError("This contribution isn't open for review.")
    changeset.status = ChangeSetStatus.NEEDS_INFO
    changeset.reviewer = reviewer
    changeset.save(update_fields=["status", "reviewer"])
    Message.objects.create(
        changeset=changeset, author=reviewer, kind=Message.Kind.REQUEST_INFO, body=question
    )
    _audit(
        reviewer,
        changeset,
        "genealogy.info_requested",
        f"{reviewer.display_name} asked for more information about “{changeset.title}”",
        reason=question,
    )
    submitter = changeset.submitter
    transaction.on_commit(
        lambda: send_mail(
            "A question about your EveryBranch contribution",
            f"Hello {submitter.first_name},\n\n"
            f"{reviewer.display_name} has a question about your contribution "
            f"“{changeset.title}”:\n\n{question}\n\n"
            f"You can reply here:\n{changeset_url(changeset)}\n\n"
            "Thank you for adding to our book.\nEveryBranch\n",
            None,
            [submitter.email],
        )
    )


@transaction.atomic
def respond(changeset: ChangeSet, actor, body: str) -> None:
    if changeset.submitter_id != actor.pk:
        raise PermissionDenied
    if changeset.status not in OPEN_STATUSES:
        raise ops.ChangeError("This contribution is no longer open.")
    Message.objects.create(changeset=changeset, author=actor, kind=Message.Kind.RESPONSE, body=body)
    if changeset.status == ChangeSetStatus.NEEDS_INFO:
        changeset.status = (
            ChangeSetStatus.UNDER_REVIEW if changeset.reviewer_id else ChangeSetStatus.SUBMITTED
        )
        changeset.save(update_fields=["status"])
    _audit(
        actor,
        changeset,
        "genealogy.info_provided",
        f"{actor.display_name} replied about “{changeset.title}”",
    )


def comment(changeset: ChangeSet, actor, body: str) -> Message:
    if changeset.submitter_id != actor.pk:
        _require_reviewer(actor)
    return Message.objects.create(changeset=changeset, author=actor, body=body)


def _refresh(people: set, graph_changed: bool) -> None:
    for person in Person.objects.filter(pk__in=people):
        refresh_person(person)
    if graph_changed:
        recompute_coverage()


def recompute_status(changeset: ChangeSet) -> None:
    statuses = list(changeset.changes.values_list("status", flat=True))
    if not statuses or ChangeStatus.PENDING in statuses:
        if changeset.status == ChangeSetStatus.SUBMITTED and any(
            s != ChangeStatus.PENDING for s in statuses
        ):
            changeset.status = ChangeSetStatus.UNDER_REVIEW
            changeset.save(update_fields=["status"])
        return
    approved = sum(1 for s in statuses if s in (ChangeStatus.APPROVED, ChangeStatus.REVERTED))
    if approved == len(statuses):
        changeset.status = ChangeSetStatus.APPROVED
    elif approved == 0:
        changeset.status = ChangeSetStatus.REJECTED
    else:
        changeset.status = ChangeSetStatus.PARTIALLY_APPROVED
    changeset.decided_at = timezone.now()
    changeset.save(update_fields=["status", "decided_at"])


def _locked(change: ProposedChange) -> ProposedChange:
    """The change as it is now, locked: another reviewer may have decided it meanwhile."""
    return (
        ProposedChange.objects.select_for_update(of=("self",))
        .select_related("changeset", "target_person", "target_fact")
        .get(pk=change.pk)
    )


@transaction.atomic
def approve(change: ProposedChange, reviewer, decision: ops.Decision, note: str = "") -> None:
    _require_reviewer(reviewer)
    changeset = ChangeSet.objects.select_for_update().get(pk=change.changeset_id)
    original, change = change, _locked(change)
    if change.status != ChangeStatus.PENDING or not changeset.is_open:
        raise ops.ChangeError("This item has already been decided.")
    before = ops.current_value(change)
    description = ops.describe(change)
    applied, affected = ops.apply(change, decision)
    change.status = ChangeStatus.APPROVED
    change.applied = applied
    change.reviewer_note = note
    change.decided_by = reviewer
    change.decided_at = timezone.now()
    change.save()
    if changeset.reviewer_id is None:
        changeset.reviewer = reviewer
        changeset.save(update_fields=["reviewer"])
    _refresh(affected, change.op in GRAPH_OPS)
    _audit(
        reviewer,
        changeset,
        "genealogy.change_approved",
        f"Approved: {description}",
        before={"current": before} if before else None,
        after={"applied": applied, "confidence": decision.confidence, "mode": decision.mode},
        reason=note,
    )
    recompute_status(changeset)
    original.refresh_from_db()


@transaction.atomic
def reject(change: ProposedChange, reviewer, note: str) -> None:
    _require_reviewer(reviewer)
    changeset = ChangeSet.objects.select_for_update().get(pk=change.changeset_id)
    original, change = change, _locked(change)
    if change.status != ChangeStatus.PENDING or not changeset.is_open:
        raise ops.ChangeError("This item has already been decided.")
    change.status = ChangeStatus.REJECTED
    change.reviewer_note = note
    change.decided_by = reviewer
    change.decided_at = timezone.now()
    change.save()
    if changeset.reviewer_id is None:
        changeset.reviewer = reviewer
        changeset.save(update_fields=["reviewer"])
    _audit(
        reviewer,
        changeset,
        "genealogy.change_rejected",
        f"Not accepted: {ops.describe(change)}",
        reason=note,
    )
    recompute_status(changeset)
    original.refresh_from_db()


@transaction.atomic
def revert(change: ProposedChange, reviewer, reason: str) -> None:
    """Reverse an approval. The original decision and its audit entry are kept."""
    _require_reviewer(reviewer)
    ChangeSet.objects.select_for_update().get(pk=change.changeset_id)
    original, change = change, _locked(change)
    if change.status != ChangeStatus.APPROVED:
        raise ops.ChangeError("Only approved changes can be reversed.")
    if not reason.strip():
        raise ops.ChangeError("Explain why this approval is being reversed.")
    affected = ops.revert(change)
    change.status = ChangeStatus.REVERTED
    change.save(update_fields=["status"])
    _refresh(affected, change.op in GRAPH_OPS)
    _audit(
        reviewer,
        change.changeset,
        "genealogy.change_reverted",
        f"Reversed an earlier approval: {ops.describe(change)}",
        before={"applied": change.applied},
        reason=reason,
    )
    original.refresh_from_db()


def visible_to(changeset: ChangeSet, user) -> bool:
    return changeset.submitter_id == user.pk or has_cap(user, Cap.REVIEW_GENEALOGY)
