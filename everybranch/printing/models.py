"""Print and export jobs (SPEC §35–37).

The website only *records* a job. A separate worker process (``manage.py run_worker``) picks
jobs up from the database, renders PDFs with WeasyPrint or builds archives, and stores the result
through Django's storage API. Locally the worker is a Compose service; in production it runs on a
small container host next to the website, sharing the database and file storage
(docs/deployment.md). Finished files are dated editions that stay available afterwards.
"""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class JobKind(models.TextChoices):
    PEDIGREE = "pedigree", "Pedigree chart"
    DESCENDANTS = "descendants", "Descendant chart"
    GROUP_SHEET = "group_sheet", "Family group sheet"
    REGISTER = "register", "Genealogical register"
    BOOK = "book", "Family history book"
    ARCHIVE = "archive", "Full archive export"
    GEDCOM = "gedcom", "GEDCOM file"


class PrivacyMode(models.TextChoices):
    PUBLIC = "public", "Publicly approved information only"
    DECEASED = "deceased", "Deceased relatives only (no restricted content)"
    PERMITTED = "permitted", "Everything I'm allowed to see, including living relatives"


class PrintJob(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Waiting"
        RUNNING = "running", "Being prepared"
        DONE = "done", "Ready"
        FAILED = "failed", "Something went wrong"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=12, choices=JobKind.choices)
    privacy_mode = models.CharField(
        max_length=10, choices=PrivacyMode.choices, default=PrivacyMode.DECEASED
    )
    params = models.JSONField(default=dict)
    title = models.CharField(max_length=300)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="print_jobs"
    )
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.QUEUED)
    file = models.FileField(upload_to="editions/%Y/%m/", max_length=300, blank=True)
    content_type = models.CharField(max_length=100, blank=True)
    pages = models.PositiveIntegerField(null=True, blank=True)
    people_count = models.PositiveIntegerField(null=True, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}: {self.title}"

    @property
    def edition(self) -> str:
        when = self.finished_at or self.created_at
        return f"Edition of {when:%B %-d, %Y}"

    @property
    def filename(self) -> str:
        from django.utils.text import slugify

        ext = {"application/pdf": "pdf", "application/zip": "zip", "text/plain": "ged"}.get(
            self.content_type, "bin"
        )
        when = (self.finished_at or self.created_at).strftime("%Y-%m-%d")
        return f"{slugify(self.title)[:60] or self.kind}-{when}.{ext}"
