from django.contrib import messages
from django.contrib.auth import login, logout
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from everybranch.accounts.models import User
from everybranch.accounts.services import grant_role, revoke_role
from everybranch.core import ratelimit
from everybranch.core.ids import is_uuid, safe_next, uuid_or_404, uuids
from everybranch.genealogy.models import AccountLink, Circle, CircleMembership, Person
from everybranch.genealogy.presenters import person_ref
from everybranch.genealogy.views import filtered_people
from everybranch.policy import Cap, Role, require_cap
from everybranch.policy.people import Level, access_level, viewer_for

from . import services
from .forms import (
    AccessRequestForm,
    AdminInviteForm,
    CircleForm,
    JoinForm,
    MemberInviteForm,
    SettingsForm,
    SharedJoinForm,
    SharedLinkForm,
)
from .models import (
    AccessRequest,
    Invitation,
    LinkRequest,
    SharedLink,
    SharedLinkJoin,
    SiteSettings,
)

REQUESTS_PER_HOUR = 5
RENEWALS_PER_DAY = 3


def _client_ip(request) -> str:
    from everybranch.core.ids import client_ip

    return client_ip(request)


# --- public ------------------------------------------------------------------------------------
def request_access(request):
    if request.user.is_authenticated:
        return redirect("home:dashboard")
    form = AccessRequestForm(request.POST or None)
    if request.method == "POST":
        if ratelimit.hit(f"access-request:{_client_ip(request)}", REQUESTS_PER_HOUR, 60 * 60):
            messages.error(request, "Too many requests from this connection. Please try later.")
            return render(request, "membership/request_access.html", {"form": form}, status=429)
        if form.is_valid():
            if not form.cleaned_data.get("website"):  # honeypot left empty by humans
                d = form.cleaned_data
                services.submit_access_request(
                    name=d["name"],
                    email=d["email"],
                    connection=d["connection"],
                    known_relatives=d["known_relatives"],
                    other=d["other"],
                )
            return redirect("membership:request_received")
    return render(request, "membership/request_access.html", {"form": form})


def request_received(request):
    return render(request, "membership/request_received.html")


def join(request, token):
    invitation = services.find_invitation(token)
    if invitation is None:
        return render(request, "membership/join_invalid.html", status=410)
    form = JoinForm(
        request.POST or None,
        email_known=bool(invitation.email),
        initial={"display_name": invitation.name},
    )
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            user = services.accept_invitation(
                token,
                display_name=d["display_name"],
                email=d.get("email", ""),
                password=d["password1"],
            )
        except services.MembershipError as exc:
            form.add_error(None, str(exc))
        else:
            if user.status == User.Status.ACTIVE:
                login(request, user, backend="everybranch.accounts.backends.EmailBackend")
                messages.success(request, f"Welcome to EveryBranch, {user.first_name}!")
                return redirect("home:dashboard")
            return render(request, "membership/join_pending.html", {"invitation": invitation})
    needs_approval = (
        invitation.kind == Invitation.Kind.MEMBER
        and SiteSettings.load().member_invites_need_approval
    )
    return render(
        request,
        "membership/join.html",
        {"form": form, "invitation": invitation, "needs_approval": needs_approval},
    )


SHARED_JOINS_PER_HOUR = 5


def join_shared(request, token):
    """Joining through a shared (group) link: they tell us who they are, then confirm their
    email before any account exists."""
    if request.user.is_authenticated:
        return redirect("home:dashboard")
    link = services.find_shared_link(token)
    if link is None:
        return render(request, "membership/join_invalid.html", status=410)
    form = SharedJoinForm(request.POST or None)
    if request.method == "POST":
        if ratelimit.hit(f"shared-join:{_client_ip(request)}", SHARED_JOINS_PER_HOUR, 60 * 60):
            messages.error(request, "Too many attempts from this connection. Please try later.")
            return render(
                request, "membership/join_shared.html", {"form": form, "link": link}, status=429
            )
        if form.is_valid():
            d = form.cleaned_data
            if d.get("website"):  # honeypot: only bots fill it; pretend it worked
                return render(request, "membership/join_check_email.html", {"email": d["email"]})
            try:
                services.request_shared_join(
                    token,
                    display_name=d["display_name"],
                    email=d["email"],
                    relationship=d["relationship"],
                    password=d["password1"],
                )
            except services.MembershipError as exc:
                form.add_error(None, str(exc))
            else:
                return render(request, "membership/join_check_email.html", {"email": d["email"]})
    return render(request, "membership/join_shared.html", {"form": form, "link": link})


