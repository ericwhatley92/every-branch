"""Joining and administration (SPEC §9, §29, §47 "Registration and Invitations", ADR-0005)."""

import re
from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.utils import timezone

from everybranch.accounts.models import User
from everybranch.audit.models import AuditEvent
from everybranch.genealogy.models import AccountLink, Circle
from everybranch.membership import services
from everybranch.membership.models import AccessRequest, Invitation, LinkRequest
from everybranch.outbox.models import OutboundEmail
from everybranch.policy.people import Level, Viewer, access_level
from seed.datasets import DEV_PASSWORD

NEW_PASSWORD = "Bright-maple-leaves-42"


@pytest.fixture(autouse=True)
def db_email(settings):
    settings.EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"


@pytest.fixture
def commit(django_capture_on_commit_callbacks):
    """Run on-commit hooks (emails) inside tests."""
    return lambda: django_capture_on_commit_callbacks(execute=True)


def join_path_from(email: OutboundEmail) -> str:
    match = re.search(r"https?://[^/]+(/join/[^/\s]+/)", email.body_text)
    assert match, email.body_text
    return match.group(1)


def body(r) -> str:
    return r.content.decode()


# --- the full registration journey -----------------------------------------------------------
def test_request_approve_invite_accept_sign_in(client, family, user, commit):
    # 1. A visitor asks to join.
    with commit():
        r = client.post(
            reverse("membership:request_access"),
            {
                "name": "Robin Okafor",
                "email": "robin@example.test",
                "connection": "Jordan Okafor is my aunt.",
                "website": "",
            },
        )
    assert r.status_code == 302
    req = AccessRequest.objects.get(email="robin@example.test")
    assert OutboundEmail.objects.filter(to=["robin@example.test"]).exists()  # acknowledgement

    # 2–4. An administrator approves; the invitation lands in the inbox.
    admin = user("admin@example.test")
    client.force_login(admin)
    okafor = Circle.objects.get(slug="okafor")
    with commit():
        client.post(
            reverse("membership:admin_request", args=[req.pk]),
            {"action": "approve", "roles": ["member"], "circles": [okafor.pk]},
        )
    req.refresh_from_db()
    assert req.status == AccessRequest.Status.APPROVED
    invitation_mail = OutboundEmail.objects.filter(to=["robin@example.test"]).latest("created_at")
    assert "invited you to join EveryBranch" in invitation_mail.body_text
    join_path = join_path_from(invitation_mail)

    # 5–7. The recipient accepts and is signed in.
    client.logout()
    page = body(client.get(join_path))
    assert "Welcome to the family book" in page and "robin@example.test" in page
    r = client.post(
        join_path,
        {"display_name": "Robin Okafor", "password1": NEW_PASSWORD, "password2": NEW_PASSWORD},
    )
    assert r.status_code == 302 and r.url == reverse("home:dashboard")
    robin = User.objects.get(email="robin@example.test")
    assert robin.status == User.Status.ACTIVE and robin.username == "robin.okafor"
    assert robin.role_names == {"member"}
    assert robin.circle_memberships.filter(circle=okafor).exists()
    client.logout()
    r = client.post(
        reverse("accounts:sign_in"), {"username": robin.email, "password": NEW_PASSWORD}
    )
    assert r.status_code == 302

    # The link worked once only.
    assert client.get(join_path).status_code == 410
    actions = set(AuditEvent.objects.values_list("action", flat=True))
    assert {
        "access.requested",
        "access.approved",
        "invitation.created",
        "invitation.accepted",
    } <= actions


