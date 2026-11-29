"""Entry pages for the public site, member area and editorial area."""

from django.shortcuts import render

from everybranch.core.navigation import build_navigation
from everybranch.policy import ROLE_DESCRIPTIONS, Cap, require_cap
from everybranch.policy.capabilities import EDITORIAL_CAPS


def index(request):
    return render(request, "home/index.html")


def about(request):
    return render(request, "home/about.html")


@require_cap(Cap.VIEW_ARCHIVE)
def dashboard(request):
    roles = [
        {"name": role.get_role_display(), "description": ROLE_DESCRIPTIONS.get(role.role, "")}
        for role in request.user.roles.order_by("role")
    ]
    return render(request, "home/dashboard.html", {"roles": roles})


@require_cap(*EDITORIAL_CAPS)
def editors_desk(request):
    tools = [
        item for item in build_navigation(request)["editorial"] if item["label"] != "Editor's Desk"
    ]
    return render(request, "home/editors_desk.html", {"tools": tools})
