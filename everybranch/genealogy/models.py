"""The genealogy graph: people, names, facts (historical claims), relationships, circles, branches.

See docs/PROPOSAL.md §4 and docs/adr/0002-privacy-model.md. Key ideas:

* Facts are claims. A person may have several birth facts; at most one is *preferred*.
  Approval (review_status), confidence and visibility are independent fields.
* Relationships are records (ParentChild, Union). Siblings, step-parents, grandparents etc. are
  derived, never stored.
* Person carries *cached* summary columns (display name, birth/death, privacy tier, search text)
  recomputed by ``services.refresh_person`` whenever its facts or names change.
"""

import uuid

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from everybranch.core.models import fuzzy_date_fields, get_fuzzy


class Confidence(models.TextChoices):
    VERIFIED = "verified", "Verified"
    PROBABLE = "probable", "Probable"
    UNVERIFIED = "unverified", "Unverified"
    DISPUTED = "disputed", "Disputed"


UNCERTAIN = frozenset({Confidence.UNVERIFIED, Confidence.DISPUTED})

CONFIDENCE_HELP = {
    Confidence.VERIFIED: "Strong evidence supports this.",
    Confidence.PROBABLE: "Credible evidence exists, but it isn't conclusive.",
    Confidence.UNVERIFIED: "There isn't enough evidence yet.",
    Confidence.DISPUTED: "Records disagree about this.",
}


class ReviewStatus(models.TextChoices):
    ACCEPTED = "accepted", "Accepted into the archive"
    SUPERSEDED = "superseded", "Superseded"
    RETRACTED = "retracted", "Retracted"


class Visibility(models.TextChoices):
    MEMBERS = "members", "Family members"
    RESTRICTED = "restricted", "Restricted"


class LivingStatus(models.TextChoices):
    LIVING = "living", "Living"
    DECEASED = "deceased", "Deceased"
    UNKNOWN = "unknown", "Unknown"


class Sex(models.TextChoices):
    FEMALE = "female", "Female"
    MALE = "male", "Male"
    OTHER = "other", "Other (as recorded)"
    UNKNOWN = "unknown", "Unknown"


class PrivacyTier(models.TextChoices):
    HISTORICAL = "historical", "Historical"
    LIVING_ADULT = "living_adult", "Living adult"
    MINOR = "minor", "Living child"


class Tracked(models.Model):
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    row_version = models.PositiveIntegerField(default=1)

    class Meta:
        abstract = True


class Place(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200, help_text="Short name, e.g. “Millbrook”")
    full_name = models.CharField(
        max_length=400, help_text="e.g. “Millbrook, Ashford County, Ohio, USA”"
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self) -> str:
        return self.full_name or self.name


class Person(Tracked, fuzzy_date_fields("birth"), fuzzy_date_fields("death")):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    living_status = models.CharField(
        max_length=10, choices=LivingStatus.choices, default=LivingStatus.UNKNOWN
    )
    sex = models.CharField(max_length=10, choices=Sex.choices, default=Sex.UNKNOWN)
    visibility = models.CharField(
        max_length=12, choices=Visibility.choices, default=Visibility.MEMBERS
    )
    summary = models.TextField(blank=True, help_text="A sentence or two about this person.")
    biography = models.TextField(blank=True)

    # --- cached summary (services.refresh_person) ---------------------------------------
    display_name = models.CharField(max_length=300, blank=True)
    # The name with a nickname in it, e.g. Hannah “Nan” Whitlow; blank without a nickname.
    known_as = models.CharField(max_length=300, blank=True)
    given_name = models.CharField(max_length=150, blank=True)
    sort_name = models.CharField(max_length=300, blank=True, db_index=True)
    birth_place = models.CharField(max_length=400, blank=True)
    death_place = models.CharField(max_length=400, blank=True)
    has_death_record = models.BooleanField(default=False)
    # Set when this record was found to be a duplicate and merged into another (merge.py).
    merged_into = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="merged_records"
    )
    privacy_tier = models.CharField(
        max_length=14, choices=PrivacyTier.choices, default=PrivacyTier.LIVING_ADULT
    )
    # Lower-case search text at three disclosure levels (see policy.people).
    search_full = models.TextField(blank=True, default="")
    search_basic = models.TextField(blank=True, default="")
    search_minimal = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["sort_name"]
        indexes = [
            GinIndex(
                fields=["search_full"], name="person_search_full_trgm", opclasses=["gin_trgm_ops"]
            ),
            GinIndex(
                fields=["search_basic"], name="person_search_basic_trgm", opclasses=["gin_trgm_ops"]
            ),
            GinIndex(
                fields=["search_minimal"], name="person_search_min_trgm", opclasses=["gin_trgm_ops"]
            ),
            models.Index(fields=["privacy_tier"], name="person_tier_idx"),
        ]

    def __str__(self) -> str:
        return self.display_name or "Unnamed person"

    @property
    def can_be_invited(self) -> bool:
        """A living adult with no account yet. Children and the dead aren't invited by name."""
        return (
            self.privacy_tier == PrivacyTier.LIVING_ADULT
            and not AccountLink.objects.filter(person=self).exists()
        )

    @property
    def birth(self):
        return get_fuzzy(self, "birth")

    @property
    def death(self):
        return get_fuzzy(self, "death")


