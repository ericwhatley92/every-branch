"""Entry pages for the public site, member area and editorial area."""

from django.shortcuts import render

from everybranch.core.navigation import build_navigation
from everybranch.policy import ROLE_DESCRIPTIONS, Cap, require_cap
from everybranch.policy.capabilities import EDITORIAL_CAPS


def index(request):
    """Public home: only published snapshots, never live private records (SPEC §7)."""
    from everybranch.publishing.models import Kind
    from everybranch.publishing.views import live

    return render(
        request,
        "home/index.html",
        {
            "articles": live(Kind.ARTICLE)[:3],
            "recipes": live(Kind.RECIPE)[:3],
            "photos": live(Kind.PHOTO)[:6],
            "people": live(Kind.PERSON)[:6],
        },
    )


def about(request):
    return render(request, "home/about.html")


# Shown on both policy pages; change it whenever either page's wording changes.
POLICIES_UPDATED = "2 December 2026"


def privacy(request):
    return render(request, "home/privacy.html", {"updated": POLICIES_UPDATED})


def accessibility(request):
    return render(request, "home/accessibility.html", {"updated": POLICIES_UPDATED})


@require_cap(Cap.VIEW_ARCHIVE)
def dashboard(request):
    """ "Recently Added to Our Book" — only what this member may see (SPEC §28)."""
    from everybranch.contributions.models import ChangeSet, ChangeSetStatus, ChangeStatus
    from everybranch.genealogy.presenters import person_ref
    from everybranch.policy.items import visible_items
    from everybranch.policy.people import Level, access_levels, viewer_for
    from everybranch.scrapbook.models import (
        MediaItem,
        MediaKind,
        Memory,
        Moderation,
        QuestionStatus,
        Recipe,
        ResearchQuestion,
    )

    viewer = viewer_for(request)

    def recent(model, n, **filters):
        return list(
            visible_items(viewer, model)
            .filter(moderation=Moderation.VISIBLE, **filters)
            .select_related("added_by")
            .order_by("-created_at")[:n]
        )

    approved = (
        ChangeSet.objects.filter(changes__status=ChangeStatus.APPROVED, subject__isnull=False)
        .select_related("subject")
        .order_by("-decided_at", "-submitted_at")
        .distinct()[:20]
    )
    subjects = [cs.subject for cs in approved]
    levels = access_levels(viewer, subjects)
    discoveries, seen = [], set()
    for cs in approved:
        if levels.get(cs.subject_id) == Level.FULL and cs.subject_id not in seen:
            seen.add(cs.subject_id)
            discoveries.append(person_ref(cs.subject, Level.FULL))
        if len(discoveries) == 5:
            break

    mine = ChangeSet.objects.filter(submitter=request.user)
    roles = [
        {"name": role.get_role_display(), "description": ROLE_DESCRIPTIONS.get(role.role, "")}
        for role in request.user.roles.order_by("role")
    ]
    me = None
    if viewer.person_id:
        from everybranch.genealogy.models import Person

        me = person_ref(Person.objects.get(pk=viewer.person_id), Level.FULL)
    return render(
        request,
        "home/dashboard.html",
        {
            "roles": roles,
            "me": me,
            "photos": recent(MediaItem, 8, kind=MediaKind.PHOTO),
            "memories": recent(Memory, 5),
            "recipes": recent(Recipe, 4),
            "questions": recent(
                ResearchQuestion,
                5,
                status__in=[
                    QuestionStatus.OPEN,
                    QuestionStatus.IN_PROGRESS,
                    QuestionStatus.AWAITING,
                ],
            ),
            "discoveries": discoveries,
            "needs_info": mine.filter(status=ChangeSetStatus.NEEDS_INFO),
            "recently_decided": mine.filter(
                status__in=[
                    ChangeSetStatus.APPROVED,
                    ChangeSetStatus.PARTIALLY_APPROVED,
                    ChangeSetStatus.REJECTED,
                ]
            ).order_by("-decided_at")[:3],
        },
    )


@require_cap(*EDITORIAL_CAPS)
def editors_desk(request):
    tools = [
        item for item in build_navigation(request)["editorial"] if item["label"] != "Editor's Desk"
    ]
    return render(request, "home/editors_desk.html", {"tools": tools})


def security_txt(request):
    """RFC 9116: how to report a security problem. Expires a year ahead, as the RFC requires."""
    from datetime import timedelta

    from django.conf import settings
    from django.http import HttpResponse
    from django.utils import timezone

    contact = getattr(settings, "SECURITY_CONTACT", "hello@everybranch.com")
    expires = (timezone.now() + timedelta(days=365)).replace(microsecond=0)
    lines = [
        f"Contact: mailto:{contact}",
        f"Expires: {expires.isoformat().replace('+00:00', 'Z')}",
        "Preferred-Languages: en",
        f"Canonical: {request.build_absolute_uri('/.well-known/security.txt')}",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")
