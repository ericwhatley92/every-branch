"""Area access and navigation (SPEC §6)."""

import pytest
from django.urls import reverse

from everybranch.accounts.models import User
from everybranch.policy import Role


@pytest.mark.parametrize("name", ["home:index", "home:about"])
def test_public_pages_are_open_to_anonymous_visitors(client, db, name):
    response = client.get(reverse(name))
    assert response.status_code == 200
    assert b"Sign in" in response.content


@pytest.mark.parametrize("name", ["home:dashboard", "home:editors_desk"])
def test_private_areas_send_anonymous_visitors_to_sign_in(client, db, name):
    response = client.get(reverse(name))
    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:sign_in"))


def test_member_dashboard_welcomes_by_first_name(client, make_user):
    user = make_user(Role.MEMBER, name="Priya Lindqvist")
    client.force_login(user)
    content = client.get(reverse("home:dashboard")).content.decode()
    assert "Welcome, Priya" in content


def test_member_cannot_open_editors_desk_and_sees_no_editorial_nav(client, member):
    client.force_login(member)
    assert client.get(reverse("home:editors_desk")).status_code == 403
    content = client.get(reverse("home:dashboard")).content.decode()
    assert "Editor&#x27;s Desk" not in content
    assert "Audit History" not in content


def test_admin_sees_editorial_tools(client, admin):
    client.force_login(admin)
    response = client.get(reverse("home:editors_desk"))
    assert response.status_code == 200
    assert b"Audit History" in response.content


def test_reviewer_reaches_editors_desk(client, make_user):
    client.force_login(make_user(Role.REVIEWER, Role.MEMBER))
    assert client.get(reverse("home:editors_desk")).status_code == 200


def test_publisher_without_audit_rights_sees_no_audit_tool(client, make_user):
    client.force_login(make_user(Role.PUBLISHER, Role.MEMBER))
    response = client.get(reverse("home:editors_desk"))
    assert response.status_code == 200
    assert b"Audit History" not in response.content


def test_suspended_user_cannot_reach_private_areas(client, make_user):
    user = make_user(Role.ADMIN, Role.MEMBER)
    client.force_login(user)
    user.status = User.Status.SUSPENDED
    user.save()
    assert client.get(reverse("home:dashboard")).status_code == 302
    assert client.get(reverse("home:editors_desk")).status_code == 302


def test_demo_notice_is_shown_outside_production(client, db):
    assert b"Every person, story and record here is fictional" in client.get("/").content
