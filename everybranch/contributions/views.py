from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from everybranch.core.ids import uuid_or_404
from everybranch.genealogy.models import Fact, FactType, NameType, Person, ReviewStatus
from everybranch.genealogy.presenters import person_ref
from everybranch.genealogy.views import filtered_people
from everybranch.policy import Cap, has_cap, require_cap
from everybranch.policy.people import (
    Level,
    access_level,
    access_levels,
    fact_visible,
    is_privileged_for,
    viewer_for,
)

from . import ops, services
from .duplicates import possible_duplicates
from .forms import (
    ConnectForm,
    FactForm,
    NameCorrectionForm,
    NameForm,
    RelativeForm,
    ReviewForm,
    SourceForm,
)
from .models import OPEN_STATUSES, ChangeSet, ChangeSetStatus, ChangeStatus, Op


def _contributable_person(request, pk):
    """Contributions are only possible about people the member can fully see."""
    viewer = viewer_for(request)
    from everybranch.genealogy.merge import resolve

    person = resolve(get_object_or_404(Person, pk=pk))  # a merged duplicate: its survivor
    if access_level(viewer, person) < Level.FULL:
        raise Http404
    return person, viewer


def _privileged(request, person):
    return is_privileged_for(viewer_for(request), person)


def _parent_candidates(viewer, person) -> list[tuple[str, str]]:
    """People already in the tree who may be this person's missing parent: partners of their
    recorded parents (e.g. a father's wife), not already their parent. (id, label)."""
    from everybranch.genealogy import graph

    if graph.parent_links([person.pk]).count() >= 2:
        return []
    links = graph.parent_links([person.pk]).select_related("parent")
    parents = {lk.parent_id: lk.parent for lk in links}
    found = {}
    for union in graph.unions_of(parents):
        for a, b in ((union.partner_a, union.partner_b), (union.partner_b, union.partner_a)):
            if a is not None and a.pk in parents and b is not None:
                if b.pk not in parents and b.pk != person.pk and not b.merged_into_id:
                    found[b.pk] = (b, a)
    levels = access_levels(viewer, [b for b, _ in found.values()])
    return [
        (str(pk), f"{person_ref(b, Level.FULL).name} (partner of {person_ref(a, Level.FULL).name})")
        for pk, (b, a) in found.items()
        if levels[pk] == Level.FULL
    ]


def _connect_parent_change(person, form) -> dict:
    """Connect someone already in the tree as this person's parent (instead of a new one)."""
    d = form.cleaned_data
    return {
        "op": Op.ADD_PARENT_LINK,
        "payload": {
            "parent_id": d["existing_parent"],
            "child_id": str(person.pk),
            "kind": d.get("parent_kind") or "biological",
            "evidence": form.evidence_payload(),
        },
    }


def _partner_choices(viewer, person) -> list[tuple[str, str]]:
    """The person's partners the viewer may fully see, as (id, name): a new child's likely
    other parent."""
    from everybranch.genealogy import graph

    others = {}
    for union in graph.unions_of([person.pk]):
        other = union.partner_b if union.partner_a_id == person.pk else union.partner_a
        if other is not None and not other.merged_into_id:
            others[other.pk] = other
    levels = access_levels(viewer, others.values())
    return [
        (str(pk), person_ref(other, Level.FULL).name)
        for pk, other in others.items()
        if levels[pk] == Level.FULL
    ]


# A historian approving their own changes as they save them: later changes in the same batch
# see the record already updated by earlier ones, which isn't a stale suggestion.
OWN_BATCH = ops.Decision(acknowledge_stale=True)


def _can_approve(request) -> bool:
    return has_cap(request.user, Cap.REVIEW_GENEALOGY)


def _submit(request, *, title, reason, changes, subject):
    """Create the contribution. A family historian who leaves "Approve now" ticked (the
    default for them) applies it straight away; it is still recorded and reversible."""
    draft = "save_draft" in request.POST
    approve_now = not draft and bool(request.POST.get("approve_now")) and _can_approve(request)
    try:
        with transaction.atomic():
            changeset = services.create_changeset(
                submitter=request.user,
                title=title,
                reason=reason,
                changes=changes,
                subject=subject,
                draft=draft,
            )
            if approve_now:
                for change in changeset.changes.order_by("sort_order"):
                    services.approve(change, request.user, OWN_BATCH, "Approved on saving")
    except ops.ChangeError as exc:
        messages.error(request, str(exc))
        return None
    if approve_now:
        messages.success(request, "Saved and approved.")
        if subject is not None:
            return redirect("genealogy:person", subject.pk)
        return redirect("contributions:detail", changeset.pk)
    if draft:
        messages.success(request, "Saved as a draft. You can submit it from My Contributions.")
    else:
        messages.success(
            request,
            "Thank you! A family historian will review this. You can "
            "follow its progress in My Contributions.",
        )
    return redirect("contributions:detail", changeset.pk)


