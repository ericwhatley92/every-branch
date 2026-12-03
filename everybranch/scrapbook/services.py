"""Scrapbook actions that need checks or audit: moderation, reports, tags, linked people."""

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.policy.items import can_moderate

from .files import process_upload
from .models import Comment, MediaItem, Moderation, PersonTag, Report


def create_media(*, user, upload, form) -> MediaItem:
    processed = process_upload(upload)
    item = form.save(commit=False)
    item.added_by = user
    form.apply_extras(item)
    item.original = processed.original
    item.original_name = processed.original_name
    item.content_type = processed.content_type
    item.size = processed.size
    item.sha256 = processed.sha256
    item.width, item.height = processed.width, processed.height
    if processed.display:
        item.display = processed.display
        item.thumbnail = processed.thumbnail
    item.save()
    form.save_m2m()
    return item


def add_tag(media: MediaItem, user, *, person=None, label="", position="") -> PersonTag:
    status = (
        PersonTag.Status.CONFIRMED if media.added_by_id == user.pk else PersonTag.Status.SUGGESTED
    )
    # Some callers pass raw form data; keep within the columns and on one line.
    label = " ".join((label or "").split())[:200]
    position = " ".join((position or "").split())[:100]
    return PersonTag.objects.create(
        media=media, person=person, label=label, position=position, status=status, suggested_by=user
    )


def confirm_tag(tag: PersonTag, user) -> None:
    if not (tag.media.added_by_id == user.pk or can_moderate(user)):
        raise PermissionDenied
    tag.status = PersonTag.Status.CONFIRMED
    tag.save(update_fields=["status"])


def remove_tag(tag: PersonTag, user) -> None:
    if not (
        tag.suggested_by_id == user.pk or tag.media.added_by_id == user.pk or can_moderate(user)
    ):
        raise PermissionDenied
    tag.delete()


def report(*, reporter, target_field: str, target, reason: str) -> Report:
    return Report.objects.create(reporter=reporter, reason=reason, **{target_field: target})


@transaction.atomic
def resolve_report(
    report_obj: Report, moderator, *, resolution: str, dismiss: bool, hide_target: bool
) -> None:
    if not can_moderate(moderator):
        raise PermissionDenied
    if hide_target:
        set_hidden(report_obj.target, moderator, hidden=True, reason=resolution)
    report_obj.status = Report.Status.DISMISSED if dismiss else Report.Status.RESOLVED
    report_obj.resolution = resolution
    report_obj.resolved_by = moderator
    report_obj.resolved_at = timezone.now()
    report_obj.save()
    record(
        actor=moderator,
        category=Category.MODERATION,
        action="moderation.report_" + ("dismissed" if dismiss else "resolved"),
        entity=report_obj,
        summary=f"{moderator.display_name} "
        f"{'dismissed' if dismiss else 'resolved'} a report about “{report_obj.target}”",
        reason=resolution,
    )


@transaction.atomic
def set_hidden(target, moderator, *, hidden: bool, reason: str = "") -> None:
    if not can_moderate(moderator):
        raise PermissionDenied
    if isinstance(target, Comment):
        target.hidden = hidden
        target.hidden_reason = reason if hidden else ""
        target.save(update_fields=["hidden", "hidden_reason"])
    else:
        target.moderation = Moderation.HIDDEN if hidden else Moderation.VISIBLE
        target.moderation_note = reason if hidden else ""
        target.save(update_fields=["moderation", "moderation_note"])
    record(
        actor=moderator,
        category=Category.MODERATION,
        action="moderation.hidden" if hidden else "moderation.restored",
        entity=target,
        summary=f"{moderator.display_name} {'hid' if hidden else 'restored'} “{target}”",
        reason=reason,
    )
