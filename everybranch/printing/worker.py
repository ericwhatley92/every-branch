"""The job runner. Uses ``SELECT … FOR UPDATE SKIP LOCKED`` so several workers can run safely."""

from __future__ import annotations

import logging
import traceback
from datetime import timedelta

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from everybranch.audit.models import Category
from everybranch.audit.services import record

from .models import JobKind, PrintJob

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


def claim_next() -> PrintJob | None:
    with transaction.atomic():
        job = (
            PrintJob.objects.select_for_update(skip_locked=True)
            .filter(status=PrintJob.Status.QUEUED)
            .order_by("created_at")
            .first()
        )
        if job is None:
            return None
        job.status = PrintJob.Status.RUNNING
        job.started_at = timezone.now()
        job.attempts += 1
        job.save(update_fields=["status", "started_at", "attempts"])
        return job


def render(job: PrintJob) -> tuple[bytes, str, dict]:
    """Returns (file bytes, content type, extra fields)."""
    from . import books, charts, exports

    if job.kind == JobKind.ARCHIVE:
        return exports.archive_zip(job), "application/zip", {}
    if job.kind == JobKind.GEDCOM:
        return exports.gedcom(job).encode("utf-8"), "text/plain", {}
    builders = {
        JobKind.PEDIGREE: charts.pedigree_pdf,
        JobKind.DESCENDANTS: charts.descendants_pdf,
        JobKind.GROUP_SHEET: charts.group_sheet_pdf,
        JobKind.REGISTER: books.register_pdf,
        JobKind.BOOK: books.book_pdf,
    }
    pdf, pages, people = builders[job.kind](job)
    return pdf, "application/pdf", {"pages": pages, "people_count": people}


STALE_AFTER = timedelta(minutes=30)


def requeue_stale() -> int:
    """Jobs left "running" by a worker that crashed or was stopped go back in the queue (or
    fail after MAX_ATTEMPTS), so they can't block someone's prints forever."""
    cutoff = timezone.now() - STALE_AFTER
    stale = PrintJob.objects.filter(status=PrintJob.Status.RUNNING, started_at__lt=cutoff)
    failed = stale.filter(attempts__gte=MAX_ATTEMPTS).update(
        status=PrintJob.Status.FAILED, error="The print worker stopped while preparing this."
    )
    return failed + stale.update(status=PrintJob.Status.QUEUED)


def process(job: PrintJob) -> PrintJob:
    try:
        data, content_type, extra = render(job)
        job.file.save(job.filename, ContentFile(data), save=False)
    except Exception as exc:  # noqa: BLE001 — record any failure on the job for the user
        log.exception("Print job %s failed", job.pk)
        from everybranch.errors.capture import record as record_error

        record_error(exc, source="worker", context={"job": str(job.pk), "kind": job.kind})
        job.status = (
            PrintJob.Status.QUEUED
            if job.attempts < MAX_ATTEMPTS and not isinstance(exc, ValueError)
            else PrintJob.Status.FAILED
        )
        job.error = f"{exc}\n\n{traceback.format_exc()[-2000:]}"
        job.save(update_fields=["status", "error"])
        return job
    job.content_type = content_type
    for key, value in extra.items():
        setattr(job, key, value)
    job.finished_at = timezone.now()
    job.status = PrintJob.Status.DONE
    job.save()
    if job.kind in (JobKind.ARCHIVE, JobKind.GEDCOM, JobKind.BOOK):
        record(
            actor=job.requested_by,
            category=Category.ARCHIVE,
            action=f"archive.{job.kind}_generated",
            entity=job,
            summary=f"{job.get_kind_display()} generated for "
            f"{job.requested_by.display_name} ({job.get_privacy_mode_display()})",
        )
    return job


def run_once() -> bool:
    requeue_stale()
    job = claim_next()
    if job is None:
        return False
    process(job)
    return True