class NameType(models.TextChoices):
    BIRTH = "birth", "Birth name"
    MARRIED = "married", "Married name"
    ALIAS = "alias", "Also known as"
    NICKNAME = "nickname", "Nickname (goes by)"
    RELIGIOUS = "religious", "Religious name"
    ANGLICIZED = "anglicized", "Anglicized name"
    OTHER = "other", "Other name"


class PersonName(Tracked):
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="names")
    name_type = models.CharField(max_length=12, choices=NameType.choices, default=NameType.BIRTH)
    prefix = models.CharField(max_length=50, blank=True)
    given = models.CharField(max_length=150, blank=True)
    middle = models.CharField(max_length=150, blank=True)
    surname = models.CharField(max_length=150, blank=True)
    suffix = models.CharField(max_length=50, blank=True)
    is_preferred = models.BooleanField(default=False)
    confidence = models.CharField(
        max_length=12, choices=Confidence.choices, default=Confidence.PROBABLE
    )
    note = models.TextField(blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-is_preferred", "sort_order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["person"], condition=Q(is_preferred=True), name="one_preferred_name"
            )
        ]

    def full(self) -> str:
        parts = [self.prefix, self.given, self.middle, self.surname]
        text = " ".join(p for p in parts if p)
        if self.suffix:
            text = f"{text}, {self.suffix}" if text else self.suffix
        return text or "(no name recorded)"

    def __str__(self) -> str:
        return self.full()


class UnionKind(models.TextChoices):
    MARRIAGE = "marriage", "Marriage"
    CIVIL_UNION = "civil_union", "Civil union"
    PARTNERSHIP = "partnership", "Partnership"
    UNKNOWN = "unknown", "Relationship"


class UnionStatus(models.TextChoices):
    ONGOING = "ongoing", "Together"
    DIVORCED = "divorced", "Divorced"
    SEPARATED = "separated", "Separated"
    WIDOWED = "widowed", "Ended by death"
    ANNULLED = "annulled", "Annulled"
    ENDED = "ended", "Ended"
    UNKNOWN = "unknown", "Unknown"


