"""Unexpected errors, kept so they can be debugged later (docs/security.md, "Error log").

Reports stay in the archive's own database and are visible only to administrators. They hold
no form contents, cookies, passwords, file contents or program variables: only where the
error happened and what kind it was.
"""

import uuid

from django.db import models
from django.utils import timezone


class ErrorReport(models.Model):
    class Source(models.TextChoices):
        WEB = "web", "Website"
        WORKER = "worker", "Print worker"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=9, unique=True)  # e.g. 7F3A-21C9, shown to the person
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.WEB)
    fingerprint = models.CharField(max_length=16, db_index=True)  # groups repeats of one bug
    error_type = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    frames = models.JSONField(default=list)  # [{file, line, function, code}], no variables
    method = models.CharField(max_length=10, blank=True)
    path = models.CharField(max_length=500, blank=True)  # without the query string
    view = models.CharField(max_length=200, blank=True)
    user_id = models.CharField(max_length=64, blank=True)  # account id only, never a name
    context = models.JSONField(default=dict, blank=True)  # e.g. {"job": "<id>"} for the worker
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-occurred_at"]

    def __str__(self):
        return f"{self.code} {self.error_type}"
