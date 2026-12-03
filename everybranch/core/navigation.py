"""Navigation for the three application areas, filtered by the viewer's capabilities.

Member and editorial links are grouped (Explore, Scrapbook, Contribute...) and shown as a
sidebar. Only implemented sections are listed. Hiding a link is a convenience; every view
still enforces its own authorization.
"""

from dataclasses import dataclass

from django.urls import reverse

from everybranch.policy import Cap, capabilities_for

ARCHIVE = frozenset({Cap.VIEW_ARCHIVE})
CONTRIBUTE = frozenset({Cap.CONTRIBUTE})


@dataclass(frozen=True)
class NavEntry:
    label: str
    url_name: str
    any_of: frozenset[Cap] | None = None  # None = no capability needed
    signed_in: bool = False
    anonymous_only: bool = False
    group: str = ""
    cta: bool = False  # shown as a button at the top of the menu, not in its group


PUBLIC = [
    NavEntry("Home", "home:index"),
    NavEntry("Our History", "public:history"),
    NavEntry("Stories", "public:articles"),
    NavEntry("Family Kitchen", "public:recipes"),
    NavEntry("About", "home:about"),
    NavEntry("Request Access", "membership:request_access", anonymous_only=True),
]

MEMBER = [
    NavEntry("Dashboard", "home:dashboard", ARCHIVE, group="Explore"),
    NavEntry("Family Tree", "genealogy:tree", ARCHIVE, group="Explore"),
    NavEntry("People", "genealogy:directory", ARCHIVE, group="Explore"),
    NavEntry("How Are We Related?", "genealogy:relationship", ARCHIVE, group="Explore"),
    NavEntry("Branches", "genealogy:branches", ARCHIVE, group="Explore"),
    NavEntry("Photos & Documents", "scrapbook:album_list", ARCHIVE, group="Scrapbook"),
    NavEntry("Memories & Stories", "scrapbook:stories_list", ARCHIVE, group="Scrapbook"),
    NavEntry("Recipes", "scrapbook:kitchen_list", ARCHIVE, group="Scrapbook"),
    NavEntry("Family Mysteries", "scrapbook:mysteries_list", ARCHIVE, group="Scrapbook"),
    NavEntry("Articles", "publishing:articles", ARCHIVE, group="Scrapbook"),
    NavEntry("Add to Our Book", "contributions:add_to_book", CONTRIBUTE, group="Contribute"),
    NavEntry("My Contributions", "contributions:mine", CONTRIBUTE, group="Contribute"),
    NavEntry("Invite a Relative", "membership:invite", ARCHIVE, group="Contribute", cta=True),
    NavEntry("Print & Export", "printing:center", ARCHIVE, group="You"),
    NavEntry("Account Settings", "accounts:settings", signed_in=True, group="You"),
    NavEntry("Help", "handbook:index", ARCHIVE, group="You"),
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
        group="Overview",
    ),
    NavEntry(
        "Genealogy Review", "contributions:queue", frozenset({Cap.REVIEW_GENEALOGY}), group="Review"
    ),
    NavEntry(
        "Possible Duplicates",
        "genealogy:duplicates",
        frozenset({Cap.REVIEW_GENEALOGY}),
        group="Review",
    ),
    NavEntry("Publication Review", "publishing:desk", frozenset({Cap.PUBLISH}), group="Review"),
    NavEntry(
        "Content Moderation", "scrapbook:moderation", frozenset({Cap.MODERATE}), group="Review"
    ),
    NavEntry(
        "Access Requests",
        "membership:admin_requests",
        frozenset({Cap.MANAGE_MEMBERS}),
        group="People",
    ),
    NavEntry(
        "Invitations",
        "membership:admin_invitations",
        frozenset({Cap.MANAGE_MEMBERS}),
        group="People",
    ),
    NavEntry(
        "Members", "membership:admin_members", frozenset({Cap.MANAGE_MEMBERS}), group="People"
    ),
    NavEntry(
        "Family Circles", "membership:circles", frozenset({Cap.MANAGE_MEMBERS}), group="People"
    ),
    NavEntry(
        "Branches",
        "genealogy:branch_manage",
        frozenset({Cap.REVIEW_GENEALOGY}),
        group="Records",
    ),
    NavEntry(
        "Import GEDCOM",
        "genealogy:imports",
        frozenset({Cap.REVIEW_GENEALOGY}),
        group="Records",
    ),
    NavEntry(
        "Audit History",
        "audit:history",
        frozenset({Cap.VIEW_FULL_AUDIT, Cap.VIEW_GENEALOGY_AUDIT}),
        group="Records",
    ),
    NavEntry("Error Log", "errors:log", frozenset({Cap.VIEW_FULL_AUDIT}), group="Records"),
    NavEntry(
        "Archive & Exports", "printing:archive", frozenset({Cap.EXPORT_ARCHIVE}), group="Records"
    ),
    NavEntry("Settings", "membership:settings", frozenset({Cap.MANAGE_SETTINGS}), group="Records"),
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
        items.append(
            {
                "label": entry.label,
                "url": reverse(entry.url_name),
                "group": entry.group,
                "cta": entry.cta,
                "current": False,
            }
        )
    # Only the most specific matching link is "current" (so /family/ doesn't light up
    # on every family page).
    matches = [
        i for i in items if (path == i["url"] if i["url"] == "/" else path.startswith(i["url"]))
    ]
    if matches:
        max(matches, key=lambda i: len(i["url"]))["current"] = True
    return items


def _grouped(items):
    groups: list[dict] = []
    for item in items:
        if not groups or groups[-1]["label"] != item["group"]:
            groups.append({"label": item["group"], "items": []})
        groups[-1]["items"].append(item)
    return groups


def build_navigation(request) -> dict:
    user = getattr(request, "user", None)
    caps = capabilities_for(user)
    member = _visible(MEMBER, user, caps, request.path)
    editorial = _visible(EDITORIAL, user, caps, request.path)
    return {
        "public": _visible(PUBLIC, user, caps, request.path),
        "member": member,
        "editorial": editorial,
        "member_groups": _grouped([i for i in member if not i["cta"]]),
        "member_cta": [i for i in member if i["cta"]],
        "editorial_groups": _grouped(editorial),
    }