EVIDENCE_NAMES = [
    "reason",
    "source",
    "new_source_title",
    "new_source_type",
    "new_source_derivation",
    "source_detail",
]


def _form_page(request, person, form, heading, intro, **extra):
    from .forms import EvidenceFields

    return render(
        request,
        "contributions/form.html",
        {
            "person": person_ref(person, Level.FULL),
            "form": form,
            "heading": heading,
            "intro": intro,
            "evidence_names": EVIDENCE_NAMES if isinstance(form, EvidenceFields) else [],
            "can_approve": _can_approve(request),
            # Ticked by default for family historians; a re-shown form keeps their choice.
            "approve_checked": request.method != "POST" or bool(request.POST.get("approve_now")),
            **extra,
        },
    )


@require_cap(Cap.CONTRIBUTE)
def add_to_book(request):
    viewer = viewer_for(request)
    person = None
    if pid := request.GET.get("person"):
        candidate = Person.objects.filter(pk=pid).first() if _is_uuid(pid) else None
        if candidate and access_level(viewer, candidate) == Level.FULL:
            person = person_ref(candidate, Level.FULL)
    results = []
    if q := (request.GET.get("q") or "").strip():
        for row in filtered_people(viewer, {"q": q})[:20]:
            if row.disclosure == Level.FULL:
                results.append(person_ref(row, Level.FULL))
    return render(
        request, "contributions/add_to_book.html", {"person": person, "results": results, "q": q}
    )


def _is_uuid(value):
    import uuid

    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


@require_cap(Cap.CONTRIBUTE)
def suggest_fact(request, pk):
    person, viewer = _contributable_person(request, pk)
    privileged = _privileged(request, person)
    fact = None
    if fid := request.GET.get("fact") or request.POST.get("fact_id"):
        fact = get_object_or_404(
            Fact, pk=uuid_or_404(fid), person=person, review_status=ReviewStatus.ACCEPTED
        )
        if not fact_visible(viewer, fact, Level.FULL, privileged):
            raise Http404
    form = FactForm(
        request.POST or None,
        user_is_privileged=privileged,
        fixed_type=fact.fact_type if fact else None,
    )
    if request.method == "POST" and form.is_valid():
        if fact:
            change = {"op": Op.CORRECT_FACT, "target_fact": fact, "payload": form.payload()}
            title = f"Correction to {person}'s {fact.get_fact_type_display().lower()}"
        else:
            change = {"op": Op.ADD_FACT, "target_person": person, "payload": form.payload()}
            title = f"New detail for {person}: {form.cleaned_data['fact_type'].replace('_', ' ')}"
        response = _submit(
            request,
            title=title,
            reason=form.cleaned_data["reason"],
            changes=[change],
            subject=person,
        )
        if response:
            return response
    current = ops.describe_fact(fact) if fact else ""
    heading = "Suggest a correction" if fact else "Add a life event or detail"
    intro = (
        (
            f"The archive currently says: {current}. Tell us what you know. Nothing changes "
            "until a family historian has looked at it, and the old value is kept."
        )
        if fact
        else "Tell us about something that happened in this person's life."
    )
    return _form_page(request, person, form, heading, intro, fact=fact)


