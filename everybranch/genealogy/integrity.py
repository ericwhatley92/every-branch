"""Genealogy integrity rules (SPEC §14).

Errors make a change impossible: a person can't be their own parent or ancestor, and an
equivalent relationship can't be recorded twice. Warnings flag the historically unusual
(very young or old parents, a child born after a parent's death...) but never block: unusual
isn't the same as wrong. A database trigger independently rejects ancestry cycles.
"""

from dataclasses import dataclass
from datetime import timedelta

from .graph import accepted_links, is_ancestor
from .models import ParentKind, Person, Sex


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    is_error: bool

    def __str__(self) -> str:
        return self.message


def error(code: str, message: str) -> Issue:
    return Issue(code, message, True)


def warning(code: str, message: str) -> Issue:
    return Issue(code, message, False)


def _years(days: int) -> float:
    return days / 365.25


def check_parent_child(parent: Person, child: Person, kind: str = ParentKind.BIOLOGICAL):
    issues: list[Issue] = []
    if parent.pk == child.pk:
        return [error("self_parent", "A person can't be their own parent.")]
    if accepted_links().filter(parent=parent, child=child).exists():
        issues.append(error("duplicate", f"{parent} is already recorded as a parent of {child}."))
    if is_ancestor(child.pk, parent.pk):
        issues.append(
            error(
                "cycle",
                f"{child} is already an ancestor of {parent}, so {parent} can't also be "
                f"{child}'s parent.",
            )
        )
    if issues:
        return issues

    p_lo, c_lo = parent.birth_sort_lo, child.birth_sort_lo
    if kind == ParentKind.BIOLOGICAL:
        if p_lo and c_lo:
            age = _years((c_lo - p_lo).days)
            if age < 12:
                issues.append(
                    warning(
                        "young_parent",
                        f"{parent} would have been about {age:.0f} at {child}'s birth.",
                    )
                )
            elif age > 70:
                issues.append(
                    warning(
                        "old_parent",
                        f"{parent} would have been about {age:.0f} at {child}'s birth.",
                    )
                )
        bio_count = accepted_links().filter(child=child, kind=ParentKind.BIOLOGICAL).count()
        if bio_count >= 2:
            issues.append(
                warning(
                    "many_bio_parents",
                    f"{child} already has {bio_count} biological parents recorded.",
                )
            )
        death = parent.death_sort_hi
        if death and c_lo:
            grace = timedelta(days=0 if parent.sex == Sex.FEMALE else 300)
            if c_lo > death + grace:
                issues.append(
                    warning(
                        "born_after_death",
                        f"{child} appears to have been born after {parent}'s death.",
                    )
                )
    return issues


def errors(issues) -> list[Issue]:
    return [i for i in issues if i.is_error]
