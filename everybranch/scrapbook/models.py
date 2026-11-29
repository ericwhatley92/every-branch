"""The family scrapbook (SPEC §21, §24–27, §32): photographs and documents, memories and stories,
recipes, family mysteries, comments and reports.

Scrapbook items appear to family members as soon as they're shared (no pre-approval), subject to
their visibility and moderation. They never change the reviewed genealogy record; a reviewer can
cite them as evidence instead. Who may see what is decided only in ``everybranch.policy.items``.
"""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from everybranch.core.models import fuzzy_date_fields, get_fuzzy
from everybranch.genealogy.models import Branch, Circle, Person, Place


class ItemVisibility(models.TextChoices):
    MEMBERS = "members", "All family members"
    CIRCLE = "circle", "One family circle"
    RESTRICTED = "restricted", "Only me, the people it's about, and family historians"


class Moderation(models.TextChoices):
    VISIBLE = "visible", "Visible"
    HIDDEN = "hidden", "Hidden by a moderator"


class ScrapbookItem(models.Model):
    """Shared fields: who added it, who can see it, and moderation state."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    visibility = models.CharField(
        max_length=12, choices=ItemVisibility.choices, default=ItemVisibility.MEMBERS
    )
    circle = models.ForeignKey(
        Circle, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    moderation = models.CharField(
        max_length=10, choices=Moderation.choices, default=Moderation.VISIBLE
    )
    moderation_note = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class MediaKind(models.TextChoices):
    PHOTO = "photo", "Photograph"
    DOCUMENT = "document", "Historical document"
    RECIPE_CARD = "recipe_card", "Recipe card"


class MediaItem(ScrapbookItem, fuzzy_date_fields("date")):
    kind = models.CharField(max_length=12, choices=MediaKind.choices, default=MediaKind.PHOTO)
    title = models.CharField(max_length=300, blank=True, help_text="A short caption")
    description = models.TextField(blank=True, help_text="What's happening, and its history")
    place = models.ForeignKey(Place, null=True, blank=True, on_delete=models.SET_NULL)
    creator = models.CharField(
        max_length=200, blank=True, help_text="Who took the photo or made the document, if known"
    )
    tags = models.CharField(max_length=300, blank=True, help_text="Comma-separated")
    branches = models.ManyToManyField(Branch, blank=True, related_name="media")

    # Files. Paths are random and never served directly; see scrapbook.files.
    original = models.FileField(upload_to="originals/%Y/%m/", max_length=300)
    original_name = models.CharField(max_length=255, blank=True)
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField(default=0)
    sha256 = models.CharField(max_length=64, db_index=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    display = models.FileField(upload_to="derived/%Y/%m/", max_length=300, blank=True)
    thumbnail = models.FileField(upload_to="derived/%Y/%m/", max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title or self.original_name or "Untitled"

    @property
    def date(self):
        return get_fuzzy(self, "date")

    @property
    def is_image(self) -> bool:
        return bool(self.display)

    @property
    def tag_list(self) -> list[str]:
        return [t.strip() for t in self.tags.split(",") if t.strip()]


class PersonTag(models.Model):
    """Who appears in a photograph (or is named in a document). Unidentified people are welcome."""

    class Status(models.TextChoices):
        SUGGESTED = "suggested", "Suggested"
        CONFIRMED = "confirmed", "Confirmed"

    media = models.ForeignKey(MediaItem, on_delete=models.CASCADE, related_name="person_tags")
    person = models.ForeignKey(
        Person, null=True, blank=True, on_delete=models.CASCADE, related_name="media_tags"
    )
    label = models.CharField(
        max_length=200, blank=True, help_text="e.g. “woman on the left, maybe a neighbour”"
    )
    position = models.CharField(
        max_length=100, blank=True, help_text="Where they are: “back row, second from left”"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUGGESTED)
    suggested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(person__isnull=False) | ~Q(label=""),
                name="persontag_has_person_or_label",
            ),
        ]

    def __str__(self) -> str:
        return str(self.person or self.label)


class MemoryKind(models.TextChoices):
    MEMORY = "memory", "Memory"
    STORY = "story", "Family story"


class Memory(ScrapbookItem, fuzzy_date_fields("period")):
    """A personal recollection or family story. Always labelled as such, never as verified fact."""

    kind = models.CharField(max_length=8, choices=MemoryKind.choices, default=MemoryKind.MEMORY)
    title = models.CharField(max_length=300)
    body = models.TextField()
    people = models.ManyToManyField(Person, blank=True, related_name="memories")
    branches = models.ManyToManyField(Branch, blank=True, related_name="memories")
    media = models.ManyToManyField(MediaItem, blank=True, related_name="memories")

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "memories"

    def __str__(self) -> str:
        return self.title

    @property
    def period(self):
        return get_fuzzy(self, "period")


class Recipe(ScrapbookItem):
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    story = models.TextField(blank=True, help_text="The story behind the recipe")
    credited_person = models.ForeignKey(
        Person,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="recipes_credited",
        help_text="The relative this recipe comes from",
    )
    credited_text = models.CharField(
        max_length=200,
        blank=True,
        help_text="If they aren't in the archive: “Aunt Bea's neighbour”",
    )
    ingredients = models.TextField(help_text="One per line, as written — “a good handful” is fine")
    instructions = models.TextField()
    prep_time = models.CharField(max_length=60, blank=True)
    cook_time = models.CharField(max_length=60, blank=True)
    servings = models.CharField(max_length=60, blank=True, help_text="Serves or makes…")
    category = models.CharField(max_length=60, blank=True)
    tags = models.CharField(max_length=300, blank=True)
    notes = models.TextField(blank=True, help_text="Variations, tips, substitutions")
    card = models.ForeignKey(
        MediaItem,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Photo of the original card",
    )
    photos = models.ManyToManyField(MediaItem, blank=True, related_name="recipes")
    people = models.ManyToManyField(Person, blank=True, related_name="recipes")
    branches = models.ManyToManyField(Branch, blank=True, related_name="recipes")

    class Meta:
        ordering = ["title"]

    def __str__(self) -> str:
        return self.title

    @property
    def ingredient_lines(self) -> list[str]:
        return [line.strip() for line in self.ingredients.splitlines() if line.strip()]

    @property
    def instruction_steps(self) -> list[str]:
        return (
            [p.strip() for p in self.instructions.split("\n\n") if p.strip()]
            if "\n\n" in self.instructions
            else [line.strip() for line in self.instructions.splitlines() if line.strip()]
        )


class QuestionStatus(models.TextChoices):
    OPEN = "open", "Open"
    IN_PROGRESS = "in_progress", "Research in progress"
    AWAITING = "awaiting", "Awaiting information"
    RESOLVED = "resolved", "Resolved"
    INCONCLUSIVE = "inconclusive", "Inconclusive"


class ResearchQuestion(ScrapbookItem):
    title = models.CharField(max_length=300, help_text="e.g. “Who were Esther's parents?”")
    description = models.TextField()
    status = models.CharField(
        max_length=14, choices=QuestionStatus.choices, default=QuestionStatus.OPEN
    )
    resolution = models.TextField(blank=True)
    people = models.ManyToManyField(Person, blank=True, related_name="research_questions")
    branches = models.ManyToManyField(Branch, blank=True, related_name="research_questions")
    media = models.ManyToManyField(MediaItem, blank=True, related_name="research_questions")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


TARGETS = ("media", "memory", "recipe", "question")


def _one_target() -> Q:
    cond = Q(pk__in=[])
    for name in TARGETS:
        others = {f"{o}__isnull": True for o in TARGETS if o != name}
        cond |= Q(**{f"{name}__isnull": False}, **others)
    return cond


class Comment(models.Model):
    media = models.ForeignKey(
        MediaItem, null=True, blank=True, on_delete=models.CASCADE, related_name="comments"
    )
    memory = models.ForeignKey(
        Memory, null=True, blank=True, on_delete=models.CASCADE, related_name="comments"
    )
    recipe = models.ForeignKey(
        Recipe, null=True, blank=True, on_delete=models.CASCADE, related_name="comments"
    )
    question = models.ForeignKey(
        ResearchQuestion, null=True, blank=True, on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    edited_at = models.DateTimeField(null=True, blank=True)
    hidden = models.BooleanField(default=False)
    hidden_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [models.CheckConstraint(condition=_one_target(), name="comment_one_target")]

    def __str__(self) -> str:
        return f"Comment by {self.author}"

    @property
    def target(self):
        return self.media or self.memory or self.recipe or self.question


class Report(models.Model):
    """Someone flagged content as inappropriate, wrong, or too private (SPEC §24, §30, §32)."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved — action taken"
        DISMISSED = "dismissed", "Dismissed — no action needed"

    media = models.ForeignKey(
        MediaItem, null=True, blank=True, on_delete=models.CASCADE, related_name="reports"
    )
    memory = models.ForeignKey(
        Memory, null=True, blank=True, on_delete=models.CASCADE, related_name="reports"
    )
    recipe = models.ForeignKey(
        Recipe, null=True, blank=True, on_delete=models.CASCADE, related_name="reports"
    )
    question = models.ForeignKey(
        ResearchQuestion, null=True, blank=True, on_delete=models.CASCADE, related_name="reports"
    )
    comment = models.ForeignKey(
        Comment, null=True, blank=True, on_delete=models.CASCADE, related_name="reports"
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    resolution = models.TextField(blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Report: {self.reason[:40]}"

    @property
    def target(self):
        return self.comment or self.media or self.memory or self.recipe or self.question