@require_cap(Cap.CONTRIBUTE)
def add_relative(request, pk):
    person, viewer = _contributable_person(request, pk)
    chosen = request.GET.get("relationship")
    partners = _partner_choices(viewer, person)
    candidates = _parent_candidates(viewer, person)
    form = RelativeForm(
        request.POST or None,
        initial={"relationship": chosen} if chosen in ("parent", "child", "partner") else None,
        user_is_privileged=_privileged(request, person),
        partners=partners,
        parent_candidates=candidates,
    )
    duplicates = []
    if request.method == "POST" and form.is_valid() and form.cleaned_data.get("existing_parent"):
        response = _submit(
            request,
            title=f"Connect a parent of {person}",
            reason=form.cleaned_data["reason"],
            subject=person,
            changes=[_connect_parent_change(person, form)],
        )
        if response:
            return response
    elif request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        duplicates = (
            []
            if d.get("confirm_new")
            else possible_duplicates(
                viewer, d.get("given", ""), d.get("surname", ""), d.get("born", "")
            )
        )
        if not duplicates:
            name = " ".join(x for x in (d.get("given"), d.get("surname")) if x)
            response = _submit(
                request,
                title=f"Add {name} as {d['relationship']} of {person}",
                reason=d["reason"],
                subject=person,
                changes=[{"op": Op.ADD_PERSON, "target_person": person, "payload": form.payload()}],
            )
            if response:
                return response
        else:
            data = request.POST.copy()
            data["confirm_new"] = "on"
            form = RelativeForm(
                data,
                user_is_privileged=_privileged(request, person),
                partners=partners,
                parent_candidates=candidates,
            )
            form.is_valid()
    levels = access_levels(viewer, duplicates)
    return _form_page(
        request,
        person,
        form,
        "Add a relative",
        f"Add a parent, child or partner of {person}. You don't need to know everything.",
        duplicates=[person_ref(p, levels[p.pk]) for p in duplicates],
        connect_links=[
            (word, connect_url(person.pk, relation))
            for rel, relation, word in CONNECT_FROM_ADD
            if chosen not in ("parent", "child", "partner") or chosen == rel
        ],
        # "Connect to this person" on a likely duplicate keeps the relationship being added.
        relation={rel: relation for rel, relation, _ in CONNECT_FROM_ADD}.get(
            request.POST.get("relationship", ""), ""
        ),
    )


# "+ Parent" / "+ Child" / "+ Partner" -> how this person relates to the one being connected.
CONNECT_FROM_ADD = (
    ("parent", "child_of", "a parent"),
    ("child", "parent_of", "a child"),
    ("partner", "partner_of", "a husband, wife or partner"),
)


NEW_PERSON_REASON = "Added as someone new"


@require_cap(Cap.CONTRIBUTE)
def add_person(request):
    """Add someone who isn't connected to anyone yet: the tree's first person, or an ancestor
    whose children will be added later. Reviewed like every other change; a family historian
    may approve it straight away. "This is me" uses the usual account-link request."""
    from everybranch.genealogy.models import AccountLink
    from everybranch.membership import services as membership

    from .forms import NewPersonForm

    viewer = viewer_for(request)
    can_link = not AccountLink.objects.filter(user=request.user).exists()
    can_approve = has_cap(request.user, Cap.REVIEW_GENEALOGY)
    data = None
    if request.method == "POST":
        data = request.POST.copy()
        if not (data.get("reason") or "").strip():
            data["reason"] = NEW_PERSON_REASON
    initial = {"this_is_me": request.GET.get("me") == "1", "approve_now": True}
    form = NewPersonForm(
        data,
        initial=initial,
        user_is_privileged=can_approve,
        can_link=can_link,
        can_approve=can_approve,
    )
    duplicates = []
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if not d.get("confirm_new"):
            duplicates = possible_duplicates(
                viewer, d.get("given", ""), d.get("surname", ""), d.get("born", "")
            )
        if duplicates:
            data["confirm_new"] = "on"
            form = NewPersonForm(
                data, user_is_privileged=can_approve, can_link=can_link, can_approve=can_approve
            )
            form.is_valid()
        else:
            name = " ".join(x for x in (d.get("given"), d.get("surname")) if x)
            draft = "save_draft" in request.POST
            approve_now = bool(d.get("approve_now")) and can_approve and not draft
            try:
                with transaction.atomic():
                    changeset = services.create_changeset(
                        submitter=request.user,
                        title=f"Add {name} to the family tree",
                        reason=d["reason"],
                        changes=[{"op": Op.ADD_PERSON, "payload": form.payload()}],
                        draft=draft,
                    )
                    if approve_now:
                        change = changeset.changes.get()
                        services.approve(change, request.user, ops.Decision(), "Approved on adding")
                        change.refresh_from_db()
                        person = Person.objects.get(pk=change.applied["person"])
                        if d.get("this_is_me"):
                            link = membership.request_link(request.user, person, "Added myself")
                            if has_cap(request.user, Cap.MANAGE_MEMBERS):
                                membership.decide_link(link, request.user, approve=True)
            except (ops.ChangeError, membership.MembershipError) as exc:
                messages.error(request, str(exc))
            else:
                if approve_now:
                    linked = d.get("this_is_me") and has_cap(request.user, Cap.MANAGE_MEMBERS)
                    messages.success(
                        request,
                        f"{name} is in the family tree"
                        + (" and linked to your account." if linked else ".")
                        + (
                            " An administrator will confirm that this is you."
                            if d.get("this_is_me") and not linked
                            else ""
                        ),
                    )
                    return redirect(f"{reverse('genealogy:tree')}?person={person.pk}&view=family")
                if draft:
                    messages.success(request, "Saved as a draft. Submit it from My Contributions.")
                else:
                    messages.success(
                        request,
                        f"Thank you! A family historian will review {name}."
                        + (
                            " Once they're added, open their page and choose “This is me”."
                            if d.get("this_is_me")
                            else ""
                        ),
                    )
                return redirect("contributions:detail", changeset.pk)
    levels = access_levels(viewer, duplicates)
    return render(
        request,
        "contributions/new_person.html",
        {
            "form": form,
            "duplicates": [person_ref(p, levels[p.pk]) for p in duplicates],
            "evidence_names": EVIDENCE_NAMES,
            "first": not Person.objects.filter(merged_into__isnull=True).exists(),
        },
    )


