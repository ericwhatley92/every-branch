"""Fixes from the December 2026 security review (docs/security/security-review-2026-12.md)."""

import pytest
from django.core.cache import cache
from django.urls import reverse

from everybranch.contributions.models import ProposedChange
from everybranch.outbox.models import OutboundEmail

DB_EMAIL = "everybranch.outbox.backends.DatabaseEmailBackend"


@pytest.fixture(autouse=True)
def fresh_limits_and_outbox(settings):
    settings.EMAIL_BACKEND = DB_EMAIL
    cache.clear()
    yield
    cache.clear()


# --- input lengths and line breaks ----------------------------------------------------------
def test_over_long_names_are_refused_at_submission_not_at_approval(client, family, person, user):
    harold = person("Harold Whitlow")
    client.force_login(user("historian@example.test"))
    too_long = "A" * 151
    form = client.post(
        reverse("contributions:add_relative", args=[harold.pk]),
        {
            "relationship": "child",
            "given": too_long,
            "sex": "unknown",
            "living_status": "unknown",
            "reason": "x",
            "confirm_new": "on",
        },
    )
    assert form.status_code == 200 and "at most 150 characters" in form.content.decode()
    quick = client.post(
        reverse("contributions:quick_edit", args=[harold.pk]),
        {"given": too_long, "surname": "Whitlow", "name_changed": "1"},
    )
    assert quick.status_code == 400 and "too long" in quick.json()["errors"][0]
    assert not ProposedChange.objects.filter(payload__given=too_long).exists()


def test_line_breaks_in_names_are_folded_or_refused(client, family, person, user):
    harold = person("Harold Whitlow")
    client.force_login(user("historian@example.test"))
    client.post(
        reverse("contributions:add_relative", args=[harold.pk]),
        {
            "relationship": "child",
            "given": "Ann\n0 @I1@ INDI",
            "surname": "Whitlow",
            "sex": "unknown",
            "living_status": "unknown",
            "reason": "x",
            "confirm_new": "on",
        },
    )
    assert ProposedChange.objects.filter(payload__given="Ann 0 @I1@ INDI").exists()
    quick = client.post(
        reverse("contributions:quick_edit", args=[harold.pk]),
        {"given": "Harold\nX", "surname": "Whitlow", "name_changed": "1"},
    )
    assert quick.status_code == 400 and "one line" in quick.json()["errors"][0]


def test_long_place_names_fit_the_columns(db):
    from everybranch.contributions.ops import resolve_place

    place = resolve_place("X" * 450)
    assert len(place.name) <= 200 and len(place.full_name) <= 400


# --- emails that can be triggered by others ---------------------------------------------------
def test_password_reset_emails_are_limited(client, make_user):
    member = make_user()
    for _ in range(5):
        response = client.post(reverse("accounts:password_reset"), {"email": member.email})
        assert response.status_code == 302  # always looks the same
    assert OutboundEmail.objects.filter(to=[member.email]).count() == 3


def test_access_request_email_contains_nothing_the_visitor_typed(
    client, family, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        client.post(
            reverse("membership:request_access"),
            {
                "name": "Click http://spam.example now",
                "email": "v@example.test",
                "connection": "x",
                "website": "",
            },
        )
    sent = OutboundEmail.objects.get(to=["v@example.test"])
    assert "spam.example" not in sent.body_text and "Click" not in sent.body_text


def test_invitation_renewals_are_limited(client, family, user):
    from everybranch.membership import services

    inviter = user("admin@example.test")
    inv, _ = services.create_invitation(inviter=inviter, name="Pat", email="pat@example.test")
    client.force_login(inviter)
    url = reverse("membership:invitation_action", args=[inv.pk, "renew"])
    for _ in range(3):
        assert client.post(url).status_code == 200
    blocked = client.post(url)
    assert blocked.status_code == 302


# --- data that mustn't leak -------------------------------------------------------------------
def test_secret_links_are_not_kept_in_the_error_log():
    from everybranch.errors.capture import safe_path

    assert safe_path("/join/abc123secret/") == "/join/[token]/"
    assert safe_path("/password-reset/MQ/c0ffee-token/") == "/password-reset/[uid]/[token]/"
    assert safe_path("/family/tree/") == "/family/tree/"


def test_featured_photo_title_hidden_from_readers_who_cant_see_it(client, family, user):
    from everybranch.policy.items import visible_items
    from everybranch.policy.people import Viewer
    from everybranch.publishing.models import Article
    from everybranch.scrapbook.models import MediaItem

    reader = user("cousin@example.test")
    hidden = MediaItem.objects.exclude(
        pk__in=visible_items(Viewer.for_user(reader), MediaItem).values("pk")
    ).first()
    if hidden is None:
        pytest.skip("demo data has no photo hidden from this reader")
    article = next((a for a in Article.objects.all() if _can_read(client, reader, a)), None)
    if article is None:
        pytest.skip("demo data has no article this reader can open")
    article.featured_image = hidden
    article.save(update_fields=["featured_image"])
    page = client.get(reverse("publishing:article", args=[article.pk])).content.decode()
    assert hidden.title not in page


def _can_read(client, reader, article) -> bool:
    client.force_login(reader)
    return client.get(reverse("publishing:article", args=[article.pk])).status_code == 200
