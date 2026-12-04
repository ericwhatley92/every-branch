"""Membership use-cases. Permission checks happen here, on the server, for every action."""

from __future__ import annotations

import re

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from everybranch.accounts.models import User
from everybranch.accounts.services import create_user, grant_role, set_status
from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.genealogy.models import AccountLink, Circle, CircleMembership, Person
from everybranch.genealogy.services import recompute_coverage
from everybranch.policy import Cap, Role, has_cap

from .models import (
    AccessRequest,
    Invitation,
    LinkRequest,
    SharedLink,
    SharedLinkJoin,
    SiteSettings,
    hash_token,
)


class MembershipError(Exception):
    pass


def _audit(actor, action, entity, summary, **extra):
    record(
        actor=actor,
        category=Category.ACCOUNT,
        action=action,
        entity=entity,
        summary=summary,
        **extra,
    )


def _send(subject, body, to):
    if to:
        transaction.on_commit(lambda: send_mail(subject, body, None, [to]))


def _require_admin(user):
    if not has_cap(user, Cap.MANAGE_MEMBERS):
        raise PermissionDenied("Only administrators can do this.")


def site_url(path: str) -> str:
    return settings.SITE_URL.rstrip("/") + path


# --- access requests -------------------------------------------------------------------------
@transaction.atomic
def submit_access_request(
    *, name, email, connection, known_relatives="", other=""
) -> AccessRequest:
    email = email.strip().lower()
    existing = AccessRequest.objects.filter(
        email=email, status__in=[AccessRequest.Status.PENDING, AccessRequest.Status.NEEDS_INFO]
    ).first()
    if existing:
        return existing  # don't create duplicates (or reveal that one exists)
    req = AccessRequest.objects.create(
        name=name, email=email, connection=connection, known_relatives=known_relatives, other=other
    )
    _audit(None, "access.requested", req, f"{name} asked to join")
    _send(
        "We received your request to join EveryBranch",
        # No text from the form goes into this email: anyone can submit the form, and putting
        # their words in a message from our domain would let them send spam through us.
        "Hello,\n\nThank you for asking to join our family archive. A family "
        "administrator will read your note and be in touch.\n\nEveryBranch\n",
        email,
    )
    return req


@transaction.atomic
def approve_request(
    req: AccessRequest, admin, *, roles=(Role.MEMBER,), circles=(), person=None
) -> tuple[Invitation, str]:
    _require_admin(admin)
    req = _open_request(req)
    if User.objects.filter(email=req.email).exists():
        raise MembershipError("Someone with that email address already has an account.")
    invitation, token = create_invitation(
        inviter=admin,
        name=req.name,
        email=req.email,
        roles=roles,
        circles=circles,
        person=person,
        access_request=req,
    )
    req.status = AccessRequest.Status.APPROVED
    req.decided_by = admin
    req.decided_at = timezone.now()
    req.save()
    _audit(admin, "access.approved", req, f"{admin.display_name} approved {req.name}'s request")
    return invitation, token


def _open_request(req: AccessRequest) -> AccessRequest:
    """The request as it is now, locked; refuses one that was already approved or declined
    (e.g. two administrators acting at once, or a double click)."""
    req = AccessRequest.objects.select_for_update().get(pk=req.pk)
    if req.status in (AccessRequest.Status.APPROVED, AccessRequest.Status.DECLINED):
        raise MembershipError("This request has already been decided.")
    return req


@transaction.atomic
def decline_request(req: AccessRequest, admin, note: str = "") -> None:
    _require_admin(admin)
    req = _open_request(req)
    req.status = AccessRequest.Status.DECLINED
    req.admin_notes = note
    req.decided_by = admin
    req.decided_at = timezone.now()
    req.save()
    _audit(
        admin,
        "access.declined",
        req,
        f"{admin.display_name} declined {req.name}'s request",
        reason=note,
    )
    _send(
        "Your request to join EveryBranch",
        f"Hello {req.name},\n\nThank you for your interest in our family archive. We aren't "
        "able to offer access at the moment. If you think we've made a mistake, please contact "
        "a member of the family you know.\n\nEveryBranch\n",
        req.email,
    )


