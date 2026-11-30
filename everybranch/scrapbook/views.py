"""Scrapbook pages. Every query goes through ``policy.items.visible_items``."""

from dataclasses import dataclass

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from everybranch.core.ids import uuid_or_404
from everybranch.genealogy.models import Person
from everybranch.genealogy.presenters import person_ref
from everybranch.genealogy.views import filtered_people
from everybranch.policy import Cap, has_cap, require_cap
from everybranch.policy.items import can_edit, can_moderate, can_see_original, visible_items
from everybranch.policy.people import Level, access_levels, viewer_for

from . import services
from .files import UploadError
from .forms import (
    CommentForm,
    MediaForm,
    MemoryForm,
    QuestionForm,
    QuestionStatusForm,
    RecipeForm,
    ReportForm,
    TagForm,
)
from .models import (
    Comment,
    MediaItem,
    MediaKind,
    Memory,
    MemoryKind,
    PersonTag,
    QuestionStatus,
    Recipe,
    Report,
    ResearchQuestion,
)


@dataclass(frozen=True)
class Section:
    key: str  # URL segment
    field: str  # name used on Comment/Report
    model: type
    form: type
    noun: str
    title: str


SECTIONS = {
    "album": Section("album", "media", MediaItem, MediaForm, "photo or document", "Family Album"),
    "stories": Section("stories", "memory", Memory, MemoryForm, "memory or story", "Life Stories"),
    "kitchen": Section("kitchen", "recipe", Recipe, RecipeForm, "recipe", "Family Kitchen"),
    "mysteries": Section(
        "mysteries",
        "question",
        ResearchQuestion,
        QuestionForm,
        "family mystery",
        "Family Mysteries",
    ),
}


def _section(key) -> Section:
    try:
        return SECTIONS[key]
    except KeyError as exc:
        raise Http404 from exc


def _item(request, section: Section, pk):
    return get_object_or_404(visible_items(viewer_for(request), section.model), pk=pk)


def _people_refs(request, people):
    people = [p for p in people if p is not None]
    levels = access_levels(viewer_for(request), people)
    return [person_ref(p, levels[p.pk]) for p in people]


# --- lists -------------------------------------------------------------------------------
@require_cap(Cap.VIEW_ARCHIVE)
def item_list(request, section):
    s = _section(section)
    viewer = viewer_for(request)
    qs = visible_items(viewer, s.model)
    q = (request.GET.get("q") or "").strip()
    if q:
        cond = Q(title__icontains=q)
        for name in ("description", "body", "story", "tags", "ingredients"):
            if any(f.name == name for f in s.model._meta.get_fields()):
                cond |= Q(**{f"{name}__icontains": q})
        qs = qs.filter(cond)
    person = None
    if pid := request.GET.get("person"):
        candidate = Person.objects.filter(pk=pid).first() if _is_uuid(pid) else None
        if candidate and access_levels(viewer, [candidate])[candidate.pk] >= Level.MINIMAL:
            person = person_ref(candidate, access_levels(viewer, [candidate])[candidate.pk])
            path = "person_tags__person" if s.model is MediaItem else "people"
            qs = qs.filter(**{path: candidate}).distinct()
    kind = request.GET.get("kind", "")
    if s.model is MediaItem:
        if kind in MediaKind.values:
            qs = qs.filter(kind=kind)
        if request.GET.get("unidentified"):
            qs = qs.filter(
                Q(person_tags__isnull=True) | Q(person_tags__person__isnull=True)
            ).distinct()
    elif s.model is Memory and kind in MemoryKind.values:
        qs = qs.filter(kind=kind)
    elif s.model is ResearchQuestion:
        status = request.GET.get("status", "")
        if status in QuestionStatus.values:
            qs = qs.filter(status=status)
    elif s.model is Recipe and (category := request.GET.get("category")):
        qs = qs.filter(category__iexact=category)
    page = Paginator(qs, 24).get_page(request.GET.get("page"))
    extra = {}
    if s.model is Recipe:
        extra["categories"] = sorted(
            {c for c in visible_items(viewer, Recipe).values_list("category", flat=True) if c}
        )
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        f"scrapbook/{section}_list.html",
        {
            "section": s,
            "page": page,
            "q": q,
            "person": person,
            "kind": kind,
            "params": request.GET,
            "querystring": params.urlencode(),
            "statuses": QuestionStatus.choices,
            **extra,
        },
    )


