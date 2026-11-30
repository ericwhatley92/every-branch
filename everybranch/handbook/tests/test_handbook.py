"""Slice 8: help guides, "who can do what", contextual help links and the family wiki."""

import re

import pytest
from django.template import Context, Template, TemplateSyntaxError
from django.urls import reverse
from django.utils.html import escape

from everybranch.audit.models import AuditEvent
from everybranch.handbook import guides
from everybranch.handbook.models import WikiPage, WikiRevision
from everybranch.policy.capabilities import CAP_DESCRIPTIONS, Cap

INDEX = reverse("handbook:index")


@pytest.fixture
def signed_in(client, family, user):
    def login(email):
        client.logout()
        client.force_login(user(email))
        return client

    return login


# --- guides ------------------------------------------------------------------------------
def test_every_guide_parses_and_has_a_title():
    found = guides.all_guides()
    assert len(found) >= 8
    assert {g.audience for g in found} == {"members", "editors"}
    for g in found:
        assert g.title and g.body and "<script" not in g.html


def test_guide_links_point_at_real_pages(client, family, user):
    """Every internal link in every guide must open for someone allowed to read that guide."""
    client.force_login(user("admin@example.test"))
    for g in guides.all_guides():
        for href in re.findall(r'href="(/[^"#]*)"', g.html):
            assert client.get(href).status_code == 200, f"{g.slug}: {href}"


def test_members_see_member_guides_only(signed_in):
    client = signed_in("contributor@example.test")
    page = client.get(INDEX).content.decode()
    assert "Using the family tree" in page and "Reviewing contributions" not in page
    editor_guide = reverse("handbook:guide", args=["reviewing-contributions"])
    assert client.get(editor_guide).status_code == 404
    assert client.get(reverse("handbook:guide", args=["privacy"])).status_code == 200


def test_editors_see_editor_guides(signed_in):
    page = signed_in("historian@example.test").get(INDEX).content.decode()
    assert "Reviewing contributions" in page


def test_help_requires_sign_in(client, family):
    assert client.get(INDEX).status_code == 302


def test_help_link_tag():
    html = Template('{% load help %}{% help_link "privacy" %}').render(Context())
    assert "/family/help/privacy/" in html and "Privacy" in html
    with pytest.raises(TemplateSyntaxError):
        Template('{% load help %}{% help_link "no-such-guide" %}').render(Context())


def test_key_pages_link_to_help(signed_in):
    page = signed_in("contributor@example.test").get(reverse("genealogy:tree")).content.decode()
    assert "/family/help/family-tree/" in page


# --- who can do what -------------------------------------------------------------------
def test_every_capability_is_described():
    assert set(CAP_DESCRIPTIONS) == set(Cap)


def test_roles_page_is_generated_from_the_permission_map(signed_in):
    page = signed_in("contributor@example.test").get(reverse("handbook:roles")).content.decode()
    for description in CAP_DESCRIPTIONS.values():
        assert escape(description) in page
    assert "Your roles: <strong>Member</strong>" in page
    assert page.count('class="is-yours"') == 2  # view + contribute


# --- the family wiki ---------------------------------------------------------------------
def test_seeded_wiki_pages_are_readable_by_members(signed_in):
    client = signed_in("relative@example.test")
    page = client.get(reverse("handbook:wiki_page", args=["how-we-record-names"]))
    assert page.status_code == 200 and "surname at birth" in page.content.decode()


def test_members_cannot_edit_the_wiki(signed_in):
    client = signed_in("contributor@example.test")
    assert client.get(reverse("handbook:wiki_new")).status_code == 404
    url = reverse("handbook:wiki_edit", args=["how-we-record-names"])
    assert client.post(url, {"title": "X", "body": "Y"}).status_code == 404


def test_editor_creates_and_edits_with_history(signed_in):
    client = signed_in("historian@example.test")
    response = client.post(
        reverse("handbook:wiki_new"),
        {"title": "Visiting Ashford Hill", "body": "Gate code is on the **noticeboard**."},
    )
    page = WikiPage.objects.get(title="Visiting Ashford Hill")
    assert response.status_code == 302 and page.slug == "visiting-ashford-hill"
    client.post(
        reverse("handbook:wiki_edit", args=[page.slug]),
        {"title": page.title, "body": "Ask at the office.", "note": "Gate removed"},
    )
    page.refresh_from_db()
    assert page.body == "Ask at the office."
    assert WikiRevision.objects.filter(page=page).count() == 2
    history = client.get(reverse("handbook:wiki_history", args=[page.slug])).content.decode()
    assert "Gate removed" in history
    assert AuditEvent.objects.filter(action="wiki.page_edited").exists()


def test_wiki_markdown_is_sanitised(signed_in):
    client = signed_in("admin@example.test")
    client.post(
        reverse("handbook:wiki_new"),
        {"title": "Unsafe", "body": "<script>alert(1)</script>[x](javascript:alert(1))"},
    )
    html = client.get(reverse("handbook:wiki_page", args=["unsafe"])).content.decode()
    assert "<script>alert" not in html and "javascript:" not in html