@transaction.atomic
def ask_requester(req: AccessRequest, admin, question: str) -> None:
    _require_admin(admin)
    req = _open_request(req)
    req.status = AccessRequest.Status.NEEDS_INFO
    req.admin_notes = (req.admin_notes + "\n\n" if req.admin_notes else "") + f"Asked: {question}"
    req.save()
    _audit(
        admin,
        "access.info_requested",
        req,
        f"{admin.display_name} asked {req.name} for more information",
        reason=question,
    )
    _send(
        "A question about your EveryBranch request",
        f"Hello {req.name},\n\n{question}\n\nPlease reply to the family member who suggested "
        "EveryBranch to you, or submit a new request with more detail:\n"
        f"{site_url(reverse('membership:request_access'))}\n\nEveryBranch\n",
        req.email,
    )


# --- invitations -------------------------------------------------------------------------------
def invitation_text(inv: Invitation, link: str) -> str:
    """The ready-to-paste message (ADR-0005). Editable by the inviter before sharing."""
    inviter = inv.invited_by.display_name
    family = SiteSettings.load().family_name
    days = max((inv.expires_at - timezone.now()).days, 1)
    return (
        f"Hi {inv.name.split()[0] if inv.name else 'there'}! {inviter} has invited you to join "
        f"EveryBranch, {family}'s private family archive.\n\n"
        "EveryBranch is where our family keeps its history together: the family tree, old "
        "photographs, stories, recipes, and the records behind them. Everyone adds a page, and "
        "nothing private is shared publicly.\n\n"
        "Join us, take a look around, and add what you remember:\n"
        f"{link}\n\n"
        f"This link is just for you and works once, for the next {days} days."
    )


def join_link(token: str) -> str:
    return site_url(reverse("membership:join", args=[token]))


@transaction.atomic
def create_invitation(
    *,
    inviter,
    name,
    email="",
    roles=(Role.MEMBER,),
    circles=(),
    person=None,
    relationship="",
    access_request=None,
    message="",
) -> tuple[Invitation, str]:
    is_admin = has_cap(inviter, Cap.MANAGE_MEMBERS)
    if not is_admin and not has_cap(inviter, Cap.VIEW_ARCHIVE):  # any member may invite
        raise PermissionDenied
    conf = SiteSettings.load()
    email = (email or "").strip().lower()
    if email and User.objects.filter(email=email).exists():
        raise MembershipError("Someone with that email address already has an account.")
    if not is_admin:
        open_count = Invitation.objects.filter(
            invited_by=inviter, status=Invitation.Status.ACTIVE, expires_at__gt=timezone.now()
        ).count()
        if open_count >= conf.max_open_member_invites:
            raise MembershipError(
                f"You already have {open_count} invitations waiting. Cancel "
                "one or wait for them to be used."
            )
        roles = (Role.MEMBER,)  # members can't hand out other roles
        mine = set(inviter.circle_memberships.values_list("circle_id", flat=True))
        circles = [c for c in circles if c.pk in mine]
    inv = Invitation(
        kind=Invitation.Kind.ADMIN if is_admin else Invitation.Kind.MEMBER,
        name=name,
        email=email,
        relationship=relationship,
        invited_by=inviter,
        access_request=access_request,
        roles=list(roles),
        person=person,
        message=message,
    )
    token = inv.set_token(conf.invitation_days)
    inv.save()
    inv.circles.set(circles)
    _audit(inviter, "invitation.created", inv, f"{inviter.display_name} invited {name}")
    if email:
        send_invitation_email(inv, token)
    return inv, token


def send_invitation_email(inv: Invitation, token: str) -> None:
    inv.sent_count += 1
    inv.save(update_fields=["sent_count"])
    _send(
        f"{inv.invited_by.display_name} invited you to EveryBranch",
        invitation_text(inv, join_link(token)) + "\n\nEveryBranch\n",
        inv.email,
    )


@transaction.atomic
def resend_invitation(inv: Invitation, actor) -> str:
    if not (has_cap(actor, Cap.MANAGE_MEMBERS) or inv.invited_by_id == actor.pk):
        raise PermissionDenied
    if inv.status != Invitation.Status.ACTIVE:
        raise MembershipError("Only waiting invitations can be sent again.")
    token = inv.set_token(SiteSettings.load().invitation_days)  # old link stops working
    inv.save(update_fields=["token_hash", "expires_at"])
    if inv.email:
        send_invitation_email(inv, token)
    _audit(
        actor,
        "invitation.resent",
        inv,
        f"{actor.display_name} renewed the invitation for {inv.name}",
    )
    return token


