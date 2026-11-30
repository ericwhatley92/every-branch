from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from everybranch.core.ids import is_uuid
from everybranch.genealogy.models import Branch, Person
from everybranch.genealogy.presenters import person_ref
from everybranch.genealogy.views import filtered_people
from everybranch.policy import Cap, has_cap, require_cap
from everybranch.policy.people import Level, access_level, viewer_for

from .books import ALL_SECTIONS
from .models import JobKind, PrintJob, PrivacyMode

MAX_WAITING = 3
SECTION_LABELS = {
    "introduction": "Introduction",
    "pedigree": "Pedigree charts",
    "descendants": "Descendant chart",
    "group_sheets": "Family group sheets",
    "biographies": "Life stories of each person",
    "photos": "Photographs",
    "memories": "Memories and stories",
    "recipes": "Family recipes",
    "articles": "Historical articles",
    "sources": "Sources",
    "research": "Research notes",
    "index": "Surname index",
}
MEMBER_KINDS = [
    JobKind.PEDIGREE,
    JobKind.DESCENDANTS,
    JobKind.GROUP_SHEET,
    JobKind.REGISTER,
    JobKind.BOOK,
    JobKind.GEDCOM,
]


def _int(value, default, lo, hi):
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


@require_cap(Cap.VIEW_ARCHIVE)
def print_center(request):
    viewer = viewer_for(request)
    person = None
    if pid := request.GET.get("person") or request.POST.get("person_id"):
        candidate = Person.objects.filter(pk=pid).first() if is_uuid(pid) else None
        if candidate and access_level(viewer, candidate) >= Level.BASIC:
            person = candidate
    if request.method == "POST":
        kind = request.POST.get("kind")
        mode = request.POST.get("privacy_mode")
        if kind not in MEMBER_KINDS or mode not in PrivacyMode.values:
            raise Http404
        waiting = PrintJob.objects.filter(
            requested_by=request.user, status__in=["queued", "running"]
        ).count()
        if waiting >= MAX_WAITING:
            messages.error(request, "Please wait for your other print jobs to finish first.")
            return redirect("printing:center")
        params = {"generations": _int(request.POST.get("generations"), 5, 1, 12)}
        branch = None
        if kind == JobKind.BOOK and request.POST.get("branch"):
            branch = Branch.objects.filter(slug=request.POST["branch"]).first()
            if branch:
                params["branch"] = branch.slug
        if kind != JobKind.GEDCOM and not person and not branch:
            messages.error(request, "Choose a person first.")
            return redirect("printing:center")
        if person:
            params["person_id"] = str(person.pk)
        if kind == JobKind.BOOK:
            params["direction"] = (
                request.POST.get("direction", "ancestors")
                if request.POST.get("direction") in ("ancestors", "descendants", "both")
                else "ancestors"
            )
            params["sections"] = [
                s for s in request.POST.getlist("sections") if s in ALL_SECTIONS
            ] or ALL_SECTIONS
        name = person.display_name if person else (branch.name if branch else "The archive")
        title = (request.POST.get("title") or "").strip()[:200] or {
            JobKind.PEDIGREE: f"Pedigree of {name}",
            JobKind.DESCENDANTS: f"Descendants of {name}",
            JobKind.GROUP_SHEET: f"Family group sheets: {name}",
            JobKind.REGISTER: f"Register of {name}'s descendants",
            JobKind.BOOK: f"The family of {name}",
            JobKind.GEDCOM: "Family tree (GEDCOM)",
        }[kind]
        PrintJob.objects.create(
            kind=kind, privacy_mode=mode, params=params, title=title, requested_by=request.user
        )
        messages.success(request, "We're preparing it now. This page updates when it's ready.")
        return redirect("printing:center")
    results = []
    if q := (request.GET.get("find") or "").strip():
        results = [
            person_ref(p, Level(p.disclosure))
            for p in filtered_people(viewer, {"q": q})[:12]
            if p.disclosure >= Level.BASIC
        ]
    jobs = PrintJob.objects.filter(requested_by=request.user).exclude(kind=JobKind.ARCHIVE)[:30]
    pending = any(j.status in ("queued", "running") for j in jobs)
    if request.GET.get("partial") == "jobs":  # polled by print-status.js
        return render(request, "printing/_jobs.html", {"jobs": jobs, "pending": pending})
    return render(
        request,
        "printing/center.html",
        {
            "person": person_ref(person, access_level(viewer, person)) if person else None,
            "results": results,
            "jobs": jobs,
            "modes": PrivacyMode.choices,
            "sections": [(s, SECTION_LABELS[s]) for s in ALL_SECTIONS],
            "branches": Branch.objects.all(),
            "pending": any(j.status in ("queued", "running") for j in jobs),
        },
    )


@require_cap(Cap.VIEW_ARCHIVE)
def download(request, pk):
    job = get_object_or_404(PrintJob, pk=pk, status=PrintJob.Status.DONE)
    if job.requested_by_id != request.user.pk and not has_cap(request.user, Cap.EXPORT_ARCHIVE):
        raise Http404
    if job.kind == JobKind.ARCHIVE and not has_cap(request.user, Cap.EXPORT_ARCHIVE):
        raise PermissionDenied
    try:
        handle = job.file.open("rb")
    except FileNotFoundError as exc:
        raise Http404 from exc
    return FileResponse(
        handle,
        as_attachment=True,
        filename=job.filename,
        content_type=job.content_type or "application/octet-stream",
    )


@require_cap(Cap.EXPORT_ARCHIVE)
def archive(request):
    jobs = PrintJob.objects.filter(kind__in=[JobKind.ARCHIVE, JobKind.GEDCOM]).select_related(
        "requested_by"
    )[:50]
    return render(
        request,
        "printing/_jobs.html" if request.GET.get("partial") == "jobs" else "printing/archive.html",
        {
            "jobs": jobs,
            "pending": any(j.status in ("queued", "running") for j in jobs),
            "show_requester": True,
        },
    )


@require_POST
@require_cap(Cap.EXPORT_ARCHIVE)
def archive_start(request):
    kind = request.POST.get("kind")
    if kind not in (JobKind.ARCHIVE, JobKind.GEDCOM):
        raise Http404
    PrintJob.objects.create(
        kind=kind,
        privacy_mode=PrivacyMode.PERMITTED,
        requested_by=request.user,
        title="Full archive export" if kind == JobKind.ARCHIVE else "Full family tree (GEDCOM)",
        params={"full": True},
    )
    messages.success(request, "The export has started. It will be listed here when ready.")
    return redirect("printing:archive")
