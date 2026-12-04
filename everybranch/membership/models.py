"""Joining EveryBranch: access requests, invitations, approval and settings.

See SPEC §9 and ADR-0005.

Invitation tokens are 256-bit random values. Only their SHA-256 is stored, so a database leak
doesn't reveal working links. A link works once, until it expires or is revoked.
"""

import hashlib
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from everybranch.genealogy.models import Circle, Person


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


class SiteSettings(models.Model):
    """Application settings an administrator can change (one row)."""

    invitation_days = models.PositiveSmallIntegerField(
        default=14, help_text="How long invitation links keep working"
    )
    member_invites_need_approval = models.BooleanField(
        default=False,
        help_text="When a member invites someone, an administrator or circle steward approves "
        "the new account before it can be used.",
    )
    max_open_member_invites = models.PositiveSmallIntegerField(default=10)
    shared_links_enabled = models.BooleanField(
        default=True,
        verbose_name="Members can share a group invitation link",
        help_text="One link several relatives can use for a short time; each confirms their "
        "email. Turning this off stops every shared link at once.",
    )
    family_name = models.CharField(
        max_length=200, default="Our Family", help_text="How the archive refers to itself"
    )

    class Meta:
        verbose_name_plural = "site settings"

    def __str__(self) -> str:
        return "Application settings"

    @classmethod
    def load(cls) -> "SiteSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AccessRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for a decision"
        NEEDS_INFO = "needs_info", "Asked for more information"
        APPROVED = "approved", "Approved — invitation sent"
        DECLINED = "declined", "Declined"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    email = models.EmailField()
    connection = models.TextField(help_text="How they're connected to the family")
    known_relatives = models.TextField(blank=True)
    other = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    admin_notes = models.TextField(blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} <{self.email}>"


class Invitation(models.Model):
    class Kind(models.TextChoices):
        ADMIN = "admin", "From an administrator"
        MEMBER = "member", "From a family member"

    class Status(models.TextChoices):
        ACTIVE = "active", "Waiting to be accepted"
        ACCEPTED = "accepted", "Accepted"
        REVOKED = "revoked", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.ADMIN)
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True, help_text="Optional for member invitations")
    relationship = models.CharField(
        max_length=300, blank=True, help_text="How the inviter knows them: “my cousin Sam”"
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    expires_at = models.DateTimeField()
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="invitations_sent"
    )
    access_request = models.ForeignKey(
        AccessRequest, null=True, blank=True, on_delete=models.SET_NULL, related_name="invitations"
    )
    roles = models.JSONField(default=list, help_text="Roles granted on acceptance")
    circles = models.ManyToManyField(Circle, blank=True, related_name="+")
    person = models.ForeignKey(
        Person,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Their own life page, if known",
    )
    message = models.TextField(blank=True)
    accepted_by = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invitation",
    )
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    sent_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Invitation for {self.name}"

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    @property
    def is_usable(self) -> bool:
        return self.status == self.Status.ACTIVE and not self.is_expired

    @property
    def display_status(self) -> str:
        if self.status == self.Status.ACTIVE and self.is_expired:
            return "Expired"
        return self.get_status_display()

    def set_token(self, days: int) -> str:
        token = new_token()
        self.token_hash = hash_token(token)
        self.expires_at = timezone.now() + timedelta(days=days)
        return token


class LinkRequest(models.Model):
    """A member says “this life page is me”; an administrator confirms (SPEC §10)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="link_requests"
    )
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="+")
    note = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.user} is {self.person}?"


class SharedLink(models.Model):
    """One invitation link for a group (a family chat, say). Anyone with it can ask to join, so
    it is short-lived, has a use limit, can be cancelled, and joining needs a confirmed email.
    People who join this way get no family circles: they see living relatives only at the
    basic level until an administrator or steward adds them to a circle."""

    DURATIONS = {"1h": timedelta(hours=1), "24h": timedelta(hours=24), "7d": timedelta(days=7)}
    DURATION_CHOICES = [("1h", "1 hour"), ("24h", "24 hours"), ("7d", "7 days")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="shared_links"
    )
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    max_uses = models.PositiveSmallIntegerField(default=10)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Shared link from {self.created_by}"

    @property
    def uses(self) -> int:
        return self.joins.count()

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    @property
    def is_usable(self) -> bool:
        return self.revoked_at is None and not self.is_expired and self.uses < self.max_uses

    @property
    def display_status(self) -> str:
        if self.revoked_at:
            return "Cancelled"
        if self.is_expired:
            return "Expired"
        if self.uses >= self.max_uses:
            return "Used up"
        return "Active"

    def set_token(self, duration: str) -> str:
        token = new_token()
        self.token_hash = hash_token(token)
        self.expires_at = timezone.now() + self.DURATIONS[duration]
        return token


class SharedLinkJoin(models.Model):
    """Someone who used a shared link. Their account is only created once they confirm their
    email; until then we keep the details they typed, with the password already hashed."""

    CONFIRM_DAYS = 3

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    link = models.ForeignKey(SharedLink, on_delete=models.CASCADE, related_name="joins")
    display_name = models.CharField(max_length=150)
    email = models.EmailField()
    relationship = models.CharField(max_length=300)
    password_hash = models.CharField(max_length=128, blank=True, editable=False)
    confirm_token_hash = models.CharField(max_length=64, unique=True, editable=False)
    confirm_expires_at = models.DateTimeField()
    created_at = models.DateTimeField(default=timezone.now)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="shared_link_join",
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.display_name} via {self.link}"

    @property
    def display_status(self) -> str:
        if self.confirmed_at:
            return "Joined"
        if timezone.now() >= self.confirm_expires_at:
            return "Never confirmed their email"
        return "Waiting for them to confirm their email"

    def set_confirm_token(self) -> str:
        token = new_token()
        self.confirm_token_hash = hash_token(token)
        self.confirm_expires_at = timezone.now() + timedelta(days=self.CONFIRM_DAYS)
        return token