@transaction.atomic
def revoke_invitation(inv: Invitation, actor) -> None:
    if not (has_cap(actor, Cap.MANAGE_MEMBERS) or inv.invited_by_id == actor.pk):
        raise PermissionDenied
    if inv.status != Invitation.Status.ACTIVE:
        raise MembershipError("This invitation is no longer active.")
    inv.status = Invitation.Status.REVOKED
    inv.save(update_fields=["status"])
    _audit(
        actor,
        "invitation.revoked",
        inv,
        f"{actor.display_name} cancelled the invitation for {inv.name}",
    )


def find_invitation(token: str) -> Invitation | None:
    """A usable invitation for this token, or None (wrong, used, expired or cancelled)."""
    inv = Invitation.objects.filter(token_hash=hash_token(token or "")).first()
    return inv if inv and inv.is_usable else None


@transaction.atomic
def accept_invitation(token: str, *, display_name: str, email: str, password: str) -> User:
    inv = Invitation.objects.select_for_update().filter(token_hash=hash_token(token)).first()
    if inv is None or not inv.is_usable:
        raise MembershipError("This invitation link is no longer valid.")
    email = (inv.email or email or "").strip().lower()
    if not email:
        raise MembershipError("Please give an email address — you'll use it to sign in.")
    if User.objects.filter(email=email).exists():
        raise MembershipError("Someone with that email address already has an account.")
    needs_approval = (
        inv.kind == Invitation.Kind.MEMBER and SiteSettings.load().member_invites_need_approval
    )
    user = create_user(
        email=email,
        display_name=display_name,
        password=password,
        actor=None,
        reason=f"Accepted an invitation from {inv.invited_by}",
    )
    for role in inv.roles or [Role.MEMBER]:
        grant_role(user, role, actor=inv.invited_by, reason="Granted by invitation")
    for circle in inv.circles.all():
        CircleMembership.objects.get_or_create(circle=circle, user=user)
    if inv.person and not AccountLink.objects.filter(person=inv.person).exists():
        if inv.kind == Invitation.Kind.ADMIN:
            AccountLink.objects.create(user=user, person=inv.person, approved_by=inv.invited_by)
        else:
            # Being linked to a life page widens what an account sees, so a member's
            # invitation only asks for it; an administrator confirms, as with "This is me".
            request_link(user, inv.person, f"Invited by {inv.invited_by.display_name}")
    if needs_approval:
        set_status(
            user,
            User.Status.PENDING,
            actor=None,
            reason=f"Invited by member {inv.invited_by}; awaiting approval",
        )
    inv.status = Invitation.Status.ACCEPTED
    inv.accepted_by = user
    inv.accepted_at = timezone.now()
    inv.save()
    _audit(
        None,
        "invitation.accepted",
        inv,
        f"{display_name} accepted an invitation from {inv.invited_by.display_name}",
    )
    return user


def can_approve_account(actor, user) -> bool:
    if has_cap(actor, Cap.MANAGE_MEMBERS):
        return True
    stewarded = set(
        actor.circle_memberships.filter(is_steward=True).values_list("circle_id", flat=True)
    )
    return bool(stewarded & set(user.circle_memberships.values_list("circle_id", flat=True)))


@transaction.atomic
def approve_account(user: User, actor) -> None:
    if user.status != User.Status.PENDING:
        raise MembershipError("This account isn't waiting for approval.")
    if not can_approve_account(actor, user):
        raise PermissionDenied
    set_status(user, User.Status.ACTIVE, actor=actor, reason="New member approved")
    _send(
        "Welcome to EveryBranch",
        f"Hello {user.first_name},\n\nYour account has been approved. You can sign in here:\n"
        f"{site_url(reverse('accounts:sign_in'))}\n\nEveryBranch\n",
        user.email,
    )


