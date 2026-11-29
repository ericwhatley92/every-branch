from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone


class Category(models.TextChoices):
    ACCOUNT = "account", "Accounts and access"
    GENEALOGY = "genealogy", "Family tree and evidence"
    PUBLISHING = "publishing", "Public website"
    MODERATION = "moderation", "Moderation"
    ARCHIVE = "archive", "Archive and exports"
    SYSTEM = "system", "System"


class AuditEvent(models.Model):
    """An append-only record of an important action (SPEC §33).

    A database trigger (migration 0002) rejects UPDATE and DELETE, so history can't be
    rewritten even by application bugs. Secrets are scrubbed before saving
    (see services.record).
    """

    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    actor_label = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=Category.choices)
    action = models.CharField(max_length=100)
    entity_type = models.CharField(max_length=100, blank=True)
    entity_id = models.CharField(max_length=64, blank=True)
    entity_label = models.CharField(max_length=255, blank=True)
    summary = models.TextField()
    before = models.JSONField(null=True, blank=True, encoder=DjangoJSONEncoder)
    after = models.JSONField(null=True, blank=True, encoder=DjangoJSONEncoder)
    reason = models.TextField(blank=True)
    context = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)

    class Meta:
        ordering = ["-occurred_at", "-id"]
        indexes = [
            models.Index(fields=["category", "-occurred_at"], name="audit_cat_time_idx"),
            models.Index(fields=["entity_type", "entity_id"], name="audit_entity_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.occurred_at:%Y-%m-%d %H:%M} {self.actor_label}: {self.action}"
