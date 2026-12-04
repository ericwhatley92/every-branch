"""Shared (group) invitation links: one short-lived link for a family chat. Each person says who
they are and confirms their email before an account exists; they join with no family circle.
All people are fictional."""

import re
from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.utils import timezone

from everybranch.accounts.models import User
from everybranch.audit.models import AuditEvent
from everybranch.membership import services
from everybranch.membership.models import SharedLink, SharedLinkJoin, SiteSettings
from everybranch.outbox.models import OutboundEmail

PASSWORD = "Bright-maple-leaves-42"


@pytest.fixture(autouse=True)
def db_email(settings):
    settings.EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


def test_too_many_attempts_from_one_connection_are_refused(client, family, user):
    _, token = services.create_shared_link(user("relative@example.test"), max_uses=50)
    url = reverse("membership:join_shared", args=[token])
    for i in range(5):
        client.post(url, details(f"p{i}@example.test", password2="different"))
    assert client.post(url, details()).status_code == 429


@pytest.fixture
def commit(django_capture_on_commit_callbacks):
    return lambda: django_capture_on_commit_callbacks(execute=True)


def details(email="sam@example.test", **extra):
    return {
        "display_name": "Sam Hale",
        "relationship": "Casey Hale's cousin",
        "email": email,
        "password1": PASSWORD,
        "password2": PASSWORD,
        **extra,
    }


def confirm_path(email: str) -> str:
    sent = OutboundEmail.objects.filter(to__icontains=email).latest("created_at")
    match = re.search(r"https?://[^/]+(/join/confirm/[^/\s]+/)", sent.body_text)
    assert match, sent.body_text
    return match.group(1)


def test_a_member_makes_a_24_hour_link_with_a_message_to_paste(client, family, user):
    priya = user("relative@example.test")
    client.force_login(priya)
    page = client.post(reverse("membership:share_link"), {"duration": "24h", "max_uses": 10})
    text = page.content.decode()
    assert page.status_code == 200 and "/join/group/" in text and "Copy message" in text
    assert "works for the next 24 hours" in text
    link = SharedLink.objects.get(created_by=priya)
    assert link.max_uses == 10
    assert timedelta(hours=23) < link.expires_at - timezone.now() <= timedelta(hours=24)
    token = re.search(r"/join/group/([^/\s\"]+)/", text).group(1)
    assert token not in link.token_hash  # only the hash is stored
    assert AuditEvent.objects.filter(action="shared_link.created").exists()


def test_joining_needs_a_confirmed_email_and_gives_no_circles(client, family, user, commit):
    link, token = services.create_shared_link(user("relative@example.test"))
    with commit():
        page = client.post(reverse("membership:join_shared", args=[token]), details())
    assert "Check your email" in page.content.decode()
    assert not User.objects.filter(email="sam@example.test").exists()  # nothing until confirmed

    path = confirm_path("sam@example.test")
    assert "Confirm and join" in client.get(path).content.decode()  # opening it does nothing
    assert not User.objects.filter(email="sam@example.test").exists()

    response = client.post(path)
    assert response.status_code == 302 and response.url == reverse("home:dashboard")
    sam = User.objects.get(email="sam@example.test")
    assert sam.status == User.Status.ACTIVE and sam.check_password(PASSWORD)
    assert sam.role_names == {"member"} or list(sam.role_names) == ["member"]
    assert not sam.circle_memberships.exists()
    join = SharedLinkJoin.objects.get(user=sam)
    assert join.password_hash == "" and join.relationship == "Casey Hale's cousin"
    assert client.post(path).status_code == 410  # the confirmation works once


def test_the_link_stops_after_its_use_limit(client, family, user, commit):
    _, token = services.create_shared_link(user("relative@example.test"), max_uses=2)
    url = reverse("membership:join_shared", args=[token])
    with commit():
        client.post(url, details("a@example.test"))
        client.post(url, details("b@example.test"))
    assert client.get(url).status_code == 410


def test_trying_again_with_the_same_email_replaces_the_attempt(client, family, user, commit):
    link, token = services.create_shared_link(user("relative@example.test"), max_uses=2)
    url = reverse("membership:join_shared", args=[token])
    with commit():
        client.post(url, details(display_name="Sma Hale"))
        client.post(url, details())
    assert link.joins.get().display_name == "Sam Hale"