# --- members, roles, usernames ----------------------------------------------------------------
USERNAME_RE = re.compile(r"^[a-z0-9]+(\.[a-z0-9]+)*$")


@transaction.atomic
def reassign_username(user: User, new: str, admin) -> None:
    _require_admin(admin)
    new = new.strip().lower()
    limit = User._meta.get_field("username").max_length
    if len(new) > limit:
        raise ValidationError(f"Usernames can be at most {limit} characters.")
    if not USERNAME_RE.match(new):
        raise ValidationError("Use lower-case letters and numbers separated by dots.")
    if User.objects.filter(username=new).exclude(pk=user.pk).exists():
        raise ValidationError("That username is taken.")
    old = user.username
    user.username = new
    user.save(update_fields=["username"])
    _audit(
        admin,
        "account.username_changed",
        user,
        f"{admin.display_name} changed a username",
        before={"username": old},
        after={"username": new},
    )


@transaction.atomic
def change_status(user: User, status: str, admin, reason: str = "") -> None:
    _require_admin(admin)
    if user.pk == admin.pk and status != User.Status.ACTIVE:
        raise MembershipError("You can't suspend your own account.")
    set_status(user, status, actor=admin, reason=reason)


# --- account ↔ person links --------------------------------------------------------------------
@transaction.atomic
def request_link(user: User, person: Person, note: str = "") -> LinkRequest:
    if AccountLink.objects.filter(user=user).exists():
        raise MembershipError("Your account is already linked to a life page.")
    if AccountLink.objects.filter(person=person).exists():
        raise MembershipError("That life page is already linked to an account.")
    req, _ = LinkRequest.objects.get_or_create(
        user=user, person=person, status=LinkRequest.Status.PENDING, defaults={"note": note}
    )
    _audit(user, "account.link_requested", req, f"{user.display_name} said they are {person}")
    return req


@transaction.atomic
def unlink_account(member, admin, reason: str = "") -> None:
    """Remove "this account is this person". It changes what the member may see, so it's
    audited like any other access change."""
    _require_admin(admin)
    link = AccountLink.objects.filter(user=member).select_related("person").first()
    if link is None:
        raise MembershipError("This account isn't linked to anyone in the tree.")
    person = link.person
    link.delete()
    _audit(
        admin,
        "account.link_removed",
        member,
        f"{admin.display_name} unlinked {member.display_name} from {person}",
        before={"person": str(person.pk)},
        reason=reason,
    )


@transaction.atomic
def decide_link(req: LinkRequest, admin, approve: bool) -> None:
    _require_admin(admin)
    if req.status != LinkRequest.Status.PENDING:
        raise MembershipError("Already decided.")
    if approve:
        if (
            AccountLink.objects.filter(person=req.person).exists()
            or AccountLink.objects.filter(user=req.user).exists()
        ):
            raise MembershipError("One of them is already linked.")
        AccountLink.objects.create(user=req.user, person=req.person, approved_by=admin)
    req.status = LinkRequest.Status.APPROVED if approve else LinkRequest.Status.DECLINED
    req.decided_by = admin
    req.save()
    _audit(
        admin,
        "account.link_" + ("approved" if approve else "declined"),
        req,
        f"{admin.display_name} {'confirmed' if approve else 'declined'} that "
        f"{req.user.display_name} is {req.person}",
    )


# --- circles -----------------------------------------------------------------------------------
def can_manage_circle(actor, circle: Circle) -> bool:
    return (
        has_cap(actor, Cap.MANAGE_MEMBERS)
        or CircleMembership.objects.filter(circle=circle, user=actor, is_steward=True).exists()
    )


@transaction.atomic
def set_circle_membership(
    circle: Circle, user: User, actor, *, member: bool, steward: bool | None = None
) -> None:
    if not can_manage_circle(actor, circle):
        raise PermissionDenied
    if steward is not None and not has_cap(actor, Cap.MANAGE_MEMBERS):
        raise PermissionDenied("Only administrators appoint stewards.")
    if member:
        membership, _ = CircleMembership.objects.get_or_create(circle=circle, user=user)
        if steward is not None:
            membership.is_steward = steward
            membership.save(update_fields=["is_steward"])
        action = "circle.member_added"
    else:
        CircleMembership.objects.filter(circle=circle, user=user).delete()
        action = "circle.member_removed"
    _audit(
        actor,
        action,
        circle,
        f"{actor.display_name} updated {user.display_name}'s membership of {circle.name}",
    )