QUICK_ADD_REASON = "Added from the family tree"
QUICK_EDIT_REASON = "Suggested from the family tree"
QUICK_EDIT_EVENTS = (("birth", FactType.BIRTH), ("death", FactType.DEATH))


def _preferred_fact(viewer, person, fact_type, privileged):
    fact = (
        Fact.objects.filter(
            person=person,
            fact_type=fact_type,
            is_preferred=True,
            review_status=ReviewStatus.ACCEPTED,
        )
        .select_related("place")
        .first()
    )
    if fact and fact_visible(viewer, fact, Level.FULL, privileged):
        return fact
    return None


@require_cap(Cap.CONTRIBUTE)
def quick_edit(request, pk):
    """The family tree's in-place editor for a person's basics (birth and death).

    GET: the current values and links to the fuller forms. POST: one contribution with a
    correction (or a new detail) for each field that changed — reviewed like any other.
    """
    from django.http import JsonResponse
    from django.urls import reverse

    person, viewer = _contributable_person(request, pk)
    privileged = _privileged(request, person)
    facts = {key: _preferred_fact(viewer, person, ft, privileged) for key, ft in QUICK_EDIT_EVENTS}
    names = list(person.names.all())
    main_name = next((n for n in names if n.is_preferred), names[0] if names else None)
    nickname = next((n for n in names if n.name_type == NameType.NICKNAME), None)

    if request.method == "GET":

        def current(fact):
            if fact is None:
                return {"date": "", "place": ""}
            return {
                "date": fact.date.display() if fact.date.is_known else "",
                "place": str(fact.place) if fact.place else "",
            }

        def url(name, query=""):
            return reverse(name, args=[person.pk]) + query

        def scrapbook(section):
            return reverse(f"scrapbook:{section}_add") + f"?person={person.pk}"

        return JsonResponse(
            {
                "name": person_ref(person, Level.FULL).name,
                "living": person.privacy_tier != "historical",
                **{key: current(fact) for key, fact in facts.items()},
                # A new child's likely other parent (offered in the quick-add pop-up).
                "partners": [
                    {"id": pk, "name": name} for pk, name in _partner_choices(viewer, person)
                ],
                # Who may be the missing parent (offered when adding a parent).
                "parent_candidates": [
                    {"id": pk, "name": label} for pk, label in _parent_candidates(viewer, person)
                ],
                "names": {
                    "given": main_name.given if main_name else "",
                    "middle": main_name.middle if main_name else "",
                    "surname": main_name.surname if main_name else "",
                    "nickname": nickname.given if nickname else "",
                },
                "links": [
                    {"label": "Correct the full name", "url": url("contributions:correct_name")},
                    {
                        "label": "Connect to someone already in the tree",
                        "url": url("contributions:connect"),
                    },
                    {"label": "Add another life event", "url": url("contributions:suggest_fact")},
                    {"label": "Add another name", "url": url("contributions:add_name")},
                    {"label": "Add a source", "url": url("contributions:add_source")},
                    {"label": "Share a memory or story", "url": scrapbook("stories")},
                    {"label": "Add a photo or document", "url": scrapbook("album")},
                    {"label": "Add a recipe", "url": scrapbook("kitchen")},
                ],
            }
        )

    changes, errors = [], []
    reason = (request.POST.get("reason") or "").strip() or QUICK_EDIT_REASON
    post = {k: (request.POST.get(k) or "").strip() for k in ("given", "middle", "surname")}
    if request.POST.get("name_changed") == "1" and main_name is not None:
        if not (post["given"] or post["surname"]):
            errors.append("Name: keep at least a first name or a surname.")
        elif any(post[k] != getattr(main_name, k) for k in post):
            payload = {
                "name_id": main_name.pk,
                "prefix": main_name.prefix,
                "suffix": main_name.suffix,
                **post,
            }
            changes.append({"op": Op.CORRECT_NAME, "target_person": person, "payload": payload})
    nick = (request.POST.get("nickname") or "").strip()
    if request.POST.get("nickname_changed") == "1":
        if nickname and not nick:
            errors.append("Goes by: to remove a nickname, ask a family historian.")
        elif nickname and nick != nickname.given:
            changes.append(
                {
                    "op": Op.CORRECT_NAME,
                    "target_person": person,
                    "payload": {
                        **{k: getattr(nickname, k) for k in ops.NAME_PARTS},
                        "name_id": nickname.pk,
                        "given": nick,
                    },
                }
            )
        elif not nickname and nick:
            changes.append(
                {
                    "op": Op.ADD_NAME,
                    "target_person": person,
                    "payload": {"name_type": NameType.NICKNAME, "given": nick},
                }
            )
    for key, fact_type in QUICK_EDIT_EVENTS:
        date = (request.POST.get(f"{key}_date") or "").strip()
        place = (request.POST.get(f"{key}_place") or "").strip()
        if request.POST.get(f"{key}_changed") != "1" or not (date or place):
            continue
        form = FactForm(
            {"fact_type": fact_type, "date": date, "place": place, "reason": reason},
            user_is_privileged=privileged,
        )
        if not form.is_valid():
            label = "Born" if key == "birth" else "Died"
            errors += [f"{label}: {e}" for errs in form.errors.values() for e in errs]
            continue
        if facts[key]:
            changes.append(
                {"op": Op.CORRECT_FACT, "target_fact": facts[key], "payload": form.payload()}
            )
        else:
            changes.append({"op": Op.ADD_FACT, "target_person": person, "payload": form.payload()})
    if errors:
        return JsonResponse({"ok": False, "errors": errors}, status=400)
    if not changes:
        return JsonResponse({"ok": False, "errors": ["Nothing has changed."]}, status=400)
    approve_now = bool(request.POST.get("approve_now")) and has_cap(
        request.user, Cap.REVIEW_GENEALOGY
    )
    try:
        with transaction.atomic():
            changeset = services.create_changeset(
                submitter=request.user,
                title=f"Corrections to {person} from the family tree",
                reason=reason,
                subject=person,
                changes=changes,
            )
            if approve_now:
                for change in changeset.changes.order_by("sort_order"):
                    services.approve(
                        change, request.user, OWN_BATCH, "Approved from the family tree"
                    )
    except ops.ChangeError as exc:
        return JsonResponse({"ok": False, "errors": [str(exc)]}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "approved": approve_now,
            "message": (
                f"Saved. {person}'s details are updated."
                if approve_now
                else "Thank you! A family historian will review your suggestion."
            ),
            "changeset": reverse("contributions:detail", args=[changeset.pk]),
        }
    )


