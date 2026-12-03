from django.core.paginator import Paginator
from django.db.models import Case, CharField, DateField, F, Q, Value, When
from django.db.models.functions import TruncYear
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from everybranch.policy import Cap, has_cap, require_cap
from everybranch.policy.people import (
    Level,
    access_levels,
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
VIEWS = ("hourglass", "cousins", "family", "ancestors", "descendants")
VIEW_LABELS = {
    "hourglass": "Ancestors & descendants",
    "cousins": "Aunts, uncles & cousins",
    "family": "Immediate family",
    "ancestors": "Ancestors",
    "descendants": "Descendants",
}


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
    if person.merged_into_id:  # a duplicate merged into another record: go there instead
        return redirect("genealogy:person", person.merged_into_id)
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
            "can_invite": _invite_name(profile, person),
            "related": _relationship_to_viewer(viewer, person),
        },
    )


def _invite_name(profile, person) -> str:
    """The first name to use in "Invite … to join", or "" when they can't be invited by name
    (children, the dead, people with an account, or people this viewer barely sees)."""
    from everybranch.membership.services import can_be_invited

    if profile.level < Level.BASIC or not can_be_invited(person):
        return ""
    return profile.ref.name.split()[0] if profile.ref.name else ""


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
        if focal is not None and focal.merged_into_id:
            from .merge import resolve

            focal = resolve(focal)
    elif viewer.person_id:
        focal = Person.objects.filter(pk=viewer.person_id).first()
    if focal is not None:
        profile = person_profile(viewer, focal)
        if profile is None:
            raise Http404
    else:
        profile = None
    view = request.GET.get("view") if request.GET.get("view") in VIEWS else "hourglass"
    generations = _int(request.GET.get("generations"), 3 if view == "hourglass" else 4)
    # "+ Add" boxes can be switched off; the choice is remembered for this sign-in.
    if request.GET.get("add_boxes") in ("0", "1"):
        request.session["tree_add_boxes"] = request.GET["add_boxes"] == "1"
    add_boxes = request.session.get("tree_add_boxes", True)
    if request.GET.get("partners") in ("0", "1"):
        request.session["tree_partners"] = request.GET["partners"] == "1"
    show_partners = request.session.get("tree_partners", True)
    certain_only = request.GET.get("certain_only") == "1"
    as_list = request.GET.get("format") == "list"
    editable = has_cap(request.user, Cap.CONTRIBUTE)
    tree_data = None
    if focal is not None and view != "family":
        tree_data = build_tree(
            viewer,
            focal,
            view,
            generations,
            certain_only,
            editable=editable,
            gaps=add_boxes,
            partners=show_partners,
        )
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
            "add_choices": [("parent", "Parent"), ("child", "Child"), ("partner", "Partner")],
            "tree_empty": focal is None
            and not Person.objects.filter(merged_into__isnull=True).exists(),
            "focal": profile,
            "view": view,
            "views": [(value, VIEW_LABELS[value]) for value in VIEWS],
            "view_label": VIEW_LABELS[view],
            "add_boxes": add_boxes,
            "show_partners": show_partners,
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


def _relationship_to_viewer(viewer, person):
    """ "Harold Whitlow is your great-grandfather." for a member linked to their life page."""
    from .relationship import relationship, sentence

    if not viewer.person_id or str(viewer.person_id) == str(person.pk):
        return None
    me = Person.objects.filter(pk=viewer.person_id).first()
    if me is None:
        return None
    rel = relationship(viewer, me, person)
    if rel is None:
        return None
    return sentence(
        rel, "you", person_ref(person, _level_of(viewer, person)).name, a_is_viewer=True
    )


def _pick(viewer, params, key):
    """A person chosen by id (?a=…) if the viewer may see them at all."""
    pid = params.get(key)
    if not pid or not _is_uuid(pid):
        return None
    from .merge import resolve

    candidate = resolve(Person.objects.filter(pk=pid).first())
    if candidate is None or _level_of(viewer, candidate) < Level.MINIMAL:
        return None
    return candidate


@require_cap(Cap.VIEW_ARCHIVE)
def relationship_view(request):
    """How are two people related? Defaults to "me" for a member linked to a life page."""
    from .relationship import relationship, sentence

    viewer = viewer_for(request)
    params = request.GET
    a = _pick(viewer, params, "a")
    if a is None and viewer.person_id and not params.get("a"):
        a = Person.objects.filter(pk=viewer.person_id).first()
    b = _pick(viewer, params, "b")
    result = text = None
    refs = {}
    if a and b:
        result = relationship(viewer, a, b)
        people = {a.pk: a, b.pk: b}
        if result:
            people.update({p.pk: p for p in [*result.up, *result.down]})
        levels = access_levels(viewer, people.values())
        refs = {pk: person_ref(p, levels[pk]) for pk, p in people.items()}
        is_me = str(a.pk) == str(viewer.person_id)
        if result:
            text = sentence(result, refs[a.pk].name, refs[b.pk].name, a_is_viewer=is_me)
    searches = {}
    for side in ("a", "b"):
        q = (params.get(f"find_{side}") or "").strip()
        searches[side] = {
            "q": q,
            "results": _directory_rows(viewer, filtered_people(viewer, {"q": q})[:10]) if q else [],
        }

    def chain(people):
        return [refs[p.pk] for p in people] if result else []

    def ref(person):
        if person is None:
            return None
        return refs.get(person.pk) or person_ref(person, _level_of(viewer, person))

    return render(
        request,
        "genealogy/relationship.html",
        {
            "a": ref(a),
            "b": ref(b),
            "a_id": str(a.pk) if a else "",
            "b_id": str(b.pk) if b else "",
            "result": result,
            "text": text,
            "up": chain(result.up) if result else [],
            "down": chain(result.down) if result else [],
            "via": person_ref(result.via, _level_of(viewer, result.via))
            if result and result.via
            else None,
            "searches": searches,
        },
    )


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