def test_expired_and_revoked_invitations_cannot_be_accepted(client, family, user):
    admin = user("admin@example.test")
    inv, token = services.create_invitation(inviter=admin, name="A", email="a@example.test")
    Invitation.objects.filter(pk=inv.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    assert client.get(reverse("membership:join", args=[token])).status_code == 410
    inv2, token2 = services.create_invitation(inviter=admin, name="B", email="b@example.test")
    services.revoke_invitation(inv2, admin)
    assert client.get(reverse("membership:join", args=[token2])).status_code == 410
    assert client.get(reverse("membership:join", args=["made-up-token"])).status_code == 410
    with pytest.raises(services.MembershipError):
        services.accept_invitation(token2, display_name="B", email="", password=NEW_PASSWORD)


def test_resending_replaces_the_old_link(family, user):
    admin = user("admin@example.test")
    inv, old = services.create_invitation(inviter=admin, name="C", email="c@example.test")
    new = services.resend_invitation(inv, admin)
    assert services.find_invitation(old) is None
    assert services.find_invitation(new) == inv


def test_tokens_are_stored_only_as_hashes(family, user):
    inv, token = services.create_invitation(
        inviter=user("admin@example.test"), name="D", email="d@example.test"
    )
    assert token not in inv.token_hash and len(inv.token_hash) == 64


# --- member invitation links (ADR-0005) ---------------------------------------------------
def test_member_invite_link_with_ready_to_paste_message(client, family, user):
    client.force_login(user("contributor@example.test"))
    page = body(
        client.post(
            reverse("membership:invite"), {"name": "Sam Lindqvist", "relationship": "my cousin"}
        )
    )
    assert "Copy message" in page
    assert "EveryBranch is where our family keeps its history" in page
    assert "/join/" in page
    inv = Invitation.objects.get(name="Sam Lindqvist")
    assert inv.kind == Invitation.Kind.MEMBER and inv.roles == ["member"]


def test_member_invited_accounts_wait_for_approval_when_the_setting_is_on(client, family, user):
    from everybranch.membership.models import SiteSettings

    SiteSettings.objects.update_or_create(pk=1, defaults={"member_invites_need_approval": True})
    priya = user("contributor@example.test")
    whitlow = Circle.objects.get(slug="whitlow-brennan")
    inv, token = services.create_invitation(inviter=priya, name="Kim", circles=[whitlow])
    page = body(
        client.post(
            reverse("membership:join", args=[token]),
            {
                "display_name": "Kim Lindqvist",
                "email": "kim@example.test",
                "password1": NEW_PASSWORD,
                "password2": NEW_PASSWORD,
            },
        )
    )
    assert "Almost there" in page
    kim = User.objects.get(email="kim@example.test")
    assert kim.status == User.Status.PENDING
    r = client.post(reverse("accounts:sign_in"), {"username": kim.email, "password": NEW_PASSWORD})
    assert "_auth_user_id" not in client.session and r.status_code == 200
    # A member who isn't a steward can't approve; the Whitlow steward (admin) can.
    with pytest.raises(PermissionDenied):
        services.approve_account(kim, user("relative@example.test"))
    services.approve_account(kim, user("admin@example.test"))
    kim.refresh_from_db()
    assert kim.status == User.Status.ACTIVE


def test_members_cannot_hand_out_roles_or_foreign_circles(family, user):
    priya = user("contributor@example.test")
    okafor = Circle.objects.get(slug="okafor")  # Priya isn't a member of this circle
    inv, _ = services.create_invitation(
        inviter=priya, name="X", roles=["admin", "member"], circles=[okafor]
    )
    assert inv.roles == ["member"]
    assert not inv.circles.exists()


def test_member_invitation_limit(family, user, settings):
    from everybranch.membership.models import SiteSettings

    conf = SiteSettings.load()
    conf.max_open_member_invites = 2
    conf.save()
    priya = user("contributor@example.test")
    Invitation.objects.filter(invited_by=priya).delete()
    services.create_invitation(inviter=priya, name="One")
    services.create_invitation(inviter=priya, name="Two")
    with pytest.raises(services.MembershipError, match="already have 2"):
        services.create_invitation(inviter=priya, name="Three")


# --- access requests ------------------------------------------------------------------------
def test_honeypot_and_duplicate_requests(client, family):
    client.post(
        reverse("membership:request_access"),
        {"name": "Bot", "email": "bot@example.test", "connection": "x", "website": "spam"},
    )
    assert not AccessRequest.objects.filter(email="bot@example.test").exists()
    for _ in range(2):
        client.post(
            reverse("membership:request_access"),
            {"name": "Twice", "email": "twice@example.test", "connection": "x"},
        )
    assert AccessRequest.objects.filter(email="twice@example.test").count() == 1


def test_access_request_rate_limit(client, family):
    from django.core.cache import cache

    cache.clear()
    for i in range(5):
        client.post(
            reverse("membership:request_access"),
            {"name": f"N{i}", "email": f"n{i}@example.test", "connection": "x"},
        )
    r = client.post(
        reverse("membership:request_access"),
        {"name": "N6", "email": "n6@example.test", "connection": "x"},
    )
    assert r.status_code == 429
    cache.clear()


# --- administration ----------------------------------------------------------------------------
@pytest.mark.parametrize(
    "email", ["relative@example.test", "editor@example.test", "historian@example.test"]
)
@pytest.mark.parametrize(
    "name",
    [
        "membership:admin_requests",
        "membership:admin_invitations",
        "membership:admin_members",
        "membership:settings",
    ],
)
def test_admin_pages_require_admin(client, family, user, email, name):
    client.force_login(user(email))
    assert client.get(reverse(name)).status_code == 403


def test_admin_suspends_and_restores_with_audit(client, family, user):
    admin, casey = user("admin@example.test"), user("relative@example.test")
    client.force_login(admin)
    url = reverse("membership:admin_member", args=[casey.pk])
    client.post(url, {"action": "suspend", "reason": "Asked to pause"})
    casey.refresh_from_db()
    assert casey.status == User.Status.SUSPENDED
    client.post(url, {"action": "restore"})
    casey.refresh_from_db()
    assert casey.status == User.Status.ACTIVE
    with pytest.raises(services.MembershipError):
        services.change_status(admin, User.Status.SUSPENDED, admin)


def test_role_changes_are_audited_and_admin_cannot_demote_self(client, family, user):
    admin, casey = user("admin@example.test"), user("relative@example.test")
    client.force_login(admin)
    client.post(reverse("membership:admin_member", args=[casey.pk]), {"action": "grant:publisher"})
    casey.refresh_from_db()
    assert "publisher" in casey.role_names
    assert AuditEvent.objects.filter(
        action="account.role_granted", entity_id=str(casey.pk), after__role="publisher"
    ).exists()
    client.post(reverse("membership:admin_member", args=[admin.pk]), {"action": "revoke:admin"})
    admin.refresh_from_db()
    assert "admin" in admin.role_names


def test_username_reassignment(family, user):
    admin, casey = user("admin@example.test"), user("relative@example.test")
    services.reassign_username(casey, "casey.hale.lindqvist", admin)
    casey.refresh_from_db()
    assert casey.username == "casey.hale.lindqvist"
    from django.core.exceptions import ValidationError

    for bad in ("Bad Name!", "rowan.whitlow"):
        with pytest.raises(ValidationError):
            services.reassign_username(casey, bad, admin)


def test_this_is_me_flow(client, family, user, person):
    theo = user("editor@example.test")
    LinkRequest.objects.filter(user=theo).delete()
    linda = person("Linda Whitlow")
    client.force_login(theo)
    client.post(reverse("membership:this_is_me", args=[linda.pk]))
    req = LinkRequest.objects.get(user=theo)
    services.decide_link(req, user("admin@example.test"), approve=True)
    assert AccountLink.objects.get(user=theo).person == linda
    assert access_level(Viewer.for_user(theo), linda) == Level.FULL


def test_circle_membership_changes_what_members_see(family, user, person):
    admin, ngozi = user("admin@example.test"), user("cousin@example.test")
    casey = person("Casey Hale")
    assert access_level(Viewer.for_user(ngozi), casey) == Level.BASIC
    whitlow = Circle.objects.get(slug="whitlow-brennan")
    services.set_circle_membership(whitlow, ngozi, admin, member=True)
    ngozi.refresh_from_db()
    assert access_level(Viewer.for_user(ngozi), casey) == Level.FULL


def test_stewards_manage_only_their_own_circle(family, user):
    admin, ngozi, theo = (
        user("admin@example.test"),
        user("cousin@example.test"),
        user("editor@example.test"),
    )
    okafor = Circle.objects.get(slug="okafor")
    whitlow = Circle.objects.get(slug="whitlow-brennan")
    services.set_circle_membership(okafor, ngozi, admin, member=True, steward=True)
    services.set_circle_membership(okafor, theo, ngozi, member=True)  # steward adds a member
    assert okafor.memberships.filter(user=theo).exists()
    with pytest.raises(PermissionDenied):
        services.set_circle_membership(okafor, theo, ngozi, member=True, steward=True)
    with pytest.raises(PermissionDenied):
        services.set_circle_membership(whitlow, theo, ngozi, member=False)


def test_settings_page(client, family, user):
    client.force_login(user("admin@example.test"))
    r = client.post(
        reverse("membership:settings"),
        {
            "family_name": "The Whitlow-Okafor Family",
            "invitation_days": 7,
            "member_invites_need_approval": "",
            "max_open_member_invites": 5,
        },
    )
    assert r.status_code == 302
    from everybranch.membership.models import SiteSettings

    conf = SiteSettings.load()
    assert conf.invitation_days == 7 and not conf.member_invites_need_approval


def test_seeded_membership_states(family):
    assert set(AccessRequest.objects.values_list("status", flat=True)) == set(
        AccessRequest.Status.values
    )
    statuses = {inv.display_status for inv in Invitation.objects.all()}
    assert {"Waiting to be accepted", "Accepted", "Cancelled", "Expired"} <= statuses
    assert User.objects.filter(status=User.Status.PENDING).exists()
    invited = Invitation.objects.get(email="invited@example.test")
    assert invited.is_usable
    assert DEV_PASSWORD