def _is_uuid(value) -> bool:
    import uuid

    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


# --- detail --------------------------------------------------------------------------------
@require_cap(Cap.VIEW_ARCHIVE)
def item_detail(request, section, pk):
    s = _section(section)
    item = _item(request, s, pk)
    moderator = can_moderate(request.user)
    comments = item.comments.select_related("author")
    if not moderator:
        comments = comments.filter(Q(hidden=False) | Q(author=request.user))
    context = {
        "section": s,
        "item": item,
        "comments": comments,
        "comment_form": CommentForm(),
        "can_edit": can_edit(request.user, item),
        "can_moderate": moderator,
    }
    if s.model is MediaItem:
        tags = list(item.person_tags.select_related("person", "suggested_by"))
        refs = dict(
            zip(
                [t.pk for t in tags if t.person],
                _people_refs(request, [t.person for t in tags if t.person]),
                strict=True,
            )
        )
        context["tags"] = [{"tag": t, "ref": refs.get(t.pk)} for t in tags]
        context["tag_form"] = TagForm()
        context["can_download_original"] = can_see_original(viewer_for(request), item)
    else:
        context["people"] = _people_refs(request, item.people.all())
    if s.model is Recipe and item.credited_person:
        context["credited"] = _people_refs(request, [item.credited_person])[0]
    if s.model is ResearchQuestion:
        context["status_form"] = QuestionStatusForm(instance=item)
    context["picker_results"] = _picker_results(request, item)
    return render(request, f"scrapbook/{section}_detail.html", context)


def _picker_results(request, item):
    q = (request.GET.get("find") or "").strip()
    if not q:
        return None
    viewer = viewer_for(request)
    rows = filtered_people(viewer, {"q": q})[:12]
    return [person_ref(p, Level(p.disclosure)) for p in rows if p.disclosure >= Level.MINIMAL]


@require_cap(Cap.VIEW_ARCHIVE)
def recipe_print(request, pk):
    item = _item(request, SECTIONS["kitchen"], pk)
    credited = _people_refs(request, [item.credited_person])[0] if item.credited_person else None
    return render(request, "scrapbook/recipe_print.html", {"item": item, "credited": credited})