def _quick_connect_parent(request, person, form):
    """The tree pop-up's "already in the tree?" choice: one connection, JSON reply."""
    from django.http import JsonResponse

    approve_now = bool(request.POST.get("approve_now")) and _can_approve(request)
    try:
        with transaction.atomic():
            changeset = services.create_changeset(
                submitter=request.user,
                title=f"Connect a parent of {person}",
                reason=form.cleaned_data["reason"],
                subject=person,
                changes=[_connect_parent_change(person, form)],
            )
            if approve_now:
                services.approve(
                    changeset.changes.get(),
                    request.user,
                    OWN_BATCH,
                    "Approved from the family tree",
                )
    except ops.ChangeError as exc:
        return JsonResponse({"ok": False, "errors": [str(exc)]}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "approved": approve_now,
            "message": (
                f"Connected as a parent of {person}."
                if approve_now
                else "Thank you! A family historian will review your suggestion."
            ),
            "changeset": reverse("contributions:detail", args=[changeset.pk]),
        }
    )


@require_POST
@require_cap(Cap.CONTRIBUTE)
def quick_add(request, pk):
    """The family tree's inline “add a relative” form. Same rules as add_relative, JSON reply.

    The suggestion still goes through review; a family historian may tick "approve now".
    """
    from django.http import JsonResponse

    person, viewer = _contributable_person(request, pk)
    data = request.POST.copy()
    if not (data.get("reason") or "").strip():
        data["reason"] = QUICK_ADD_REASON
    form = RelativeForm(
        data,
        user_is_privileged=_privileged(request, person),
        partners=_partner_choices(viewer, person),
        parent_candidates=_parent_candidates(viewer, person),
    )
    if not form.is_valid():
        errors = [str(e) for errs in form.errors.values() for e in errs]
        return JsonResponse({"ok": False, "errors": errors}, status=400)
    d = form.cleaned_data
    if d.get("existing_parent"):
        return _quick_connect_parent(request, person, form)
    if not (d.get("given") or d.get("surname")):
        return JsonResponse(
            {"ok": False, "errors": ["Give at least a first name or surname."]}, status=400
        )
    if not d.get("confirm_new"):
        duplicates = possible_duplicates(
            viewer, d.get("given", ""), d.get("surname", ""), d.get("born", "")
        )
        if duplicates:
            levels = access_levels(viewer, duplicates)
            refs = [person_ref(p, levels[p.pk]) for p in duplicates]
            return JsonResponse(
                {
                    "ok": False,
                    "duplicates": [
                        {
                            "name": r.name,
                            "life": r.life,
                            "url": r.url,
                            # Connecting needs full access to both people (see connect()).
                            "connect": f"{_connect_url(person)}?other={r.id}"
                            if r.level == Level.FULL and r.id
                            else "",
                        }
                        for r in refs
                    ],
                }
            )
    name = " ".join(x for x in (d.get("given"), d.get("surname")) if x)
    approve_now = bool(request.POST.get("approve_now")) and has_cap(
        request.user, Cap.REVIEW_GENEALOGY
    )
    try:
        # One transaction: if "approve now" fails (e.g. a third biological parent), nothing
        # is left behind half-done and the reviewer can correct and retry.
        with transaction.atomic():
            changeset = services.create_changeset(
                submitter=request.user,
                title=f"Add {name} as {d['relationship']} of {person}",
                reason=d["reason"],
                subject=person,
                changes=[{"op": Op.ADD_PERSON, "target_person": person, "payload": form.payload()}],
            )
            if approve_now:
                services.approve(
                    changeset.changes.get(),
                    request.user,
                    ops.Decision(),
                    "Approved from the family tree",
                )
        approved = approve_now
    except ops.ChangeError as exc:
        return JsonResponse({"ok": False, "errors": [str(exc)]}, status=400)
    from django.urls import reverse

    return JsonResponse(
        {
            "ok": True,
            "approved": approved,
            "message": (
                f"{name} has been added to the tree."
                if approved
                else f"Thank you! {name} is waiting for review by a family historian."
            ),
            "changeset": reverse("contributions:detail", args=[changeset.pk]),
        }
    )


