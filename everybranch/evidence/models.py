"""Historical sources and the citations linking them to claims (SPEC §17)."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from everybranch.core.models import fuzzy_date_fields, get_fuzzy
from everybranch.genealogy.models import Fact, ParentChild, PersonName, Union, Visibility


class Repository(models.Model):
    name = models.CharField(max_length=300)
    location = models.CharField(max_length=300, blank=True)
    url = models.URLField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "repositories"

    def __str__(self) -> str:
        return self.name


class SourceType(models.TextChoices):
    BIRTH_RECORD = "birth_record", "Birth record"
    DEATH_RECORD = "death_record", "Death record"
    MARRIAGE_RECORD = "marriage_record", "Marriage record"
    CENSUS = "census", "Census record"
    OBITUARY = "obituary", "Obituary"
    CEMETERY = "cemetery", "Cemetery record"
    HEADSTONE = "headstone", "Headstone"
    FAMILY_BIBLE = "family_bible", "Family Bible"
    LETTER = "letter", "Letter"
    NEWSPAPER = "newspaper", "Newspaper article"
    MILITARY = "military", "Military record"
    COURT = "court", "Court or legal record"
    BOOK = "book", "Book"
    ONLINE_TREE = "online_tree", "Online family tree"
    TESTIMONY = "testimony", "Personal testimony"
    ORAL_HISTORY = "oral_history", "Oral history"
    OTHER = "other", "Other"


class Derivation(models.TextChoices):
    ORIGINAL = "original", "Original record"
    DERIVATIVE = "derivative", "Copy, transcription or index"
    AUTHORED = "authored", "Authored work (secondary source)"
    TESTIMONY = "testimony", "Personal recollection"


class Source(fuzzy_date_fields("date")):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=400)
    source_type = models.CharField(max_length=20, choices=SourceType.choices)
    derivation = models.CharField(
        max_length=12, choices=Derivation.choices, default=Derivation.ORIGINAL
    )
    author = models.CharField(max_length=300, blank=True, help_text="Author or issuing body")
    repository = models.ForeignKey(Repository, null=True, blank=True, on_delete=models.SET_NULL)
    record_identifier = models.CharField(max_length=200, blank=True)
    url = models.URLField(blank=True)
    citation_text = models.TextField(blank=True)
    transcription = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    accessed_on = models.DateField(null=True, blank=True)
    visibility = models.CharField(
        max_length=12, choices=Visibility.choices, default=Visibility.MEMBERS
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["title"]

    @property
    def date(self):
        return get_fuzzy(self, "date")

    def __str__(self) -> str:
        return self.title


class Stance(models.TextChoices):
    SUPPORTS = "supports", "Supports"
    CONTRADICTS = "contradicts", "Contradicts"
    MENTIONS = "mentions", "Mentions"


class Citation(models.Model):
    """Links a source to exactly one claim: a fact, a name, or a relationship."""

    source = models.ForeignKey(Source, on_delete=models.PROTECT, related_name="citations")
    fact = models.ForeignKey(
        Fact, null=True, blank=True, on_delete=models.CASCADE, related_name="citations"
    )
    person_name = models.ForeignKey(
        PersonName, null=True, blank=True, on_delete=models.CASCADE, related_name="citations"
    )
    parent_child = models.ForeignKey(
        ParentChild, null=True, blank=True, on_delete=models.CASCADE, related_name="citations"
    )
    union = models.ForeignKey(
        Union, null=True, blank=True, on_delete=models.CASCADE, related_name="citations"
    )
    detail = models.CharField(max_length=300, blank=True, help_text="Page, line, entry")
    stance = models.CharField(max_length=12, choices=Stance.choices, default=Stance.SUPPORTS)
    note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        fact__isnull=False,
                        person_name__isnull=True,
                        parent_child__isnull=True,
                        union__isnull=True,
                    )
                    | Q(
                        fact__isnull=True,
                        person_name__isnull=False,
                        parent_child__isnull=True,
                        union__isnull=True,
                    )
                    | Q(
                        fact__isnull=True,
                        person_name__isnull=True,
                        parent_child__isnull=False,
                        union__isnull=True,
                    )
                    | Q(
                        fact__isnull=True,
                        person_name__isnull=True,
                        parent_child__isnull=True,
                        union__isnull=False,
                    )
                ),
                name="citation_has_one_target",
            )
        ]

    def __str__(self) -> str:
        return f"{self.source} ({self.stance})"