class Union(Tracked):
    """A marriage or partnership. Either partner may be unknown (NULL)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    partner_a = models.ForeignKey(
        Person, null=True, blank=True, on_delete=models.PROTECT, related_name="unions_as_a"
    )
    partner_b = models.ForeignKey(
        Person, null=True, blank=True, on_delete=models.PROTECT, related_name="unions_as_b"
    )
    kind = models.CharField(max_length=12, choices=UnionKind.choices, default=UnionKind.MARRIAGE)
    status = models.CharField(
        max_length=10, choices=UnionStatus.choices, default=UnionStatus.UNKNOWN
    )
    confidence = models.CharField(
        max_length=12, choices=Confidence.choices, default=Confidence.PROBABLE
    )
    review_status = models.CharField(
        max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.ACCEPTED
    )
    visibility = models.CharField(
        max_length=12, choices=Visibility.choices, default=Visibility.MEMBERS
    )
    notes = models.TextField(blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(partner_a__isnull=True)
                | Q(partner_b__isnull=True)
                | ~Q(partner_a=F("partner_b")),
                name="union_partners_differ",
            ),
            models.CheckConstraint(
                condition=Q(partner_a__isnull=False) | Q(partner_b__isnull=False),
                name="union_has_a_partner",
            ),
        ]

    def partner_of(self, person_id):
        if self.partner_a_id == person_id:
            return self.partner_b
        return self.partner_a

    def __str__(self) -> str:
        return f"{self.partner_a or 'Unknown'} & {self.partner_b or 'Unknown'}"


class ParentKind(models.TextChoices):
    BIOLOGICAL = "biological", "Biological"
    ADOPTIVE = "adoptive", "Adoptive"
    STEP = "step", "Step"
    FOSTER = "foster", "Foster"
    GUARDIAN = "guardian", "Guardian"
    UNKNOWN = "unknown", "Unspecified"


class ParentChild(Tracked):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    parent = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="child_links")
    child = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="parent_links")
    kind = models.CharField(
        max_length=12, choices=ParentKind.choices, default=ParentKind.BIOLOGICAL
    )
    confidence = models.CharField(
        max_length=12, choices=Confidence.choices, default=Confidence.PROBABLE
    )
    review_status = models.CharField(
        max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.ACCEPTED
    )
    visibility = models.CharField(
        max_length=12, choices=Visibility.choices, default=Visibility.MEMBERS
    )
    notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(parent=F("child")), name="parentchild_not_self"),
            models.UniqueConstraint(
                fields=["parent", "child"],
                condition=Q(review_status="accepted"),
                name="parentchild_unique_pair",
            ),
        ]

    @property
    def is_uncertain(self) -> bool:
        return self.confidence in UNCERTAIN

    def __str__(self) -> str:
        return f"{self.parent} → {self.child} ({self.kind})"


class FactType(models.TextChoices):
    BIRTH = "birth", "Birth"
    BAPTISM = "baptism", "Baptism or christening"
    DEATH = "death", "Death"
    BURIAL = "burial", "Burial"
    MARRIAGE = "marriage", "Marriage"
    DIVORCE = "divorce", "Divorce"
    ADOPTION = "adoption", "Adoption"
    RESIDENCE = "residence", "Residence"
    OCCUPATION = "occupation", "Occupation"
    EDUCATION = "education", "Education"
    GRADUATION = "graduation", "Graduation"
    MILITARY = "military", "Military service"
    IMMIGRATION = "immigration", "Immigration"
    EMIGRATION = "emigration", "Emigration"
    MIGRATION = "migration", "Move"
    RELIGIOUS = "religious", "Religious milestone"
    BUSINESS = "business", "Business"
    RETIREMENT = "retirement", "Retirement"
    ACHIEVEMENT = "achievement", "Achievement"
    CONTACT = "contact", "Contact information"
    OTHER = "other", "Other event"


SINGULAR_FACT_TYPES = frozenset(
    {FactType.BIRTH, FactType.BAPTISM, FactType.DEATH, FactType.BURIAL, FactType.ADOPTION}
)
# Never shown beyond FULL disclosure, even for historical people (SPEC §30).
SENSITIVE_FACT_TYPES = frozenset({FactType.CONTACT})


class Fact(Tracked, fuzzy_date_fields("date")):
    """A historical claim about a person or a union (SPEC §13, §15)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    person = models.ForeignKey(
        Person, null=True, blank=True, on_delete=models.CASCADE, related_name="facts"
    )
    union = models.ForeignKey(
        Union, null=True, blank=True, on_delete=models.CASCADE, related_name="facts"
    )
    fact_type = models.CharField(max_length=14, choices=FactType.choices)
    place = models.ForeignKey(Place, null=True, blank=True, on_delete=models.PROTECT)
    value = models.CharField(
        max_length=300, blank=True, help_text="e.g. occupation title, school, regiment"
    )
    description = models.TextField(blank=True)
    details = models.JSONField(
        default=dict, blank=True, help_text="Burial: cemetery, section, plot, latitude, longitude"
    )
    confidence = models.CharField(
        max_length=12, choices=Confidence.choices, default=Confidence.PROBABLE
    )
    review_status = models.CharField(
        max_length=12, choices=ReviewStatus.choices, default=ReviewStatus.ACCEPTED
    )
    is_preferred = models.BooleanField(default=False)
    visibility = models.CharField(
        max_length=12, choices=Visibility.choices, default=Visibility.MEMBERS
    )
    research_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["date_sort_lo", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(Q(person__isnull=False) & Q(union__isnull=True))
                | (Q(person__isnull=True) & Q(union__isnull=False)),
                name="fact_has_one_subject",
            ),
            models.UniqueConstraint(
                fields=["person", "fact_type"],
                condition=Q(is_preferred=True, person__isnull=False),
                name="one_preferred_fact_per_person_type",
            ),
            models.UniqueConstraint(
                fields=["union", "fact_type"],
                condition=Q(is_preferred=True, union__isnull=False),
                name="one_preferred_fact_per_union_type",
            ),
        ]

    @property
    def date(self):
        return get_fuzzy(self, "date")

    @property
    def is_uncertain(self) -> bool:
        return self.confidence in UNCERTAIN

    def __str__(self) -> str:
        return f"{self.get_fact_type_display()} — {self.date}"


