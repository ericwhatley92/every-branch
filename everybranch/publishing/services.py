"""Publishing workflow: request → publisher review → immutable revision → (optional) unpublish."""

from __future__ import annotations

import difflib
import json

from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.policy import Cap, has_cap
from everybranch.scrapbook.models import MediaItem

from . import snapshots
from .models import Kind, Publication, PublicationRequest, PublishedRevision


class PublishError(Exception):
    pass


def _audit(actor, action, entity, summary, **extra):
    record(
        actor=actor,
        category=Category.PUBLISHING,
        action=action,
        entity=entity,
        summary=summary,
        **extra,
    )


def _require_publisher(user):
    if not has_cap(user, Cap.PUBLISH):
        raise PermissionDenied("Only publishers can do this.")


@transaction.atomic
def request_publication(kind: str, target_id, user, note: str = "") -> PublicationRequest:
    if not has_cap(user, Cap.CONTRIBUTE):
        raise PermissionDenied
    _, draft = snapshots.build(kind, target_id, user)
    if draft.blockers:
        raise PublishError(" ".join(draft.blockers))
    if PublicationRequest.objects.filter(
        kind=kind, target_id=target_id, status=PublicationRequest.Status.SUBMITTED
    ).exists():
        raise PublishError("This is already waiting for a publisher.")
    req = PublicationRequest.objects.create(
        kind=kind,
        target_id=target_id,
        requested_by=user,
        note=note,
        snapshot=draft.as_snapshot(),
        checklist=draft.as_checklist(),
    )
    _audit(
        user,
        "publishing.requested",
        req,
        f"{user.display_name} asked to publish “{draft.title}”",
        reason=note,
    )
    return req


def _unique_slug(kind: str, title: str) -> str:
    base = slugify(title)[:100] or kind
    slug, n = base, 2
    while Publication.objects.filter(kind=kind, slug=slug).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


def current_publication(kind: str, target_id) -> Publication | None:
    return Publication.objects.filter(kind=kind, target_id=target_id).first()


@transaction.atomic
def approve(
    req: PublicationRequest, publisher, *, acknowledge: bool = False, note: str = ""
) -> PublishedRevision:
    _require_publisher(publisher)
    req = PublicationRequest.objects.select_for_update().get(pk=req.pk)
    if req.status != PublicationRequest.Status.SUBMITTED:
        raise PublishError("This request has already been decided.")
    # Privacy can change after a request (someone's status, a new tag): check again now.
    _, fresh = snapshots.build(req.kind, req.target_id, req.requested_by)
    if fresh.blockers:
        raise PublishError("It can't be published now: " + " ".join(fresh.blockers))
    # Publish exactly what the publisher reviewed. If the record changed since the request
    # (a relative reclassified as living, a link restricted, an edit), the stored snapshot may
    # no longer be safe or accurate, so it must be requested and reviewed again.
    import json

    from django.core.serializers.json import DjangoJSONEncoder

    def normal(value):
        return json.loads(json.dumps(value, cls=DjangoJSONEncoder, sort_keys=True))

    if normal(fresh.as_snapshot()) != normal(req.snapshot):
        raise PublishError(
            "This has changed since it was requested, so the preview you reviewed is out of "
            "date. Ask for it to be requested again to review the current version."
        )
    if (req.checklist.get("warnings") or fresh.warnings) and not acknowledge:
        raise PublishError("Please confirm you've read the privacy notes.")
    snap = req.snapshot
    publication = current_publication(req.kind, req.target_id)
    if publication is None:
        publication = Publication.objects.create(
            kind=req.kind, target_id=req.target_id, slug=_unique_slug(req.kind, snap["title"])
        )
    number = (
        publication.revisions.order_by("-number").values_list("number", flat=True).first() or 0
    ) + 1
    revision = PublishedRevision(
        publication=publication,
        number=number,
        title=snap["title"],
        summary=snap.get("summary", ""),
        content=snap["content"],
        search_text=snapshots.search_text(snap),
        image_alt=snap.get("image_alt", ""),
        request=req,
        approved_by=publisher,
    )
    if media_id := snap.get("image_media_id"):
        media = MediaItem.objects.filter(pk=media_id).first()
        if media and media.display:
            # A separate public copy of the metadata-free display image: unpublishing or
            # changing the private item never affects (or exposes) anything else.
            with media.display.open("rb") as handle:
                revision.image.save(
                    f"{publication.slug}-{number}.jpg", ContentFile(handle.read()), save=False
                )
    revision.save()
    publication.current = revision
    publication.status = Publication.Status.PUBLISHED
    publication.unpublished_at = None
    publication.save()
    req.status = PublicationRequest.Status.APPROVED
    req.publisher = publisher
    req.decision_note = note
    req.decided_at = timezone.now()
    req.save()
    _audit(
        publisher,
        "publishing.published",
        publication,
        f"{publisher.display_name} published “{snap['title']}” (revision {number})",
        reason=note,
    )
    return revision


@transaction.atomic
def reject(req: PublicationRequest, publisher, note: str) -> None:
    _require_publisher(publisher)
    if req.status != PublicationRequest.Status.SUBMITTED:
        raise PublishError("Already decided.")
    req.status = PublicationRequest.Status.REJECTED
    req.publisher = publisher
    req.decision_note = note
    req.decided_at = timezone.now()
    req.save()
    _audit(
        publisher,
        "publishing.rejected",
        req,
        f"{publisher.display_name} decided not to publish “{req.snapshot.get('title')}”",
        reason=note,
    )


@transaction.atomic
def withdraw(req: PublicationRequest, user) -> None:
    if req.requested_by_id != user.pk or req.status != PublicationRequest.Status.SUBMITTED:
        raise PermissionDenied
    req.status = PublicationRequest.Status.WITHDRAWN
    req.save(update_fields=["status"])


@transaction.atomic
def unpublish(publication: Publication, publisher, reason: str) -> None:
    _require_publisher(publisher)
    if publication.status != Publication.Status.PUBLISHED:
        raise PublishError("It isn't published.")
    publication.status = Publication.Status.UNPUBLISHED
    publication.unpublished_at = timezone.now()
    publication.unpublished_reason = reason
    publication.save()
    _audit(
        publisher,
        "publishing.unpublished",
        publication,
        f"{publisher.display_name} unpublished “{publication.current.title}”",
        reason=reason,
    )


def _lines(content: dict, title: str, summary: str) -> list[str]:
    flat = {"title": title, "summary": summary, **content}
    return json.dumps(flat, indent=1, ensure_ascii=False, sort_keys=True).splitlines()


def changes_since_published(req: PublicationRequest) -> list[tuple[str, str]]:
    """Line diff between the live public version and this request (SPEC §31)."""
    publication = current_publication(req.kind, req.target_id)
    if not publication or not publication.current:
        return []
    old = publication.current
    diff = difflib.ndiff(
        _lines(old.content, old.title, old.summary),
        _lines(req.snapshot["content"], req.snapshot["title"], req.snapshot.get("summary", "")),
    )
    return [(line[0], line[2:]) for line in diff if line[0] in "+-"]


def public_url(publication: Publication) -> str:
    from django.urls import reverse

    names = {
        Kind.ARTICLE: "public:article",
        Kind.RECIPE: "public:recipe",
        Kind.PHOTO: "public:photo",
        Kind.PERSON: "public:person",
    }
    return reverse(names[publication.kind], args=[publication.slug])