def _connect_url(person):
    from django.urls import reverse

    return reverse("contributions:connect", args=[person.pk])


@require_cap(Cap.CONTRIBUTE)
def connect(request, pk):
    person, viewer = _contributable_person(request, pk)
    other = None
    if oid := request.GET.get("other") or request.POST.get("other"):
        other = Person.objects.filter(pk=oid).first() if _is_uuid(oid) else None
        if other is None or access_level(viewer, other) < Level.FULL or other.pk == person.pk:
            other = None
    # Arriving from "+ Parent" / "+ Child" / "+ Partner" says how they're connected already.
    relation = request.GET.get("relation") or request.POST.get("relation") or ""
    if relation not in CONNECT_ASKS:
        relation = ""
    form = ConnectForm(
        request.POST or None,
        initial={"other": other.pk if other else None, "relation": relation or None},
        user_is_privileged=_privileged(request, person),
    )
    if request.method == "POST" and other and form.is_valid():
        d = form.cleaned_data
        payload_ev = form.evidence_payload()
        if d["relation"] == "partner_of":
            change = {
                "op": Op.ADD_UNION,
                "payload": {
                    "partner_a": str(person.pk),
                    "partner_b": str(other.pk),
                    "kind": d["union_kind"],
                    "status": d["union_status"],
                    "married": d.get("married", ""),
                    "evidence": payload_ev,
                },
            }
            title = f"Connect {person} and {other} as partners"
        else:
            parent, child = (person, other) if d["relation"] == "parent_of" else (other, person)
            change = {
                "op": Op.ADD_PARENT_LINK,
                "payload": {
                    "parent_id": str(parent.pk),
                    "child_id": str(child.pk),
                    "kind": d["kind"],
                    "evidence": payload_ev,
                },
            }
            title = f"Connect {parent} as a parent of {child}"
        response = _submit(
            request, title=title, reason=d["reason"], changes=[change], subject=person
        )
        if response:
            return response
    results = []
    if (q := (request.GET.get("q") or "").strip()) and not other:
        for row in filtered_people(viewer, {"q": q})[:20]:
            if row.disclosure == Level.FULL and row.pk != person.pk:
                results.append(person_ref(row, Level.FULL))
    name = person_ref(person, Level.FULL).name
    return _form_page(
        request,
        person,
        form,
        "Suggest a relationship",
        f"Connect {person} with someone already in the archive.",
        other=person_ref(other, Level.FULL) if other else None,
        results=results,
        q=request.GET.get("q", ""),
        picker=True,
        relation=relation,
        picker_question=(
            CONNECT_ASKS[relation].format(name=name)
            if relation
            else f"Who should {name} be connected with?"
        ),
    )


