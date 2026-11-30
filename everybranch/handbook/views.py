"""Help: built-in guides, "who can do what" (generated from the permission map), and the
family wiki."""

from django import forms
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify

from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.core import richtext
from everybranch.core.navigation import EDITORIAL, MEMBER
from everybranch.policy import Cap, has_any_cap, require_cap
from everybranch.policy.capabilities import (
    CAP_DESCRIPTIONS,
    EDITORIAL_CAPS,
    ROLE_CAPABILITIES,
    ROLE_DESCRIPTIONS,
    Role,
    capabilities_for,
)

from . import guides as guide_files
from .models import WikiPage, WikiRevision

# Who may edit the family wiki: anyone with an Editor's Desk role.
WIKI_EDITORS = EDITORIAL_CAPS


def _can_edit_wiki(user) -> bool:
    return has_any_cap(user, WIKI_EDITORS)


def _visible_guides(user):
    editor = has_any_cap(user, EDITORIAL_CAPS)
    return [g for g in guide_files.all_guides() if g.audience == "members" or editor]


@require_cap(Cap.VIEW_ARCHIVE)
def index(request):
    guides = _visible_guides(request.user)
    return render(
        request,
        "handbook/index.html",
        {
            "member_guides": [g for g in guides if g.audience == "members"],
            "editor_guides": [g for g in guides if g.audience == "editors"],
            "wiki_pages": WikiPage.objects.all(),
            "can_edit_wiki": _can_edit_wiki(request.user),
        },
    )


@require_cap(Cap.VIEW_ARCHIVE)
def guide(request, slug):
    found = guide_files.get(slug)
    if found is None or found not in _visible_guides(request.user):
        raise Http404
    return render(request, "handbook/guide.html", {"guide": found})


def _where(cap: Cap) -> list[str]:
    """The menu items a capability opens, so the table says where to find each thing. (Basic
    viewing opens nearly everything, so it isn't listed item by item.)"""
    where = [e.label for e in (*MEMBER, *EDITORIAL) if e.any_of and cap in e.any_of]
    return where if len(where) <= 4 else []


@require_cap(Cap.VIEW_ARCHIVE)
def roles(request):
    """Who can do what — generated from the same permission map the code enforces."""
    order = [Role.MEMBER, Role.REVIEWER, Role.PUBLISHER, Role.ADMIN]
    mine = capabilities_for(request.user)
    rows = [
        {
            "description": CAP_DESCRIPTIONS[cap],
            "where": _where(cap),
            "roles": [cap in ROLE_CAPABILITIES[r] for r in order],
            "yours": cap in mine,
        }
        for cap in Cap
    ]
    return render(
        request,
        "handbook/roles.html",
        {
            "roles": [(r.label, ROLE_DESCRIPTIONS[r]) for r in order],
            "role_labels": [r.label for r in order],
            "rows": rows,
            "my_roles": sorted(Role(r).label for r in request.user.role_names if r in Role.values),
        },
    )


# --- the family wiki -----------------------------------------------------------------------
class WikiForm(forms.Form):
    title = forms.CharField(max_length=200)
    body = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 16}),
        label="Page",
        help_text="Markdown: **bold**, *italic*, “- ” for lists, [link text](/family/tree/).",
    )
    note = forms.CharField(
        required=False, max_length=200, label="What did you change?", help_text="Optional"
    )


@require_cap(Cap.VIEW_ARCHIVE)
def wiki_page(request, slug):
    page = get_object_or_404(WikiPage, slug=slug)
    return render(
        request,
        "handbook/wiki_page.html",
        {
            "page": page,
            "html": richtext.render(page.body),
            "can_edit": _can_edit_wiki(request.user),
        },
    )


RESERVED_SLUGS = {"new"}  # /family/help/wiki/new/ is the "new page" form


def _unique_slug(title: str) -> str:
    base = slugify(title)[:70] or "page"
    if base in RESERVED_SLUGS:
        base = f"{base}-page"
    slug, n = base, 2
    while WikiPage.objects.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


@require_cap(Cap.VIEW_ARCHIVE)
def wiki_edit(request, slug=None):
    if not _can_edit_wiki(request.user):
        raise Http404
    page = get_object_or_404(WikiPage, slug=slug) if slug else None
    initial = {"title": page.title, "body": page.body} if page else {}
    form = WikiForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        created = page is None
        if created:
            page = WikiPage(slug=_unique_slug(d["title"]), created_by=request.user)
        page.title, page.body = d["title"], d["body"]
        page.updated_by, page.updated_at = request.user, timezone.now()
        page.save()
        WikiRevision.objects.create(
            page=page, title=page.title, body=page.body, note=d["note"], edited_by=request.user
        )
        record(
            actor=request.user,
            category=Category.SYSTEM,
            action="wiki.page_created" if created else "wiki.page_edited",
            entity=page,
            summary=f"{request.user.display_name} {'created' if created else 'edited'} the "
            f"wiki page “{page.title}”",
            reason=d["note"],
        )
        messages.success(request, "Saved.")
        return redirect(page)
    return render(request, "handbook/wiki_edit.html", {"form": form, "page": page})


@require_cap(Cap.VIEW_ARCHIVE)
def wiki_history(request, slug):
    page = get_object_or_404(WikiPage, slug=slug)
    revisions = page.revisions.select_related("edited_by")
    chosen = None
    if rid := request.GET.get("version"):
        chosen = revisions.filter(pk=rid).first() if rid.isdigit() else None
    return render(
        request,
        "handbook/wiki_history.html",
        {
            "page": page,
            "revisions": revisions,
            "chosen": chosen,
            "chosen_html": richtext.render(chosen.body) if chosen else "",
            "can_edit": _can_edit_wiki(request.user),
        },
    )
