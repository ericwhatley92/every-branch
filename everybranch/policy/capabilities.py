"""Roles and the capabilities they grant.

Roles are additive: a user's capabilities are the union of their roles' capabilities.
Administrator does not imply Reviewer or Publisher (SPEC §29); seeded admins hold those roles
explicitly. Inactive (suspended/deactivated) users have no capabilities at all.
"""

from collections.abc import Iterable
from enum import StrEnum

from django.db import models


class Role(models.TextChoices):
    MEMBER = "member", "Member"
    REVIEWER = "reviewer", "Genealogy Reviewer"
    PUBLISHER = "publisher", "Publisher"
    ADMIN = "admin", "Administrator"


class Cap(StrEnum):
    VIEW_ARCHIVE = "archive.view"
    CONTRIBUTE = "archive.contribute"
    REVIEW_GENEALOGY = "genealogy.review"
    VIEW_GENEALOGY_AUDIT = "audit.view_genealogy"
    PUBLISH = "publishing.publish"
    MANAGE_MEMBERS = "members.manage"
    MODERATE = "content.moderate"
    VIEW_FULL_AUDIT = "audit.view_all"
    EXPORT_ARCHIVE = "archive.export"
    MANAGE_SETTINGS = "settings.manage"


ROLE_CAPABILITIES: dict[str, frozenset[Cap]] = {
    Role.MEMBER: frozenset({Cap.VIEW_ARCHIVE, Cap.CONTRIBUTE}),
    Role.REVIEWER: frozenset({Cap.REVIEW_GENEALOGY, Cap.VIEW_GENEALOGY_AUDIT}),
    Role.PUBLISHER: frozenset({Cap.PUBLISH}),
    Role.ADMIN: frozenset(
        {
            Cap.MANAGE_MEMBERS,
            Cap.MODERATE,
            Cap.VIEW_FULL_AUDIT,
            Cap.EXPORT_ARCHIVE,
            Cap.MANAGE_SETTINGS,
        }
    ),
}

# Plain-language descriptions shown to members (SPEC §5: clear language over jargon).
ROLE_DESCRIPTIONS: dict[str, str] = {
    Role.MEMBER: "You can explore the family archive and add photographs, stories, "
    "recipes and corrections.",
    Role.REVIEWER: "You check suggested changes to the family tree and decide how well "
    "the evidence supports them.",
    Role.PUBLISHER: "You decide which stories, recipes and photographs are shared on the "
    "public website.",
    Role.ADMIN: "You welcome new relatives, manage accounts and keep the archive running smoothly.",
}

# Plain-language descriptions of each capability, for the "Who can do what" help page. A test
# fails if a capability is added without one, so the help can't drift from the code.
CAP_DESCRIPTIONS: dict[Cap, str] = {
    Cap.VIEW_ARCHIVE: "Explore the family tree, life pages, photos, stories and recipes "
    "(each person shown at the level their privacy allows), and invite relatives to join",
    Cap.CONTRIBUTE: "Suggest additions and corrections, add relatives, share photos, stories "
    "and recipes, and comment",
    Cap.REVIEW_GENEALOGY: "Review suggested changes to the family tree, approve or decline "
    "them, record how certain they are, and manage branches",
    Cap.VIEW_GENEALOGY_AUDIT: "See the history of changes to the family tree",
    Cap.PUBLISH: "Decide what appears on the public website, and take things down again",
    Cap.MANAGE_MEMBERS: "Approve access requests, send invitations, manage accounts and roles, "
    "and set up family circles and their stewards",
    Cap.MODERATE: "Hide or restore comments, photos and stories that were reported",
    Cap.VIEW_FULL_AUDIT: "See the complete audit history, including accounts and exports",
    Cap.EXPORT_ARCHIVE: "Export the whole archive (including living relatives) for safekeeping",
    Cap.MANAGE_SETTINGS: "Change the archive's settings, such as its name and invitation rules",
}

EDITORIAL_CAPS: frozenset[Cap] = frozenset(
    {
        Cap.REVIEW_GENEALOGY,
        Cap.PUBLISH,
        Cap.MANAGE_MEMBERS,
        Cap.MODERATE,
        Cap.VIEW_FULL_AUDIT,
        Cap.VIEW_GENEALOGY_AUDIT,
        Cap.EXPORT_ARCHIVE,
        Cap.MANAGE_SETTINGS,
    }
)


def capabilities_for(user) -> frozenset[Cap]:
    if user is None or not getattr(user, "is_authenticated", False):
        return frozenset()
    if not getattr(user, "is_active", False):
        return frozenset()
    caps: set[Cap] = set()
    for role in user.role_names:
        caps |= ROLE_CAPABILITIES.get(role, frozenset())
    return frozenset(caps)


def has_cap(user, cap: Cap) -> bool:
    return cap in capabilities_for(user)


def has_any_cap(user, caps: Iterable[Cap]) -> bool:
    return not capabilities_for(user).isdisjoint(caps)