def join_confirm(request, token):
    """The link in the confirmation email. Opening it shows a button (so email scanners that
    follow links don't create accounts); pressing it creates the account."""
    join = services.find_shared_join(token)
    if join is None:
        return render(request, "membership/join_invalid.html", status=410)
    if request.method == "POST":
        try:
            user = services.confirm_shared_join(token)
        except services.MembershipError as exc:
            messages.error(request, str(exc))
            return render(request, "membership/join_invalid.html", status=410)
        if user.status == User.Status.ACTIVE:
            if request.user.is_authenticated:
                logout(request)
            login(request, user, backend="everybranch.accounts.backends.EmailBackend")
            messages.success(request, f"Welcome to EveryBranch, {user.first_name}!")
            return redirect("home:dashboard")
        return render(request, "membership/join_pending.html", {"sharer": join.link.created_by})
    return render(request, "membership/join_confirm.html", {"join": join})


# --- members inviting relatives -------------------------------------------------------------------
def invitable_person(request, person_id) -> Person | None:
    """A living adult the member can see, with no account yet: they can be invited by name from
    their life page. Anything else (unknown, hidden, a child, already linked) is ignored."""
    if not is_uuid(person_id):
        return None
    person = Person.objects.filter(pk=person_id, merged_into__isnull=True).first()
    if (
        person is None
        or not person.can_be_invited
        or access_level(viewer_for(request), person) < Level.BASIC
    ):
        return None
    return person


