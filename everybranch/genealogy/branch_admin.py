"""Managing branches (Editor's Desk → Branches), for family historians.

A branch is a way to browse part of the family: an ancestor and their descendants, a person and
their ancestors, or a hand-picked group. Branches never grant or limit access — privacy comes
from family circles — so every person in a branch is still shown at the viewer's own level.
"""

from django import forms
from django.contrib import messages
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.core.ids import is_uuid
from everybranch.policy import Cap, require_cap
from everybranch.policy.people import Level, access_level, viewer_for

from . import branches as branch_rules
from .models import Branch, Person
from .presenters import person_ref


class BranchForm(forms.ModelForm):
    class Meta:
        model = Branch
        fields = [
            "name",
            "slug",
            "definition",
            "generations",
            "include_partners",
            "description",
            "history",
        ]
        labels = {
            "slug": "Web address",
            "definition": "Who is in this branch?",
            "generations": "How many generations (blank: all)",
            "include_partners": "Include husbands, wives and partners",
            "history": "The branch's story",
        }
        help_texts = {
            "slug": "Leave blank to make one from the name.",
            "description": "One or two sentences shown on the Branches page.",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 2}),
            "history": forms.Textarea(attrs={"rows": 5}),
            "definition": forms.RadioSelect,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False

    def clean_slug(self):
        slug = self.cleaned_data.get("slug") or slugify(self.cleaned_data.get("name", ""))[:50]
        if not slug:
            raise forms.ValidationError("Give the branch a name.")
        taken = Branch.objects.filter(slug=slug).exclude(pk=self.instance.pk).exists()
        if taken:
            raise forms.ValidationError("Another branch already uses this web address.")
        return slug


def _person(viewer, pid):
    if not is_uuid(pid):
        return None
    person = Person.objects.filter(pk=pid).first()
    if person is None or access_level(viewer, person) < Level.FULL:
        return None
    return person


def _audit(user, branch, action, summary):
    record(
        actor=user,
        category=Category.GENEALOGY,
        action=action,
        entity=branch,
        summary=summary,
    )


@require_cap(Cap.REVIEW_GENEALOGY)
def manage(request):
    rows = [
        {"branch": b, "count": len(branch_rules.member_ids(b))}
        for b in Branch.objects.select_related("anchor")
    ]
    return render(request, "genealogy/branch_manage.html", {"rows": rows})


@require_cap(Cap.REVIEW_GENEALOGY)
def edit(request, pk=None):
    """One form: "Find", "Start from this person" and "Add" buttons re-show the page with
    everything typed so far kept; only "Save branch" saves."""
    viewer = viewer_for(request)
    branch = get_object_or_404(Branch, pk=pk) if pk else Branch()
    posted = request.method == "POST"
    saving = posted and request.POST.get("action") == "save"
    form = BranchForm(request.POST if posted else None, instance=branch)
    if posted:
        anchor = _person(viewer, request.POST.get("set_anchor") or request.POST.get("anchor"))
        curated = [p for p in (_person(viewer, i) for i in request.POST.getlist("people")) if p]
        if (add := _person(viewer, request.POST.get("add_person"))) and add not in curated:
            curated.append(add)
        if remove := request.POST.get("remove_person"):
            curated = [p for p in curated if str(p.pk) != remove]
    else:
        anchor = branch.anchor if pk else None
        curated = list(branch.curated_people.all()) if pk else []

    if saving and form.is_valid():
        definition = form.cleaned_data["definition"]
        if definition != Branch.Definition.CURATED and anchor is None:
            form.add_error(None, "Choose the person this branch starts from.")
        elif definition == Branch.Definition.CURATED and not curated:
            form.add_error(None, "Add at least one person to a hand-picked branch.")
        else:
            is_new = pk is None
            branch = form.save(commit=False)
            branch.anchor = anchor if definition != Branch.Definition.CURATED else None
            if is_new:
                branch.created_by = request.user
            branch.save()
            branch.curated_people.set(curated if definition == Branch.Definition.CURATED else [])
            _audit(
                request.user,
                branch,
                "genealogy.branch_created" if is_new else "genealogy.branch_changed",
                f"{request.user.display_name} {'created' if is_new else 'changed'} the "
                f"branch “{branch.name}”",
            )
            messages.success(request, f"Saved “{branch.name}”.")
            return redirect("genealogy:branch_manage")

    if posted and not saving:
        form.errors.clear()  # still choosing people: don't nag about unfinished fields
    matches = []
    if q := (request.POST.get("find") or "").strip() if posted else "":
        from .views import filtered_people

        matches = [
            person_ref(p, Level(p.disclosure))
            for p in filtered_people(viewer, {"q": q})[:12]
            if p.disclosure == Level.FULL
        ]
    return render(
        request,
        "genealogy/branch_edit.html",
        {
            "form": form,
            "branch": branch,
            "editing": pk is not None,
            "anchor": person_ref(anchor, Level.FULL) if anchor else None,
            "curated": [person_ref(p, Level.FULL) for p in curated],
            "matches": matches,
            "find": q,
        },
    )


@require_POST
@require_cap(Cap.REVIEW_GENEALOGY)
def delete(request, pk):
    branch = get_object_or_404(Branch, pk=pk)
    name = branch.name
    try:
        _audit(
            request.user,
            branch,
            "genealogy.branch_deleted",
            f"{request.user.display_name} removed the branch “{name}”",
        )
        branch.delete()
    except ProtectedError:
        messages.error(request, "This branch is still used elsewhere and can't be removed.")
        return redirect("genealogy:branch_edit", branch.pk)
    messages.success(request, f"Removed “{name}”. Nobody in it was changed.")
    return redirect("genealogy:branch_manage")