# --- create & edit --------------------------------------------------------------------------
@require_cap(Cap.CONTRIBUTE)
def item_create(request, section):
    s = _section(section)
    viewer = viewer_for(request)
    about = None
    if pid := request.GET.get("person") or request.POST.get("about"):
        candidate = Person.objects.filter(pk=pid).first() if _is_uuid(pid) else None
        if candidate and access_levels(viewer, [candidate])[candidate.pk] >= Level.MINIMAL:
            about = candidate
    form = s.form(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            if s.model is MediaItem:
                item = services.create_media(
                    user=request.user, upload=form.cleaned_data["upload"], form=form
                )
            else:
                item = form.save(commit=False)
                item.added_by = request.user
                form.apply_extras(item)
                item.save()
                form.save_m2m()
        except UploadError as exc:
            form.add_error("upload", str(exc))
        else:
            if about:
                if s.model is MediaItem:
                    services.add_tag(item, request.user, person=about)
                else:
                    item.people.add(about)
            messages.success(request, f"Thank you! Your {s.noun} has been added to our book.")
            return redirect(f"scrapbook:{section}_detail", item.pk)
    return render(
        request,
        "scrapbook/item_form.html",
        {
            "section": s,
            "form": form,
            "about": person_ref(about, Level.MINIMAL) if about else None,
            "editing": False,
        },
    )


@require_cap(Cap.CONTRIBUTE)
def item_edit(request, section, pk):
    s = _section(section)
    item = _item(request, s, pk)
    if not can_edit(request.user, item):
        raise PermissionDenied
    kwargs = {"editing": True} if s.model is MediaItem else {}
    form = s.form(request.POST or None, instance=item, user=request.user, **kwargs)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        form.apply_extras(obj)
        obj.save()
        form.save_m2m()
        messages.success(request, "Saved.")
        return redirect(f"scrapbook:{section}_detail", item.pk)
    return render(
        request,
        "scrapbook/item_form.html",
        {"section": s, "form": form, "editing": True, "item": item},
    )


# --- people links & photo tags -------------------------------------------------------------
@require_POST
@require_cap(Cap.CONTRIBUTE)
def link_person(request, section, pk):
    s = _section(section)
    item = _item(request, s, pk)
    viewer = viewer_for(request)
    from everybranch.genealogy.merge import resolve

    person = resolve(get_object_or_404(Person, pk=uuid_or_404(request.POST.get("person"))))
    if access_levels(viewer, [person])[person.pk] < Level.MINIMAL:
        raise Http404
    action = request.POST.get("action", "add")
    if s.model is MediaItem:
        form = TagForm(request.POST)
        services.add_tag(item, request.user, person=person, position=form.data.get("position", ""))
    elif action == "credit" and s.model is Recipe:
        if not can_edit(request.user, item):
            raise PermissionDenied
        item.credited_person = person
        item.save(update_fields=["credited_person"])
    elif action == "remove":
        if not can_edit(request.user, item):
            raise PermissionDenied
        item.people.remove(person)
    else:
        # Linking people changes who can see an item (children outside their circle hide it),
        # so only the person who added it, or a moderator, may do it. Others can comment.
        if not can_edit(request.user, item):
            raise PermissionDenied
        item.people.add(person)
    return redirect(f"scrapbook:{section}_detail", item.pk)


@require_POST
@require_cap(Cap.CONTRIBUTE)
def describe_unknown(request, pk):
    item = _item(request, SECTIONS["album"], pk)
    form = TagForm(request.POST)
    if form.is_valid() and form.cleaned_data.get("label"):
        services.add_tag(
            item,
            request.user,
            label=form.cleaned_data["label"],
            position=form.cleaned_data.get("position", ""),
        )
    else:
        messages.error(request, "Describe the person first.")
    return redirect("scrapbook:album_detail", item.pk)


@require_POST
@require_cap(Cap.CONTRIBUTE)
def tag_action(request, tag_id, action):
    tag = get_object_or_404(PersonTag, pk=tag_id)
    _item(request, SECTIONS["album"], tag.media_id)  # must be able to see the photo
    if action == "confirm":
        services.confirm_tag(tag, request.user)
    elif action == "remove":
        services.remove_tag(tag, request.user)
    else:
        raise Http404
    return redirect("scrapbook:album_detail", tag.media_id)


# --- files -----------------------------------------------------------------------------------
VARIANTS = ("thumbnail", "display", "original")


@require_cap(Cap.VIEW_ARCHIVE)
def file(request, pk, variant):
    if variant not in VARIANTS:
        raise Http404
    viewer = viewer_for(request)
    item = get_object_or_404(visible_items(viewer, MediaItem), pk=pk)
    if variant == "original" and not can_see_original(viewer, item):
        raise Http404
    field = getattr(item, variant)
    if not field and variant != "original":
        field = (
            item.original
            if can_see_original(viewer, item) or item.content_type == "application/pdf"
            else None
        )
    if not field:
        raise Http404
    try:
        handle = field.open("rb")
    except FileNotFoundError as exc:
        raise Http404 from exc
    is_original = field.name == item.original.name
    content_type = item.content_type if is_original else "image/jpeg"
    response = FileResponse(
        handle,
        content_type=content_type,
        as_attachment=variant == "original",
        filename=item.original_name if variant == "original" else None,
    )
    if content_type == "application/pdf":
        response.headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response


# --- comments, reports, research status ----------------------------------------------------
@require_POST
@require_cap(Cap.CONTRIBUTE)
def comment_add(request, section, pk):
    s = _section(section)
    item = _item(request, s, pk)
    form = CommentForm(request.POST)
    if form.is_valid():
        Comment.objects.create(
            author=request.user, body=form.cleaned_data["body"], **{s.field: item}
        )
        messages.success(request, "Your comment was added.")
    return redirect(f"scrapbook:{section}_detail", item.pk)


@require_cap(Cap.CONTRIBUTE)
def comment_edit(request, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, author=request.user)
    target = comment.target
    section = next(k for k, s in SECTIONS.items() if isinstance(target, s.model))
    _item(request, SECTIONS[section], target.pk)
    form = CommentForm(request.POST or None, initial={"body": comment.body})
    if request.method == "POST" and form.is_valid():
        from django.utils import timezone

        comment.body = form.cleaned_data["body"]
        comment.edited_at = timezone.now()
        comment.save(update_fields=["body", "edited_at"])
        return redirect(f"scrapbook:{section}_detail", target.pk)
    return render(
        request,
        "scrapbook/simple_form.html",
        {"form": form, "heading": "Edit your comment", "button": "Save"},
    )


@require_cap(Cap.VIEW_ARCHIVE)
def report(request, section, pk, comment_id=None):
    s = _section(section)
    item = _item(request, s, pk)
    target_field, target = s.field, item
    if comment_id:
        target_field, target = (
            "comment",
            get_object_or_404(Comment, pk=comment_id, **{s.field: item}),
        )
    form = ReportForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        services.report(
            reporter=request.user,
            target_field=target_field,
            target=target,
            reason=form.cleaned_data["reason"],
        )
        messages.success(request, "Thank you. A moderator will look at this.")
        return redirect(f"scrapbook:{section}_detail", item.pk)
    return render(
        request,
        "scrapbook/simple_form.html",
        {
            "form": form,
            "heading": "Report a problem",
            "intro": f"About: {target}",
            "button": "Send report",
        },
    )


@require_POST
@require_cap(Cap.CONTRIBUTE)
def question_status(request, pk):
    item = _item(request, SECTIONS["mysteries"], pk)
    # The person who asked, moderators, and family historians can update a mystery's status.
    if not (can_edit(request.user, item) or has_cap(request.user, Cap.REVIEW_GENEALOGY)):
        raise PermissionDenied
    form = QuestionStatusForm(request.POST, instance=item)
    if form.is_valid():
        form.save()
        messages.success(request, "Updated.")
    return redirect("scrapbook:mysteries_detail", item.pk)


# --- moderation ------------------------------------------------------------------------------
@require_cap(Cap.MODERATE)
def moderation(request):
    reports = Report.objects.select_related(
        "reporter", "resolved_by", "comment", "media", "memory", "recipe", "question"
    )
    status = request.GET.get("status", "open")
    if status in Report.Status.values:
        reports = reports.filter(status=status)
    hidden = {
        "photos": MediaItem.objects.filter(moderation="hidden"),
        "memories": Memory.objects.filter(moderation="hidden"),
        "recipes": Recipe.objects.filter(moderation="hidden"),
        "comments": Comment.objects.filter(hidden=True).select_related("author"),
    }
    return render(
        request,
        "scrapbook/moderation.html",
        {
            "reports": [{"report": r, "url": _target_url(r.target)} for r in reports[:100]],
            "status": status,
            "statuses": Report.Status.choices,
            "hidden": hidden,
        },
    )


def _target_url(target) -> str:
    if isinstance(target, Comment):
        target = target.target
    for key, s in SECTIONS.items():
        if isinstance(target, s.model):
            return reverse(f"scrapbook:{key}_detail", args=[target.pk])
    return ""


@require_POST
@require_cap(Cap.MODERATE)
def moderation_report(request, report_id):
    report_obj = get_object_or_404(Report, pk=report_id, status=Report.Status.OPEN)
    action = request.POST.get("action")
    services.resolve_report(
        report_obj,
        request.user,
        resolution=request.POST.get("resolution", ""),
        dismiss=action == "dismiss",
        hide_target=action == "hide",
    )
    messages.success(request, "Report closed.")
    return redirect("scrapbook:moderation")


@require_POST
@require_cap(Cap.MODERATE)
def moderation_toggle(request, section, pk):
    s = _section(section)
    item = get_object_or_404(s.model, pk=pk)
    hide = request.POST.get("hide") == "1"
    services.set_hidden(item, request.user, hidden=hide, reason=request.POST.get("reason", ""))
    return redirect(f"scrapbook:{section}_detail", item.pk)


@require_POST
@require_cap(Cap.MODERATE)
def moderation_comment(request, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id)
    services.set_hidden(
        comment,
        request.user,
        hidden=request.POST.get("hide") == "1",
        reason=request.POST.get("reason", ""),
    )
    return redirect(_target_url(comment) or "scrapbook:moderation")