@transaction.atomic
def save_circle(circle: Circle, actor, anchors) -> None:
    _require_admin(actor)
    circle.save()
    circle.anchors.set(anchors)
    recompute_coverage([circle])
    _audit(
        actor,
        "circle.saved",
        circle,
        f"{actor.display_name} updated the {circle.name} circle",
        after={"anchors": [str(a) for a in anchors], "covers_everyone": circle.covers_everyone},
    )


# --- shared (group) invitation links ------------------------------------------------------------
MAX_ACTIVE_SHARED_LINKS = 3
MAX_SHARED_LINK_USES = 50


def _duration_words(link: SharedLink) -> str:
    hours = round((link.expires_at - link.created_at).total_seconds() / 3600)
    if hours < 24:
        return "1 hour" if hours <= 1 else f"{hours} hours"
    days = round(hours / 24)
    return "24 hours" if days == 1 else f"{days} days"


def shared_link_url(token: str) -> str:
    return site_url(reverse("membership:join_shared", args=[token]))


def shared_link_text(link: SharedLink, url: str) -> str:
    """The ready-to-paste message for a family chat. Editable before sharing."""
    family = SiteSettings.load().family_name
    return (
        f"Hi everyone! I've set up a link so you can join EveryBranch, {family}'s private "
        "family archive.\n\n"
        "It's where our family keeps its history together: the family tree, old photographs, "
        "stories, recipes, and the records behind them. Everyone adds a page, and nothing "
        "private is shared publicly.\n\n"
        f"Open this link, tell us who you are, and confirm your email:\n{url}\n\n"
        f"The link works for the next {_duration_words(link)}. Please don't share it beyond "
        f"the family.\n\n{link.created_by.display_name}"
    )


def active_shared_links(user):
    return SharedLink.objects.filter(
        created_by=user, revoked_at__isnull=True, expires_at__gt=timezone.now()
    )


@transaction.atomic
def create_shared_link(creator, *, duration: str = "24h", max_uses: int = 10):
    if not has_cap(creator, Cap.VIEW_ARCHIVE):
        raise PermissionDenied
    if not SiteSettings.load().shared_links_enabled:
        raise MembershipError("Shared links are turned off for this family.")
    if duration not in SharedLink.DURATIONS:
        raise MembershipError("Choose how long the link should work.")
    if not 1 <= max_uses <= MAX_SHARED_LINK_USES:
        raise MembershipError(f"A link can be used by 1 to {MAX_SHARED_LINK_USES} people.")
    if (
        not has_cap(creator, Cap.MANAGE_MEMBERS)
        and active_shared_links(creator).count() >= MAX_ACTIVE_SHARED_LINKS
    ):
        raise MembershipError(
            f"You already have {MAX_ACTIVE_SHARED_LINKS} shared links working. Cancel one first."
        )
    link = SharedLink(created_by=creator, max_uses=max_uses)
    token = link.set_token(duration)
    link.save()
    _audit(
        creator,
        "shared_link.created",
        link,
        f"{creator.display_name} made a shared invitation link "
        f"({_duration_words(link)}, up to {max_uses} people)",
    )
    return link, token


def find_shared_link(token: str) -> SharedLink | None:
    """A usable shared link for this token, or None (wrong, expired, used up, cancelled, or
    shared links turned off)."""
    if not SiteSettings.load().shared_links_enabled:
        return None
    link = SharedLink.objects.filter(token_hash=hash_token(token or "")).first()
    return link if link and link.is_usable else None


def revoke_shared_link(link: SharedLink, actor) -> None:
    if not (has_cap(actor, Cap.MANAGE_MEMBERS) or link.created_by_id == actor.pk):
        raise PermissionDenied
    if link.revoked_at:
        raise MembershipError("This link is already cancelled.")
    link.revoked_at = timezone.now()
    link.revoked_by = actor
    link.save(update_fields=["revoked_at", "revoked_by"])
    _audit(
        actor,
        "shared_link.revoked",
        link,
        f"{actor.display_name} cancelled a shared invitation link from "
        f"{link.created_by.display_name}",
    )


