from django.db import models

from .fuzzydate import FuzzyDate, Precision, Qualifier

QUALIFIER_CHOICES = [(q.value, q.value.title()) for q in Qualifier]
PRECISION_CHOICES = [("", "—")] + [(p.value, p.value.title()) for p in Precision]


def fuzzy_date_fields(prefix: str) -> type[models.Model]:
    """Abstract model contributing the columns that store one FuzzyDate under ``prefix``."""

    attrs = {
        "__module__": __name__,
        "Meta": type("Meta", (), {"abstract": True}),
        f"{prefix}_qualifier": models.CharField(
            max_length=12, choices=QUALIFIER_CHOICES, default=Qualifier.UNKNOWN.value
        ),
        f"{prefix}_precision": models.CharField(
            max_length=8, choices=PRECISION_CHOICES, blank=True, default=""
        ),
        f"{prefix}_year": models.SmallIntegerField(null=True, blank=True),
        f"{prefix}_month": models.SmallIntegerField(null=True, blank=True),
        f"{prefix}_day": models.SmallIntegerField(null=True, blank=True),
        f"{prefix}_year2": models.SmallIntegerField(null=True, blank=True),
        f"{prefix}_month2": models.SmallIntegerField(null=True, blank=True),
        f"{prefix}_day2": models.SmallIntegerField(null=True, blank=True),
        f"{prefix}_text": models.CharField(max_length=100, blank=True, default=""),
        f"{prefix}_sort_lo": models.DateField(null=True, blank=True, db_index=True),
        f"{prefix}_sort_hi": models.DateField(null=True, blank=True),
    }
    return type(f"FuzzyDate_{prefix}", (models.Model,), attrs)


def get_fuzzy(obj, prefix: str = "date") -> FuzzyDate:
    return FuzzyDate.from_columns(obj, prefix)


def set_fuzzy(obj, value: FuzzyDate, prefix: str = "date") -> None:
    for name, column_value in value.to_columns(prefix).items():
        setattr(obj, name, column_value)