@pytest.mark.parametrize("why", ["expired", "cancelled", "switched_off"])
def test_dead_links_do_not_work(client, family, user, why):
    sharer = user("relative@example.test")
    link, token = services.create_shared_link(sharer)
    if why == "expired":
        SharedLink.objects.filter(pk=link.pk).update(expires_at=timezone.now())
    elif why == "cancelled":
        services.revoke_shared_link(link, sharer)
    else:
        SiteSettings.objects.update_or_create(pk=1, defaults={"shared_links_enabled": False})
    assert client.get(reverse("membership:join_shared", args=[token])).status_code == 410


def test_cancelling_also_stops_people_who_have_not_confirmed_yet(client, family, user, commit):
    sharer = user("relative@example.test")
    link, token = services.create_shared_link(sharer)
    with commit():
        client.post(reverse("membership:join_shared", args=[token]), details())
    path = confirm_path("sam@example.test")
    services.revoke_shared_link(link, sharer)
    assert client.post(path).status_code == 410
    assert not User.objects.filter(email="sam@example.test").exists()


def test_an_existing_account_email_is_refused(client, family, user):
    _, token = services.create_shared_link(user("relative@example.test"))
    page = client.post(
        reverse("membership:join_shared", args=[token]), details("contributor@example.test")
    )
    assert "already has an account" in page.content.decode()


def test_bots_filling_the_hidden_field_get_nowhere(client, family, user):
    link, token = services.create_shared_link(user("relative@example.test"))
    client.post(reverse("membership:join_shared", args=[token]), details(website="spam"))
    assert not link.joins.exists()


def test_limits_on_making_links(family, user):
    relative = user("relative@example.test")
    for _ in range(services.MAX_ACTIVE_SHARED_LINKS):
        services.create_shared_link(relative)
    with pytest.raises(services.MembershipError, match="already have 3"):
        services.create_shared_link(relative)
    with pytest.raises(services.MembershipError):
        services.create_shared_link(user("admin@example.test"), max_uses=500)


def test_only_the_sharer_or_an_administrator_can_cancel(family, user):
    link, _ = services.create_shared_link(user("relative@example.test"))
    with pytest.raises(PermissionDenied):
        services.revoke_shared_link(link, user("contributor@example.test"))
    services.revoke_shared_link(link, user("admin@example.test"))
    assert SharedLink.objects.get(pk=link.pk).revoked_at


def test_sharer_and_administrators_see_who_used_it(client, family, user, commit):
    link, token = services.create_shared_link(user("relative@example.test"))
    with commit():
        client.post(reverse("membership:join_shared", args=[token]), details())
    client.post(confirm_path("sam@example.test"))
    sam = User.objects.get(email="sam@example.test")

    client.force_login(user("relative@example.test"))
    mine = client.get(reverse("membership:invite")).content.decode()
    assert "Your shared links" in mine and "Sam Hale" in mine and "1 of 10" in mine

    client.force_login(user("admin@example.test"))
    desk = client.get(reverse("membership:admin_invitations")).content.decode()
    assert "Shared links" in desk and "Casey Hale&#x27;s cousin" in desk
    member = client.get(reverse("membership:admin_member", args=[sam.pk])).content.decode()
    assert "data-joined-via" in member


def test_approval_setting_also_covers_shared_links(client, family, user, commit):
    SiteSettings.objects.update_or_create(pk=1, defaults={"member_invites_need_approval": True})
    _, token = services.create_shared_link(user("relative@example.test"))
    with commit():
        client.post(reverse("membership:join_shared", args=[token]), details())
    page = client.post(confirm_path("sam@example.test")).content.decode()
    assert "Almost there" in page
    assert User.objects.get(email="sam@example.test").status == User.Status.PENDING


def test_invite_page_offers_a_shared_link_unless_switched_off(client, family, user):
    client.force_login(user("relative@example.test"))
    assert "data-shared-link-form" in client.get(reverse("membership:invite")).content.decode()
    SiteSettings.objects.update_or_create(pk=1, defaults={"shared_links_enabled": False})
    assert "data-shared-link-form" not in client.get(reverse("membership:invite")).content.decode()
