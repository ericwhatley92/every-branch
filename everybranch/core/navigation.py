"""Navigation for the three application areas, filtered by the viewer's capabilities.

Only implemented sections are listed. Each slice adds its own entries here; nothing links to a
page that doesn't exist yet. Hiding a link is a convenience; every view still enforces
its own authorization.
"""

from dataclasses import dataclass

from django.urls import reverse

from everybranch.policy import Cap, capabilities_for


@dataclass(frozen=True)
class NavEntry:
    label: str
    url_name: str
    any_of: frozenset[Cap] | None = None  # None = no capability needed
    signed_in: bool = False
    anonymous_only: bool = False


PUBLIC = [
    NavEntry("Home", "home:index"),
    NavEntry("Our History", "public:history"),
    NavEntry("Stories", "public:articles"),
    NavEntry("Family Kitchen", "public:recipes"),
    NavEntry("About EveryBranch", "home:about"),
    NavEntry("Request Access", "membership:request_access", anonymous_only=True),
]

MEMBER = [
    NavEntry("Family Dashboard", "home:dashboard", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Family Tree", "genealogy:tree", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("People Directory", "genealogy:directory", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Our Branches", "genealogy:branches", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Family Album", "scrapbook:album_list", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Life Stories", "scrapbook:stories_list", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Family Kitchen", "scrapbook:kitchen_list", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Family Mysteries", "scrapbook:mysteries_list", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Articles", "publishing:articles", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Add to Our Book", "contributions:add_to_book", frozenset({Cap.CONTRIBUTE})),
    NavEntry("My Contributions", "contributions:mine", frozenset({Cap.CONTRIBUTE})),
    NavEntry("Invite a Relative", "membership:invite", frozenset({Cap.CONTRIBUTE})),
    NavEntry("Print and Export", "printing:center", frozenset({Cap.VIEW_ARCHIVE})),
    NavEntry("Account Settings", "accounts:settings", signed_in=True),
]

EDITORIAL = [
    NavEntry(
        "Editor's Desk",
        "home:editors_desk",
        frozenset(
            {
                Cap.REVIEW_GENEALOGY,
                Cap.PUBLISH,
                Cap.MANAGE_MEMBERS,
                Cap.MODERATE,
                Cap.VIEW_FULL_AUDIT,
                Cap.VIEW_GENEALOGY_AUDIT,
            }
        ),
    ),
    NavEntry(
        "Genealogy Review Queue",
        "contributions:queue",
        frozenset({Cap.REVIEW_GENEALOGY}),
    ),
    NavEntry("Publication Review Queue", "publishing:desk", frozenset({Cap.PUBLISH})),
    NavEntry("Content Moderation", "scrapbook:moderation", frozenset({Cap.MODERATE})),
    NavEntry("Access Requests", "membership:admin_requests", frozenset({Cap.MANAGE_MEMBERS})),
    NavEntry("Invitations", "membership:admin_invitations", frozenset({Cap.MANAGE_MEMBERS})),
    NavEntry("Member Management", "membership:admin_members", frozenset({Cap.MANAGE_MEMBERS})),
    NavEntry("Family Circles", "membership:circles", frozenset({Cap.MANAGE_MEMBERS})),
    NavEntry("Archive Management", "printing:archive", frozenset({Cap.EXPORT_ARCHIVE})),
    NavEntry("Application Settings", "membership:settings", frozenset({Cap.MANAGE_SETTINGS})),
    NavEntry(
        "Audit History",
        "audit:history",
        frozenset({Cap.VIEW_FULL_AUDIT, Cap.VIEW_GENEALOGY_AUDIT}),
    ),
]


def _visible(entries, user, caps, path):
    items = []
    for entry in entries:
        if entry.signed_in and not (user and user.is_authenticated):
            continue
        if entry.anonymous_only and user and user.is_authenticated:
            continue
        if entry.any_of is not None and caps.isdisjoint(entry.any_of):
            continue
        url = reverse(entry.url_name)
        current = path == url if url == "/" else path.startswith(url)
        items.append({"label": entry.label, "url": url, "current": current})
    return items


def build_navigation(request) -> dict[str, list[dict]]:
    user = getattr(request, "user", None)
    caps = capabilities_for(user)
    return {
        "public": _visible(PUBLIC, user, caps, request.path),
        "member": _visible(MEMBER, user, caps, request.path),
        "editorial": _visible(EDITORIAL, user, caps, request.path),
    }
