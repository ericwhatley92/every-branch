"""Editor's Desk → Possible Duplicates (family historians)."""

from urllib.parse import urlencode

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from everybranch.core.ids import uuid_or_404
from everybranch.policy import Cap, require_cap
from everybranch.policy.people import Level, viewer_for

from . import merge as merging
from .models import DuplicateDismissal, Person, PersonMerge
from .presenters import person_profile, person_ref


@require_cap(Cap.REVIEW_GENEALOGY)
def duplicates(request):
    pairs = [
        (person_ref(a, Level.FULL), person_ref(b, Level.FULL)) for a, b in merging.candidates()
    ]
    return render(
        request,
        "genealogy/duplicates.html",
        {"pairs": pairs, "merges": PersonMerge.objects.select_related("survivor", "merged")[:30]},
    )


def _pair(request):
    a = get_object_or_404(Person, pk=uuid_or_404(request.GET.get("a") or request.POST.get("a")))
    b = get_object_or_404(Person, pk=uuid_or_404(request.GET.get("b") or request.POST.get("b")))
    return a, b


@require_cap(Cap.REVIEW_GENEALOGY)
def compare(request):
    a, b = _pair(request)
    viewer = viewer_for(request)
    profiles = [person_profile(viewer, a), person_profile(viewer, b)]
    if None in profiles:
        raise Http404
    keep = request.GET.get("keep") or str(a.pk)
    return render(
        request,
        "genealogy/merge_compare.html",
        {
            "a": profiles[0],
            "b": profiles[1],
            "keep": keep,
            "problems": merging.blockers(a, b),
        },
    )


@require_POST
@require_cap(Cap.REVIEW_GENEALOGY)
def do_merge(request):
    a, b = _pair(request)
    keep = request.POST.get("keep")
    survivor, dup = (a, b) if keep == str(a.pk) else (b, a)
    try:
        merging.merge(survivor, dup, request.user, (request.POST.get("reason") or "").strip())
    except merging.MergeError as exc:
        messages.error(request, str(exc))
        query = urlencode({"a": a.pk, "b": b.pk, "keep": keep or ""})
        return redirect(f"{reverse('genealogy:merge_compare')}?{query}")
    messages.success(
        request,
        f"Merged. Everything about both records is now on {survivor.display_name}'s life page. "
        "You can undo this from Possible Duplicates.",
    )
    return redirect("genealogy:person", survivor.pk)


@require_POST
@require_cap(Cap.REVIEW_GENEALOGY)
def dismiss(request):
    a, b = _pair(request)
    first, second = sorted([a, b], key=lambda p: str(p.pk))
    DuplicateDismissal.objects.get_or_create(
        person_a=first, person_b=second, defaults={"dismissed_by": request.user}
    )
    messages.success(request, f"Noted: {a.display_name} and {b.display_name} are different people.")
    return redirect("genealogy:duplicates")


@require_POST
@require_cap(Cap.REVIEW_GENEALOGY)
def undo_merge(request, pk):
    record = get_object_or_404(PersonMerge, pk=pk)
    try:
        merging.undo(record, request.user)
    except merging.MergeError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "The merge was undone; both records are back as they were.")
    return redirect("genealogy:duplicates")