@require_cap(Cap.VIEW_ARCHIVE)  # inviting is open to every member
def invite(request):
    person = invitable_person(request, request.POST.get("person") or request.GET.get("person"))
    initial = {}
    if person is not None:
        initial["name"] = person_ref(person, access_level(viewer_for(request), person)).name
    form = MemberInviteForm(request.POST or None, user=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            inv, token = services.create_invitation(
                inviter=request.user,
                name=d["name"],
                email=d["email"],
                relationship=d["relationship"],
                circles=list(d["circles"]),
                person=person,
            )
        except services.MembershipError as exc:
            form.add_error(None, str(exc))
        else:
            # The raw link exists only in this response; we store just its hash.
            return render(
                request,
                "membership/invite_created.html",
                {
                    "invitation": inv,
                    "link": services.join_link(token),
                    "message_text": services.invitation_text(inv, services.join_link(token)),
                },
            )
    return _invite_page(request, form=form, person=person)


def _invite_page(request, *, form=None, shared_form=None, person=None, status=200):
    conf = SiteSettings.load()
    return render(
        request,
        "membership/invite.html",
        {
            "form": form or MemberInviteForm(user=request.user),
            "shared_form": shared_form or SharedLinkForm(),
            "invitations": Invitation.objects.filter(invited_by=request.user),
            "shared_links": SharedLink.objects.filter(created_by=request.user).prefetch_related(
                "joins"
            )[:20],
            "settings": conf,
            "person": person,
        },
        status=status,
    )


@require_POST
@require_cap(Cap.VIEW_ARCHIVE)
def share_link(request):
    form = SharedLinkForm(request.POST)
    if form.is_valid():
        try:
            link, token = services.create_shared_link(
                request.user,
                duration=form.cleaned_data["duration"],
                max_uses=form.cleaned_data["max_uses"],
            )
        except services.MembershipError as exc:
            form.add_error(None, str(exc))
        else:
            url = services.shared_link_url(token)
            # The raw link exists only in this response; we store just its hash.
            return render(
                request,
                "membership/shared_link_created.html",
                {"link": link, "url": url, "message_text": services.shared_link_text(link, url)},
            )
    return _invite_page(request, shared_form=form, status=400)


@require_POST
@require_cap(Cap.VIEW_ARCHIVE)
def shared_link_cancel(request, pk):
    link = get_object_or_404(SharedLink, pk=pk)
    try:
        services.revoke_shared_link(link, request.user)
        messages.success(request, "Link cancelled; it no longer works.")
    except services.MembershipError as exc:
        messages.error(request, str(exc))
    if request.POST.get("next") == "admin":
        return redirect("membership:admin_invitations")
    return redirect("membership:invite")


@require_POST
@require_cap(Cap.VIEW_ARCHIVE)
def invitation_action(request, pk, action):
    inv = get_object_or_404(Invitation, pk=pk)
    try:
        if action == "revoke":
            services.revoke_invitation(inv, request.user)
            messages.success(request, "Invitation cancelled; the link no longer works.")
        elif action == "renew":
            # Each renewal emails the invitee: a few a day is plenty.
            if ratelimit.hit(f"invite-renew:{inv.pk}", RENEWALS_PER_DAY, 60 * 60 * 24):
                messages.error(request, "This invitation was renewed recently. Try again tomorrow.")
                return redirect("membership:invite")
            token = services.resend_invitation(inv, request.user)
            return render(
                request,
                "membership/invite_created.html",
                {
                    "invitation": inv,
                    "link": services.join_link(token),
                    "renewed": True,
                    "message_text": services.invitation_text(inv, services.join_link(token)),
                },
            )
        else:
            raise Http404
    except services.MembershipError as exc:
        messages.error(request, str(exc))
    if request.POST.get("next") == "admin":
        return redirect("membership:admin_invitations")
    return redirect("membership:invite")


@require_POST
@require_cap(Cap.VIEW_ARCHIVE)
def this_is_me(request, person_id):
    person = get_object_or_404(Person, pk=person_id)
    if access_level(viewer_for(request), person) < Level.BASIC:
        raise Http404
    try:
        services.request_link(request.user, person, request.POST.get("note", ""))
        messages.success(request, "Thanks! An administrator will confirm it.")
    except services.MembershipError as exc:
        messages.error(request, str(exc))
    return redirect("genealogy:person", person.pk)


# --- administration -----------------------------------------------------------------------------
@require_cap(Cap.MANAGE_MEMBERS)
def admin_requests(request):
    status = request.GET.get("status", "open")
    qs = AccessRequest.objects.all()
    if status == "open":
        qs = qs.filter(status__in=[AccessRequest.Status.PENDING, AccessRequest.Status.NEEDS_INFO])
    elif status in AccessRequest.Status.values:
        qs = qs.filter(status=status)
    return render(
        request,
        "membership/admin_requests.html",
        {
            "requests": qs,
            "status": status,
            "statuses": [("open", "Waiting")] + list(AccessRequest.Status.choices),
            "pending_accounts": User.objects.filter(status=User.Status.PENDING),
            "link_requests": LinkRequest.objects.filter(
                status=LinkRequest.Status.PENDING
            ).select_related("user", "person"),
        },
    )


@require_cap(Cap.MANAGE_MEMBERS)
def admin_request_detail(request, pk):
    req = get_object_or_404(AccessRequest, pk=pk)
    viewer = viewer_for(request)
    posted = request.method == "POST"
    action = request.POST.get("action") if posted else None
    choosing = posted and action not in ("approve", "decline", "ask")
    if posted and not choosing:
        try:
            if action == "approve":
                roles = [r for r in request.POST.getlist("roles") if r in Role.values]
                roles = roles or [Role.MEMBER]
                circles = Circle.objects.filter(pk__in=uuids(request.POST.getlist("circles")))
                person = None
                if (pid := request.POST.get("person")) and is_uuid(pid):
                    person = Person.objects.filter(pk=pid).first()
                services.approve_request(
                    req, request.user, roles=roles, circles=list(circles), person=person
                )
                messages.success(request, f"Approved. An invitation was emailed to {req.email}.")
            elif action == "decline":
                services.decline_request(req, request.user, request.POST.get("note", ""))
                messages.success(request, "Declined.")
            elif action == "ask":
                services.ask_requester(req, request.user, request.POST.get("note", ""))
                messages.success(request, "Your question was emailed.")
        except services.MembershipError as exc:
            messages.error(request, str(exc))
        return redirect("membership:admin_request", req.pk)
    # Choosing someone ("Find", "This is them", "Not them") re-shows the form, keeping the
    # roles and circles already ticked.
    chosen = None
    if choosing:
        pid = request.POST.get("choose_person") or (
            "" if action == "clear_person" else request.POST.get("person")
        )
        if pid and is_uuid(pid):
            person = Person.objects.filter(pk=pid).first()
            if person and access_level(viewer, person) >= Level.BASIC:
                chosen = person_ref(person, access_level(viewer, person))
    matches = []
    q = (request.POST.get("find") or "").strip() if choosing else ""
    if q:
        rows = filtered_people(viewer, {"q": q})[:10]
        matches = [person_ref(p, Level(p.disclosure)) for p in rows]
    return render(
        request,
        "membership/admin_request_detail.html",
        {
            "req": req,
            "roles": Role.choices,
            "circles": Circle.objects.all(),
            "matches": matches,
            "find": q,
            "chosen_person": chosen,
            "chosen_roles": request.POST.getlist("roles") if choosing else [Role.MEMBER],
            "chosen_circles": request.POST.getlist("circles") if choosing else [],
        },
    )


@require_cap(Cap.MANAGE_MEMBERS)
def admin_invitations(request):
    form = AdminInviteForm(request.POST or None)
    created = None
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            inv, token = services.create_invitation(
                inviter=request.user,
                name=d["name"],
                email=d["email"],
                roles=d["roles"],
                circles=list(d["circles"]),
            )
            created = {"invitation": inv, "link": services.join_link(token)}
            form = AdminInviteForm()
        except services.MembershipError as exc:
            form.add_error(None, str(exc))
    return render(
        request,
        "membership/admin_invitations.html",
        {
            "form": form,
            "created": created,
            "invitations": Invitation.objects.select_related("invited_by", "accepted_by")[:200],
            "shared_links": SharedLink.objects.select_related(
                "created_by", "revoked_by"
            ).prefetch_related("joins")[:100],
        },
    )


@require_cap(Cap.MANAGE_MEMBERS)
def admin_members(request):
    q = (request.GET.get("q") or "").strip()
    users = User.objects.prefetch_related("roles").order_by("display_name")
    if q:
        users = users.filter(display_name__icontains=q) | users.filter(email__icontains=q)
    return render(request, "membership/admin_members.html", {"users": users, "q": q})


@require_cap(Cap.MANAGE_MEMBERS)
def admin_member_detail(request, pk):
    member = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action.startswith("grant:"):
                if action.split(":", 1)[1] not in Role.values:
                    raise services.MembershipError("Unknown role.")
                grant_role(
                    member,
                    action.split(":", 1)[1],
                    actor=request.user,
                    reason=request.POST.get("reason", ""),
                )
            elif action.startswith("revoke:"):
                role = action.split(":", 1)[1]
                if member.pk == request.user.pk and role == Role.ADMIN:
                    raise services.MembershipError("You can't remove your own administrator role.")
                revoke_role(member, role, actor=request.user, reason=request.POST.get("reason", ""))
            elif action in ("suspend", "restore", "deactivate"):
                status = {
                    "suspend": User.Status.SUSPENDED,
                    "restore": User.Status.ACTIVE,
                    "deactivate": User.Status.DEACTIVATED,
                }[action]
                services.change_status(member, status, request.user, request.POST.get("reason", ""))
            elif action == "approve":
                services.approve_account(member, request.user)
            elif action == "username":
                services.reassign_username(member, request.POST.get("username", ""), request.user)
            elif action == "unlink":
                services.unlink_account(member, request.user, request.POST.get("reason", ""))
            elif action.startswith("circle:"):
                parts = action.split(":")
                if len(parts) != 3 or parts[2] not in ("member", "steward", "remove"):
                    raise services.MembershipError("Unknown circle action.")
                _, circle_id, op = parts
                circle = get_object_or_404(Circle, pk=uuid_or_404(circle_id))
                services.set_circle_membership(
                    circle,
                    member,
                    request.user,
                    member=op != "remove",
                    steward={"steward": True, "member": False}.get(op),
                )
            messages.success(request, "Saved.")
        except (services.MembershipError, ValidationError) as exc:
            messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
        return redirect("membership:admin_member", member.pk)
    held = set(member.roles.values_list("role", flat=True))
    memberships = {m.circle_id: m for m in member.circle_memberships.all()}
    link = AccountLink.objects.filter(user=member).select_related("person").first()
    return render(
        request,
        "membership/admin_member_detail.html",
        {
            "member": member,
            "roles": [(value, label, value in held) for value, label in Role.choices],
            "circles": [(c, memberships.get(c.pk)) for c in Circle.objects.all()],
            "link": link,
            "joined_via": SharedLinkJoin.objects.filter(user=member)
            .select_related("link__created_by")
            .first(),
            "invited_by": Invitation.objects.filter(accepted_by=member)
            .values_list("invited_by__display_name", flat=True)
            .first(),
            "statuses": User.Status,
        },
    )


@require_POST
@require_cap(Cap.MANAGE_MEMBERS)
def admin_link_decision(request, pk):
    req = get_object_or_404(LinkRequest, pk=pk)
    try:
        services.decide_link(req, request.user, request.POST.get("approve") == "1")
    except services.MembershipError as exc:
        messages.error(request, str(exc))
    return redirect("membership:admin_requests")


@require_POST
@require_cap(Cap.CONTRIBUTE)
def approve_pending(request, pk):
    """Administrators, or stewards of a circle the new member joined, approve accounts."""
    member = get_object_or_404(User, pk=pk, status=User.Status.PENDING)
    services.approve_account(member, request.user)
    messages.success(request, f"{member.display_name} can now sign in.")
    return redirect(safe_next(request, reverse("membership:circles")))


@require_cap(Cap.CONTRIBUTE)
def circles(request):
    """Circles the user stewards (or all, for administrators)."""
    from everybranch.policy import has_cap

    is_admin = has_cap(request.user, Cap.MANAGE_MEMBERS)
    qs = (
        Circle.objects.all()
        if is_admin
        else Circle.objects.filter(memberships__user=request.user, memberships__is_steward=True)
    )
    if not qs.exists() and not is_admin:
        raise PermissionDenied
    rows = []
    for circle in qs:
        members = CircleMembership.objects.filter(circle=circle).select_related("user")
        pending = User.objects.filter(status=User.Status.PENDING, circle_memberships__circle=circle)
        rows.append(
            {
                "circle": circle,
                "members": members,
                "pending": pending,
                "covered": circle.coverage.count(),
            }
        )
    return render(request, "membership/circles.html", {"rows": rows, "is_admin": is_admin})


@require_cap(Cap.MANAGE_MEMBERS)
def circle_edit(request, pk=None):
    """One form: "Find", "Add" and "Remove" re-show the page keeping what was typed; only
    "Save circle" saves."""
    circle = get_object_or_404(Circle, pk=pk) if pk else Circle()
    posted = request.method == "POST"
    saving = posted and request.POST.get("action") == "save"
    form = CircleForm(request.POST if posted else None, instance=circle)
    if posted:
        anchors = list(Person.objects.filter(pk__in=uuids(request.POST.getlist("anchors"))))
        if (add := request.POST.get("add_anchor")) and is_uuid(add):
            person = Person.objects.filter(pk=add).first()
            if person and person not in anchors:
                anchors.append(person)
        if remove := request.POST.get("remove_anchor"):
            anchors = [a for a in anchors if str(a.pk) != remove]
    else:
        anchors = list(circle.anchors.all()) if pk else []
    if saving and form.is_valid():
        services.save_circle(form.save(commit=False), request.user, anchors)
        messages.success(request, "Circle saved; coverage updated.")
        return redirect("membership:circles")
    if posted and not saving:
        form.errors.clear()  # still choosing people: don't nag about unfinished fields
    matches = []
    q = (request.POST.get("find") or "").strip() if posted else ""
    if q:
        rows = filtered_people(viewer_for(request), {"q": q})[:10]
        matches = [person_ref(p, Level(p.disclosure)) for p in rows]
    return render(
        request,
        "membership/circle_edit.html",
        {
            "form": form,
            "circle": circle,
            "editing": pk is not None,
            "anchors": [person_ref(a, Level.FULL) for a in anchors],
            "matches": matches,
            "find": q,
        },
    )


@require_cap(Cap.MANAGE_SETTINGS)
def settings_view(request):
    form = SettingsForm(request.POST or None, instance=SiteSettings.load())
    if request.method == "POST" and form.is_valid():
        form.save()
        from everybranch.audit.models import Category
        from everybranch.audit.services import record

        record(
            actor=request.user,
            category=Category.SYSTEM,
            action="settings.changed",
            entity=form.instance,
            summary=f"{request.user.display_name} changed settings",
            after=form.cleaned_data,
        )
        messages.success(request, "Settings saved.")
        return redirect("membership:settings")
    return render(request, "membership/settings.html", {"form": form})