class AccountLink(models.Model):
    """Approved association between a user account and their own Person (SPEC §10)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="person_link"
    )
    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="account_link")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    approved_at = models.DateTimeField(default=timezone.now)

    def __str__(self) -> str:
        return f"{self.user} is {self.person}"


# --- Family circles (ADR-0002) ----------------------------------------------------------
class Circle(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    anchors = models.ManyToManyField(Person, related_name="anchored_circles", blank=True)
    include_partners = models.BooleanField(
        default=True, help_text="Also cover the partners of everyone in this part of the tree."
    )
    covers_everyone = models.BooleanField(
        default=False, help_text="Small single-family archives: cover every person."
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class CircleMembership(models.Model):
    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="circle_memberships"
    )
    is_steward = models.BooleanField(default=False)
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["circle", "user"], name="circle_membership_unique")
        ]

    def __str__(self) -> str:
        return f"{self.user} in {self.circle}{' (steward)' if self.is_steward else ''}"


class CircleManualEntry(models.Model):
    class Mode(models.TextChoices):
        INCLUDE = "include", "Include"
        EXCLUDE = "exclude", "Exclude"

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="manual_entries")
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="+")
    mode = models.CharField(max_length=8, choices=Mode.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["circle", "person"], name="circle_manual_unique")
        ]

    def __str__(self) -> str:
        return f"{self.get_mode_display()} {self.person} in {self.circle}"


class PersonCircle(models.Model):
    """Materialized coverage: which circles look after which people. Rebuilt by services."""

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="circle_coverage")
    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="coverage")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["person", "circle"], name="person_circle_unique")
        ]

    def __str__(self) -> str:
        return f"{self.person} covered by {self.circle}"


# --- Branches (organizational, never a security boundary — SPEC §20) --------------------
class Branch(models.Model):
    class Definition(models.TextChoices):
        DESCENDANTS = "descendants", "An ancestor and their descendants"
        ANCESTORS = "ancestors", "A person and their ancestors"
        CURATED = "curated", "A hand-picked group of people"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    history = models.TextField(blank=True)
    definition = models.CharField(max_length=12, choices=Definition.choices)
    anchor = models.ForeignKey(
        Person, null=True, blank=True, on_delete=models.PROTECT, related_name="anchored_branches"
    )
    generations = models.PositiveSmallIntegerField(null=True, blank=True)
    include_partners = models.BooleanField(default=True)
    curated_people = models.ManyToManyField(Person, blank=True, related_name="curated_branches")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class GedcomImport(models.Model):
    """An uploaded GEDCOM file: previewed, imported, or undone (see gedcom_import.py)."""

    class Status(models.TextChoices):
        PREVIEW = "preview", "Waiting for decisions"
        IMPORTED = "imported", "Imported"
        UNDONE = "undone", "Undone"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    filename = models.CharField(max_length=255)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PREVIEW)
    data = models.JSONField(default=dict)  # parsed people and families
    decisions = models.JSONField(default=dict)  # xref -> new | skip | existing person id
    created = models.JSONField(default=dict)  # ids of everything the import created
    people_count = models.PositiveIntegerField(default=0)
    family_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.filename


class PersonMerge(models.Model):
    """Two records found to be the same person, merged by a family historian. moves lists
    everything that was moved or changed, so the merge can be undone exactly."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    survivor = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="merges_kept")
    merged = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="merges_absorbed")
    merged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    reason = models.TextField(blank=True)
    moves = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)
    undone_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.merged} → {self.survivor}"


class DuplicateDismissal(models.Model):
    """A historian checked a suggested pair and they are different people."""

    person_a = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="+")
    person_b = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="+")
    dismissed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["person_a", "person_b"], name="dismissal_unique_pair")
        ]

    def __str__(self) -> str:
        return f"{self.person_a} ≠ {self.person_b}"