# What the person search asks when the kind of connection is already known.
CONNECT_ASKS = {
    "child_of": "Find {name}'s parent",
    "parent_of": "Find {name}'s child",
    "partner_of": "Find {name}'s husband, wife or partner",
}


def connect_url(person_id, relation: str) -> str:
    """The connect page for someone already in the tree, with the kind of connection chosen:
    ``relation`` describes this person ("child_of" when adding their parent)."""
    return reverse("contributions:connect", args=[person_id]) + f"?relation={relation}"


@require_cap(Cap.CONTRIBUTE)
def add_name(request, pk):
    person, _ = _contributable_person(request, pk)
    form = NameForm(request.POST or None, user_is_privileged=_privileged(request, person))
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        response = _submit(
            request,
            title=f"Another name for {person}",
            reason=d["reason"],
            subject=person,
            changes=[
                {
                    "op": Op.ADD_NAME,
                    "target_person": person,
                    "payload": {
                        "name_type": d["name_type"],
                        "given": d.get("given", ""),
                        "middle": d.get("middle", ""),
                        "surname": d.get("surname", ""),
                        "evidence": form.evidence_payload(),
                    },
                }
            ],
        )
        if response:
            return response
    return _form_page(
        request,
        person,
        form,
        "Add another name",
        "Maiden and married names, nicknames, or names used in other records.",
    )


@require_cap(Cap.CONTRIBUTE)
def correct_name(request, pk, name_id=None):
    """Fix a recorded name (spelling, a missing middle name…). Without ``name_id``: the
    person's main name."""
    person, _ = _contributable_person(request, pk)
    names = person.names.all()
    name = get_object_or_404(names, pk=name_id) if name_id else names.first()
    if name is None:
        raise Http404
    form = NameCorrectionForm(
        request.POST or None, name=name, user_is_privileged=_privileged(request, person)
    )
    if request.method == "POST" and form.is_valid():
        response = _submit(
            request,
            title=f"Correction to {person}'s {name.get_name_type_display().lower()}",
            reason=form.cleaned_data["reason"],
            subject=person,
            changes=[
                {
                    "op": Op.CORRECT_NAME,
                    "target_person": person,
                    "payload": form.payload(name.pk),
                }
            ],
        )
        if response:
            return response
    return _form_page(
        request,
        person,
        form,
        f"Correct a name: {name.full()}",
        f"Fix the spelling, or add a missing part such as a middle name. This is "
        f"{person}'s {name.get_name_type_display().lower()}. The old version is kept in the "
        "history.",
    )