@transaction.atomic
def request_shared_join(
    token: str, *, display_name: str, email: str, relationship: str, password: str
) -> SharedLinkJoin:
    """Step one: record who they say they are and email them a confirmation link. No account
    exists until they confirm, so a mistyped or someone else's address goes nowhere."""
    link = SharedLink.objects.select_for_update().filter(token_hash=hash_token(token)).first()
    if link is None or not link.is_usable or not SiteSettings.load().shared_links_enabled:
        raise MembershipError("This invitation link is no longer valid.")
    email = email.strip().lower()
    if User.objects.filter(email=email).exists():
        raise MembershipError(
            "Someone with that email address already has an account. Try signing in."
        )
    # Trying again (a typo in the name, a lost email) replaces their earlier attempt.
    SharedLinkJoin.objects.filter(email=email, confirmed_at__isnull=True).delete()
    # Don't keep password hashes for attempts nobody confirmed in time.
    SharedLinkJoin.objects.filter(
        confirmed_at__isnull=True, confirm_expires_at__lt=timezone.now()
    ).exclude(password_hash="").update(password_hash="")
    if link.uses >= link.max_uses:
        raise MembershipError("This invitation link is no longer valid.")
    join = SharedLinkJoin(
        link=link,
        display_name=display_name,
        email=email,
        relationship=relationship,
        password_hash=make_password(password),
    )
    token = join.set_confirm_token()
    join.save()
    _audit(
        None,
        "shared_link.join_requested",
        link,
        f"{display_name} used {link.created_by.display_name}'s shared link "
        "(email not yet confirmed)",
    )
    url = site_url(reverse("membership:join_confirm", args=[token]))
    _send(
        "Confirm your email to join EveryBranch",
        f"Hello {display_name.split()[0]},\n\n"
        f"You asked to join EveryBranch through {link.created_by.display_name}'s link. "
        f"Open this link to confirm your email and finish setting up your account:\n{url}\n\n"
        f"It works for {SharedLinkJoin.CONFIRM_DAYS} days. If this wasn't you, ignore this "
        "email and nothing will happen.\n\nEveryBranch\n",
        email,
    )
    return join


def find_shared_join(token: str) -> SharedLinkJoin | None:
    join = (
        SharedLinkJoin.objects.select_related("link", "link__created_by")
        .filter(confirm_token_hash=hash_token(token or ""), confirmed_at__isnull=True)
        .first()
    )
    if (
        join is None
        or timezone.now() >= join.confirm_expires_at
        or join.link.revoked_at is not None
        or not SiteSettings.load().shared_links_enabled
    ):
        return None
    return join


@transaction.atomic
def confirm_shared_join(token: str) -> User:
    """Step two: the email is theirs, so create the account. Member role, no circles."""
    join = find_shared_join(token)
    if join is None:
        raise MembershipError("This confirmation link is no longer valid.")
    join = (
        SharedLinkJoin.objects.select_for_update()
        .select_related("link__created_by")
        .get(pk=join.pk)
    )
    if join.confirmed_at:
        raise MembershipError("This confirmation link is no longer valid.")
    if User.objects.filter(email=join.email).exists():
        raise MembershipError("Someone with that email address already has an account.")
    sharer = join.link.created_by
    user = create_user(
        email=join.email,
        display_name=join.display_name,
        actor=None,
        reason=f"Joined through {sharer.display_name}'s shared link: {join.relationship}",
    )
    user.password = join.password_hash
    user.save(update_fields=["password"])
    grant_role(user, Role.MEMBER, actor=sharer, reason="Joined through a shared link")
    if SiteSettings.load().member_invites_need_approval:
        set_status(
            user,
            User.Status.PENDING,
            actor=None,
            reason=f"Joined through {sharer.display_name}'s shared link; awaiting approval",
        )
    join.user = user
    join.confirmed_at = timezone.now()
    join.password_hash = ""
    join.save(update_fields=["user", "confirmed_at", "password_hash"])
    _audit(
        None,
        "shared_link.joined",
        join.link,
        f"{join.display_name} joined through {sharer.display_name}'s shared link",
    )
    return user
