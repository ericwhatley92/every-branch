"""Historical articles and the public publishing workflow (SPEC §7–8, §31, ADR-0003).

The public website never reads private records. A member asks for something to be published,
EveryBranch builds a *frozen snapshot* of exactly what would be shown (with living people
anonymized and children removed), and a publisher approves that snapshot. Each approval becomes an
immutable ``PublishedRevision`` served at a permanent URL. Editing the private original changes
nothing publicly until a new revision is approved.
"""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from everybranch.evidence.models import Source
from everybranch.genealogy.models import Branch, Person, Place
from everybranch.scrapbook.models import MediaItem


class Article(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft (only you and publishers)"
        SHARED = "shared", "Shared with the family"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=300)
    summary = models.TextField(blank=True, help_text="One or two sentences")
    body = models.TextField(
        help_text="Write in plain text. Use a blank line between paragraphs, "
        "## for a heading, *italics* and **bold**."
    )
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.DRAFT)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="articles"
    )
    category = models.CharField(
        max_length=80, blank=True, help_text="e.g. Ancestors, Places, Traditions, Military service"
    )
    tags = models.CharField(max_length=300, blank=True)
    featured_image = models.ForeignKey(
        MediaItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    images = models.ManyToManyField(MediaItem, blank=True, related_name="articles")
    people = models.ManyToManyField(Person, blank=True, related_name="articles")
    branches = models.ManyToManyField(Branch, blank=True, related_name="articles")
    places = models.ManyToManyField(Place, blank=True, related_name="articles")
    sources = models.ManyToManyField(Source, blank=True, related_name="articles")
    related = models.ManyToManyField("self", blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return self.title


class ArticleRevision(models.Model):
    """Private edit history of an article (SPEC §8 "revision history")."""

    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="revisions")
    title = models.CharField(max_length=300)
    summary = models.TextField(blank=True)
    body = models.TextField()
    edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    edited_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-edited_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.edited_at:%Y-%m-%d})"


class Kind(models.TextChoices):
    ARTICLE = "article", "Article"
    RECIPE = "recipe", "Recipe"
    PHOTO = "photo", "Photograph"
    PERSON = "person", "Life page"


class PublicationRequest(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Waiting for a publisher"
        APPROVED = "approved", "Published"
        REJECTED = "rejected", "Not published"
        WITHDRAWN = "withdrawn", "Withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=8, choices=Kind.choices)
    target_id = models.UUIDField()
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    note = models.TextField(blank=True)
    snapshot = models.JSONField(help_text="Exactly what would be published, frozen at request")
    checklist = models.JSONField(default=dict)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUBMITTED)
    publisher = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decision_note = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Publish {self.get_kind_display().lower()}: {self.snapshot.get('title', '')}"


class Publication(models.Model):
    """One public page (article, recipe, photo or life page) and its permanent URL."""

    class Status(models.TextChoices):
        PUBLISHED = "published", "Published"
        UNPUBLISHED = "unpublished", "Unpublished"

    kind = models.CharField(max_length=8, choices=Kind.choices)
    target_id = models.UUIDField()
    slug = models.SlugField(max_length=120)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PUBLISHED)
    current = models.ForeignKey(
        "PublishedRevision", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    first_published_at = models.DateTimeField(default=timezone.now)
    unpublished_at = models.DateTimeField(null=True, blank=True)
    unpublished_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-first_published_at"]
        constraints = [
            models.UniqueConstraint(fields=["kind", "target_id"], name="one_publication_per_item"),
            models.UniqueConstraint(fields=["kind", "slug"], name="publication_slug_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} /{self.slug}/"

    @property
    def is_live(self) -> bool:
        return self.status == self.Status.PUBLISHED and self.current_id is not None


class PublishedRevision(models.Model):
    """An approved, immutable version of a public page."""

    publication = models.ForeignKey(Publication, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=300)
    summary = models.TextField(blank=True)
    content = models.JSONField()
    search_text = models.TextField(blank=True)
    image = models.FileField(upload_to="public/%Y/%m/", max_length=300, blank=True)
    image_alt = models.CharField(max_length=300, blank=True)
    request = models.ForeignKey(
        PublicationRequest, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    published_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(fields=["publication", "number"], name="revision_number_unique")
        ]

    def __str__(self) -> str:
        return f"{self.title} (revision {self.number})"
