from django.core.paginator import Paginator
from django.db.models import Case, CharField, DateField, F, Q, Value, When
from django.db.models.functions import TruncYear
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from everybranch.policy import Cap, has_cap, require_cap
from everybranch.policy.people import (
    Level,
    annotate_level,
    level_conditions,
    search_condition,
    viewer_for,
    visible_people,
)

from . import branches as branch_rules
from .models import Branch, Person, PrivacyTier
from .presenters import person_profile, person_ref
from .tree import ANCESTOR_GENERATIONS, DESCENDANT_GENERATIONS, build_tree

LEVELS = {level.name: level for level in Level}  # templates would call the enum class
VIEWS = ("family", "ancestors", "descendants")


def _int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _directory_rows(viewer, qs):
    """Rows for list pages: each person rendered at the level the viewer may see."""
    rows = []
    for person in qs:
        level = Level(person.disclosure)
        ref = person_ref(person, level)
        rows.append({"ref": ref, "place": person.birth_place if level == Level.FULL else ""})
    return rows


def filtered_people(viewer, params, base=None):
    qs = annotate_level(base if base is not None else visible_people(viewer), viewer)
    conds = level_conditions(viewer)
    words = [w for w in (params.get("q") or "").split() if w]
    if words:
        qs = qs.filter(search_condition(viewer, words))
    born_from, born_to = _int(params.get("born_from")), _int(params.get("born_to"))
    if born_from or born_to:
        # Birth years are visible at BASIC and above; range overlap with the fuzzy birth range.
        date_q = Q(birth_sort_lo__isnull=False) | Q(birth_sort_hi__isnull=False)
        if born_from:
            date_q &= Q(birth_sort_hi__year__gte=born_from) | Q(birth_sort_hi__isnull=True)
        if born_to:
            date_q &= Q(birth_sort_lo__year__lte=born_to) | Q(birth_sort_lo__isnull=True)
        qs = qs.filter((conds[Level.FULL] | conds[Level.BASIC]) & date_q)
    place = (params.get("place") or "").strip().lower()
    if place:
        qs = qs.filter(conds[Level.FULL] & Q(search_full__contains=place))
    status = params.get("status")
    if status == "living":
        qs = qs.exclude(privacy_tier=PrivacyTier.HISTORICAL)
    elif status == "deceased":
        qs = qs.filter(privacy_tier=PrivacyTier.HISTORICAL)
    # People shown by first name only are sorted by first name, so their position in the list
    # can't hint at a surname the viewer isn't allowed to see.
    sort_key = Case(
        When(disclosure=int(Level.MINIMAL), then=F("search_minimal")),
        default=F("sort_name"),
        output_field=CharField(),
    )
    # Likewise, sort by birth only as precisely as each row may show it: the full date for full
    # access, the year for "basic", and not at all for first-name-only rows — otherwise a row's
    # position between its neighbours would give away a date the viewer can't see.
    birth_key = Case(
        When(disclosure=int(Level.FULL), then=F("birth_sort_lo")),
        When(disclosure=int(Level.BASIC), then=TruncYear("birth_sort_lo")),
        default=Value(None),
        output_field=DateField(),
    )
    if params.get("sort") == "born":
        return qs.order_by(birth_key.asc(nulls_last=True), sort_key, "pk")
    return qs.order_by(sort_key, birth_key.asc(nulls_last=True), "pk")


@require_cap(Cap.VIEW_ARCHIVE)
def directory(request):
    viewer = viewer_for(request)
    branch = None
    base = None
    if slug := request.GET.get("branch"):
        branch = Branch.objects.filter(slug=slug).first()
        if branch:
            base = visible_people(viewer).filter(pk__in=branch_rules.member_ids(branch))
    qs = filtered_people(viewer, request.GET, base)
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "genealogy/directory.html",
        {
            "page": page,
            "rows": _directory_rows(viewer, page.object_list),
            "params": request.GET,
            "branches": Branch.objects.all(),
            "branch": branch,
            "querystring": _querystring(request.GET),
        },
    )


def _querystring(params) -> str:
    keep = params.copy()
    keep.pop("page", None)
    return keep.urlencode()


@require_cap(Cap.VIEW_ARCHIVE)
def person_detail(request, pk):
    viewer = viewer_for(request)
    person = get_object_or_404(Person, pk=pk)
    profile = person_profile(viewer, person)
    if profile is None:
        raise Http404
    can_contribute = profile.level == Level.FULL and has_cap(request.user, Cap.CONTRIBUTE)
    return render(
        request,
        "genealogy/person.html",
        {
            "profile": profile,
            "Level": LEVELS,
            "can_contribute": can_contribute,
            "scrapbook": _scrapbook_for(viewer, person),
            "can_claim": profile.level >= Level.BASIC and _can_claim(request, person),
        },
    )