@require_cap(Cap.CONTRIBUTE)
def add_source(request, pk):
    person, viewer = _contributable_person(request, pk)
    privileged = _privileged(request, person)
    facts = [
        f
        for f in Fact.objects.filter(
            person=person, review_status=ReviewStatus.ACCEPTED
        ).select_related("place")
        if fact_visible(viewer, f, Level.FULL, privileged)
    ]
    form = SourceForm(
        request.POST or None, fact_choices=[(str(f.pk), ops.describe_fact(f)) for f in facts]
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        fact = next((f for f in facts if str(f.pk) == d.get("fact")), None)
        evidence = {
            "new_source": {
                "title": d["title"],
                "source_type": d["source_type"],
                "derivation": d["derivation"],
                "date": d.get("date", ""),
                "author": d.get("author", ""),
                "transcription": d.get("transcription", ""),
            },
            "detail": d.get("detail", ""),
        }
        response = _submit(
            request,
            title=f"New source for {person}: {d['title']}",
            reason=d.get("reason") or "New historical source",
            subject=person,
            changes=[
                {
                    "op": Op.ADD_SOURCE,
                    "target_person": person,
                    "target_fact": fact,
                    "payload": {"evidence": evidence},
                }
            ],
        )
        if response:
            return response
    return _form_page(
        request,
        person,
        form,
        "Add a historical source",
        "Certificates, census pages, obituaries, letters, Bible entries — "
        "anything that tells us about this person.",
    )


# --- tracking and review ----------------------------------------------------------------
@require_cap(Cap.CONTRIBUTE)
def my_contributions(request):
    changesets = ChangeSet.objects.filter(submitter=request.user).select_related("subject")
    return render(request, "contributions/mine.html", {"changesets": changesets})


@require_cap(Cap.REVIEW_GENEALOGY)
def review_queue(request):
    status = request.GET.get("status", "open")
    qs = ChangeSet.objects.exclude(status=ChangeSetStatus.DRAFT).select_related(
        "submitter", "subject", "reviewer"
    )
    if status == "open":
        qs = qs.filter(status__in=OPEN_STATUSES)
    elif status in ChangeSetStatus.values:
        qs = qs.filter(status=status)
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    return render(
        request,
        "contributions/queue.html",
        {
            "page": page,
            "status": status,
            "statuses": [("open", "Waiting for a decision")]
            + [c for c in ChangeSetStatus.choices if c[0] != ChangeSetStatus.DRAFT],
        },
    )


def _get_visible_changeset(request, pk) -> ChangeSet:
    changeset = get_object_or_404(ChangeSet, pk=pk)
    if not request.user.is_authenticated or not services.visible_to(changeset, request.user):
        raise Http404
    return changeset


@require_cap(Cap.CONTRIBUTE, Cap.REVIEW_GENEALOGY)
def detail(request, pk):
    changeset = _get_visible_changeset(request, pk)
    is_reviewer = has_cap(request.user, Cap.REVIEW_GENEALOGY)
    viewer = viewer_for(request)

    def fact_ok(fact):
        level = access_level(viewer, fact.person)
        return fact_visible(viewer, fact, level, is_privileged_for(viewer, fact.person))

    items = []
    for change in changeset.changes.select_related("target_person", "target_fact"):
        items.append(
            {
                "change": change,
                "description": ops.describe(change),
                "current": ops.current_value(change, fact_ok),
                "proposed": ops.proposed_value(change),
                "issues": ops.validate(change) if change.status == ChangeStatus.PENDING else [],
                "stale": ops.stale_reason(change) if change.status == ChangeStatus.PENDING else "",
                "evidence": change.payload.get("evidence") or {},
                "form": ReviewForm(prefix=str(change.pk)),
                "is_fact_change": change.op in (Op.CORRECT_FACT, Op.ADD_FACT),
            }
        )
    return render(
        request,
        "contributions/detail.html",
        {
            "changeset": changeset,
            "items": items,
            "is_reviewer": is_reviewer,
            "is_submitter": changeset.submitter_id == request.user.pk,
            "self_review": is_reviewer and changeset.submitter_id == request.user.pk,
        },
    )


@require_POST
@require_cap(Cap.CONTRIBUTE, Cap.REVIEW_GENEALOGY)
def act(request, pk):
    changeset = _get_visible_changeset(request, pk)
    action = request.POST.get("action", "")
    text = (request.POST.get("body") or "").strip()
    try:
        if action == "respond":
            if not text:
                raise ops.ChangeError("Write a reply first.")
            services.respond(changeset, request.user, text)
            messages.success(request, "Thanks — your reply has been sent to the reviewer.")
        elif action == "submit":
            services.submit_draft(changeset, request.user)
            messages.success(request, "Submitted for review.")
        elif action == "withdraw":
            services.withdraw(changeset, request.user)
            messages.success(request, "Withdrawn.")
        elif action == "comment":
            if text:
                services.comment(changeset, request.user, text)
        elif action == "start_review":
            services.start_review(changeset, request.user)
        elif action == "request_info":
            if not text:
                raise ops.ChangeError("Write your question first.")
            services.request_info(changeset, request.user, text)
            messages.success(request, "Your question has been sent to the contributor.")
        elif action.startswith(("approve:", "reject:", "revert:")):
            verb, change_id = action.split(":", 1)
            change = get_object_or_404(changeset.changes, pk=uuid_or_404(change_id))
            form = ReviewForm(request.POST, prefix=str(change.pk))
            form.is_valid()
            data = form.cleaned_data if form.is_valid() else {}
            note = data.get("note", "") or text
            if verb == "approve":
                services.approve(
                    change,
                    request.user,
                    ops.Decision(
                        mode=data.get("mode") or ops.ApplyMode.PREFER_NEW,
                        confidence=data.get("confidence") or "probable",
                        mark_disputed=data.get("mark_disputed", False),
                        acknowledge_stale=data.get("acknowledge_stale", False),
                    ),
                    note,
                )
                messages.success(request, "Approved and added to the archive.")
            elif verb == "reject":
                services.reject(change, request.user, note)
                messages.success(request, "Marked as not accepted.")
            else:
                services.revert(change, request.user, note)
                messages.success(request, "The earlier approval has been reversed.")
        else:
            raise ops.ChangeError("Unknown action.")
    except ops.ChangeError as exc:
        messages.error(request, str(exc))
    except PermissionDenied:
        raise
    return redirect("contributions:detail", changeset.pk)
