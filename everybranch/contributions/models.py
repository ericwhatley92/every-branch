"""Proposed changes to the historical record (SPEC §21–23).

A ChangeSet is one submission ("I found Hannah's ship record"). It holds one or more
ProposedChanges, each decided on its own so a submission can be partially approved. Nothing in
the genealogy archive changes until a reviewer approves an item; ``ops.apply`` then writes it in
a single transaction and records what it did, so the approval can be reverted later without
rewriting history.
"""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from everybranch.genealogy.models import Fact, ParentChild, Person, Union


class ChangeSetStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under review"
    NEEDS_INFO = "needs_info", "Needs more information"
    APPROVED = "approved", "Approved"
    PARTIALLY_APPROVED = "partially_approved", "Partially approved"
    REJECTED = "rejected", "Not accepted"
    WITHDRAWN = "withdrawn", "Withdrawn"


OPEN_STATUSES = frozenset(
    {ChangeSetStatus.SUBMITTED, ChangeSetStatus.UNDER_REVIEW, ChangeSetStatus.NEEDS_INFO}
)
EDITABLE_STATUSES = frozenset({ChangeSetStatus.DRAFT, ChangeSetStatus.NEEDS_INFO})


class ChangeSet(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    submitter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="changesets"
    )
    title = models.CharField(max_length=300)
    reason = models.TextField(help_text="How do you know? Where did this come from?")
    status = models.CharField(
        max_length=20, choices=ChangeSetStatus.choices, default=ChangeSetStatus.SUBMITTED
    )
    subject = models.ForeignKey(
        Person,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="changesets",
        help_text="The main person this is about, for listing.",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewing",
    )
    created_at = models.DateTimeField(default=timezone.now)
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-submitted_at", "-created_at"]

    def __str__(self) -> str:
        return self.title

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_STATUSES


class Op(models.TextChoices):
    ADD_FACT = "add_fact", "Add a life event or detail"
    CORRECT_FACT = "correct_fact", "Correct a life event or detail"
    ADD_PERSON = "add_person", "Add a relative"
    ADD_PARENT_LINK = "add_parent_link", "Connect a parent and child"
    ADD_UNION = "add_union", "Connect partners"
    ADD_NAME = "add_name", "Add another name"
    CORRECT_NAME = "correct_name", "Correct a name"
    ADD_SOURCE = "add_source", "Add a historical source"


class ChangeStatus(models.TextChoices):
    PENDING = "pending", "Waiting for review"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Not accepted"
    REVERTED = "reverted", "Approved, later reversed"


class ProposedChange(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    changeset = models.ForeignKey(ChangeSet, on_delete=models.CASCADE, related_name="changes")
    op = models.CharField(max_length=20, choices=Op.choices)
    target_person = models.ForeignKey(
        Person, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    target_fact = models.ForeignKey(
        Fact, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    target_link = models.ForeignKey(
        ParentChild, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    target_union = models.ForeignKey(
        Union, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # row_version of the target when the proposal was made (stale-change detection).
    base_version = models.PositiveIntegerField(null=True, blank=True)
    payload = models.JSONField(default=dict)
    status = models.CharField(
        max_length=10, choices=ChangeStatus.choices, default=ChangeStatus.PENDING
    )
    reviewer_note = models.TextField(blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    applied = models.JSONField(
        default=dict, blank=True, help_text="What the approval created or changed, for revert."
    )
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self) -> str:
        return f"{self.get_op_display()} ({self.get_status_display()})"


class Message(models.Model):
    """The conversation on a change set: questions, answers, decisions."""

    class Kind(models.TextChoices):
        COMMENT = "comment", "Comment"
        REQUEST_INFO = "request_info", "Asked for more information"
        RESPONSE = "response", "Replied"
        DECISION = "decision", "Decision"

    changeset = models.ForeignKey(ChangeSet, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=14, choices=Kind.choices, default=Kind.COMMENT)
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} on {self.changeset}"
