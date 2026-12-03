"""Editor's Desk → Import GEDCOM (family historians)."""

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from everybranch.contributions.duplicates import possible_duplicates
from everybranch.core.ids import is_uuid
from everybranch.policy import Cap, require_cap
from everybranch.policy.people import Level, access_levels, viewer_for

from . import gedcom_import as gi
from .models import GedcomImport, Person
from .presenters import person_ref

PAGE = 1000  # people shown per preview page (family files rarely exceed this)


@require_cap(Cap.REVIEW_GENEALOGY)
def imports(request):
    if request.method == "POST":
        upload = request.FILES.get("file")
        if not upload:
            messages.error(request, "Choose a .ged file first.")
            return redirect("genealogy:imports")
        try:
            people, families = gi.parse(gi.read_upload(upload))
        except gi.ImportError_ as exc:
            messages.error(request, str(exc))
            return redirect("genealogy:imports")
        imp = GedcomImport.objects.create(
            filename=upload.name[:255],
            uploaded_by=request.user,
            data=gi.to_data(people, families),
            people_count=len(people),
            family_count=len(families),
        )
        return redirect("genealogy:import_detail", imp.pk)
    return render(request, "genealogy/imports.html", {"imports": GedcomImport.objects.all()[:50]})


def _suggestions(viewer, rows):
    """Each person in the file with up to three possible matches already in the archive."""
    out = []
    for row in rows:
        matches = possible_duplicates(viewer, row["given"], row["surname"], row["born"], limit=3)
        levels = access_levels(viewer, matches)
        refs = [person_ref(p, levels[p.pk]) for p in matches]
        # Suggest a match only when the name and birth year agree closely.
        strong = None
        for p, ref in zip(matches, refs, strict=True):
            try:
                year = gi.fuzzy(row["born"]).year()
            except Exception:  # noqa: BLE001
                year = None
            if year and p.birth.year() and abs(p.birth.year() - year) <= 2:
                strong = ref.id
                break
        out.append({**row, "matches": refs, "suggested": strong or "new"})
    return out


@require_cap(Cap.REVIEW_GENEALOGY)
def import_detail(request, pk):
    imp = get_object_or_404(GedcomImport, pk=pk)
    viewer = viewer_for(request)
    people, families = gi.from_data(imp.data)
    rows = [gi.summary_line(p) for p in people.values()]
    rows.sort(key=lambda r: (r["surname"].lower(), r["given"].lower()))
    try:
        page = max(int(request.GET.get("page", 1)), 1)
    except ValueError:
        page = 1
    shown = rows[(page - 1) * PAGE : page * PAGE]
    created = None
    if imp.status != GedcomImport.Status.PREVIEW:
        ids = (imp.created or {}).get("people", [])
        created = Person.objects.filter(pk__in=ids[:50])
    return render(
        request,
        "genealogy/import_detail.html",
        {
            "imp": imp,
            "rows": _suggestions(viewer, shown)
            if imp.status == GedcomImport.Status.PREVIEW
            else shown,
            "page": page,
            "pages": (len(rows) + PAGE - 1) // PAGE,
            "total": len(rows),
            "created_people": created,
        },
    )


@require_POST
@require_cap(Cap.REVIEW_GENEALOGY)
def import_run(request, pk):
    with transaction.atomic():
        # Locked, and re-checked: a double click or two historians can't import it twice.
        imp = get_object_or_404(
            GedcomImport.objects.select_for_update(), pk=pk, status=GedcomImport.Status.PREVIEW
        )
        people, _ = gi.from_data(imp.data)
        decisions = {}
        chosen = {request.POST.get(f"d:{xref}", "new") for xref in people} - {"new", "skip"}
        # A match must be someone this historian may fully see: an id typed into the request
        # mustn't attach imported facts to a person hidden from them.
        candidates = list(Person.objects.filter(pk__in=[c for c in chosen if is_uuid(c)]))
        levels = access_levels(viewer_for(request), candidates)
        allowed = {str(pk) for pk, level in levels.items() if level == Level.FULL}
        for xref in people:
            # Only people the historian actually saw can be matched; anyone not on the
            # submitted page is added as new (never silently attached to an existing record).
            choice = request.POST.get(f"d:{xref}", "new")
            if choice not in ("new", "skip") and choice not in allowed:
                choice = "new"
            decisions[xref] = choice
        imp.decisions = decisions
        imp.created = gi.run_import(imp, request.user, decisions)
        imp.status = GedcomImport.Status.IMPORTED
        imp.save(update_fields=["decisions", "created", "status"])
    n = len(imp.created["people"])
    messages.success(
        request,
        f"Imported {n} new {'person' if n == 1 else 'people'}. Everything is marked "
        "unverified until checked against original records.",
    )
    return redirect("genealogy:import_detail", imp.pk)


@require_POST
@require_cap(Cap.REVIEW_GENEALOGY)
def import_undo(request, pk):
    with transaction.atomic():
        imp = get_object_or_404(
            GedcomImport.objects.select_for_update(), pk=pk, status=GedcomImport.Status.IMPORTED
        )
        gi.undo_import(imp, request.user)
        imp.status = GedcomImport.Status.UNDONE
        imp.save(update_fields=["status"])
    messages.success(request, "The import was undone. Its records are retracted and hidden.")
    return redirect("genealogy:import_detail", imp.pk)