def _can_claim(request, person) -> bool:
    """Offer "This is me" to a member with no linked life page, on an unlinked living person."""
    from everybranch.genealogy.models import AccountLink, PrivacyTier

    return (
        person.privacy_tier == PrivacyTier.LIVING_ADULT
        and not AccountLink.objects.filter(user=request.user).exists()
        and not AccountLink.objects.filter(person=person).exists()
    )


def _scrapbook_for(viewer, person):
    """Scrapbook items about this person — each still filtered by the item privacy rules."""
    from everybranch.policy.items import visible_items
    from everybranch.scrapbook.models import MediaItem, Memory, Moderation, Recipe, ResearchQuestion

    def items(model, **filters):
        return visible_items(viewer, model).filter(moderation=Moderation.VISIBLE, **filters)

    return {
        "photos": items(MediaItem, person_tags__person=person).distinct()[:12],
        "memories": items(Memory, people=person)[:10],
        "recipes": items(Recipe)
        .filter(Q(people=person) | Q(credited_person=person))
        .distinct()[:10],
        "questions": items(ResearchQuestion, people=person)[:10],
    }


@require_cap(Cap.VIEW_ARCHIVE)
def tree(request):
    viewer = viewer_for(request)
    focal = None
    if pid := request.GET.get("person"):
        focal = Person.objects.filter(pk=pid).first() if _is_uuid(pid) else None
    elif viewer.person_id:
        focal = Person.objects.filter(pk=viewer.person_id).first()
    if focal is not None:
        profile = person_profile(viewer, focal)
        if profile is None:
            raise Http404
    else:
        profile = None
    view = request.GET.get("view") if request.GET.get("view") in VIEWS else "ancestors"
    generations = _int(request.GET.get("generations"), 4)
    certain_only = request.GET.get("certain_only") == "1"
    as_list = request.GET.get("format") == "list"
    editable = has_cap(request.user, Cap.CONTRIBUTE)
    tree_data = None
    if focal is not None and view != "family":
        tree_data = build_tree(viewer, focal, view, generations, certain_only, editable=editable)
    search_results = []
    if q := (request.GET.get("q") or "").strip():
        qs = filtered_people(viewer, {"q": q})[:20]
        search_results = _directory_rows(viewer, qs)
    allowed = ANCESTOR_GENERATIONS if view == "ancestors" else DESCENDANT_GENERATIONS
    # ?partial=1: just the tree section, swapped in place by tree.js (no page reload).
    template = (
        "genealogy/_tree_section.html" if request.GET.get("partial") else "genealogy/tree.html"
    )
    return render(
        request,
        template,
        {
            "editable": editable,
            "is_reviewer": has_cap(request.user, Cap.REVIEW_GENEALOGY),
            "focal": profile,
            "view": view,
            "views": [
                ("ancestors", "Ancestors"),
                ("descendants", "Descendants"),
                ("family", "Immediate family"),
            ],
            "generation_choices": list(allowed),
            "generations": tree_data.generations if tree_data else generations,
            "certain_only": certain_only,
            "as_list": as_list,
            "tree": tree_data,
            "search_results": search_results,
            "q": q,
            "Level": LEVELS,
        },
    )


def _is_uuid(value: str) -> bool:
    import uuid

    try:
        uuid.UUID(value)
        return True
    except ValueError:
        return False


@require_cap(Cap.VIEW_ARCHIVE)
def branch_list(request):
    viewer = viewer_for(request)
    items = []
    for branch in Branch.objects.select_related("anchor"):
        ids = branch_rules.member_ids(branch)
        count = visible_people(viewer).filter(pk__in=ids).count()
        anchor = None
        if branch.anchor:
            anchor = person_ref(branch.anchor, _level_of(viewer, branch.anchor))
        items.append({"branch": branch, "count": count, "anchor": anchor})
    return render(
        request,
        "genealogy/branches.html",
        {"items": items, "can_manage": has_cap(request.user, Cap.REVIEW_GENEALOGY)},
    )


def _level_of(viewer, person):
    from everybranch.policy.people import access_level

    return access_level(viewer, person)


@require_cap(Cap.VIEW_ARCHIVE)
def branch_detail(request, slug):
    viewer = viewer_for(request)
    branch = get_object_or_404(Branch, slug=slug)
    base = visible_people(viewer).filter(pk__in=branch_rules.member_ids(branch))
    qs = filtered_people(viewer, {}, base)
    page = Paginator(qs, 60).get_page(request.GET.get("page"))
    anchor = person_ref(branch.anchor, _level_of(viewer, branch.anchor)) if branch.anchor else None
    return render(
        request,
        "genealogy/branch.html",
        {
            "branch": branch,
            "page": page,
            "rows": _directory_rows(viewer, page.object_list),
            "anchor": anchor,
            "can_manage": has_cap(request.user, Cap.REVIEW_GENEALOGY),
        },
    )
