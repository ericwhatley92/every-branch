import pytest
from django.test import override_settings
from django.urls import reverse

from everybranch.accounts.models import User
from everybranch.accounts.services import set_status
from everybranch.policy import Role

SIGN_IN = reverse("accounts:sign_in")
DASHBOARD = reverse("home:dashboard")


def sign_in(client, email, password):
    return client.post(SIGN_IN, {"username": email, "password": password})


def test_member_signs_in_with_email_and_reaches_dashboard(client, member, password):
    response = sign_in(client, member.email, password)
    assert response.status_code == 302
    assert response.url == DASHBOARD
    assert client.get(DASHBOARD).status_code == 200


def test_email_is_case_insensitive(client, member, password):
    response = sign_in(client, member.email.upper(), password)
    assert response.status_code == 302


def test_wrong_password_is_rejected_with_a_helpful_message(client, member):
    response = sign_in(client, member.email, "not-the-password")
    assert response.status_code == 200
    assert b"don&#x27;t match an active account" in response.content
    assert "_auth_user_id" not in client.session


def test_suspended_account_cannot_sign_in(client, make_user, password):
    user = make_user(Role.MEMBER, status=User.Status.SUSPENDED)
    response = sign_in(client, user.email, password)
    assert response.status_code == 200
    assert "_auth_user_id" not in client.session


def test_suspension_ends_an_existing_session_immediately(client, member, password):
    sign_in(client, member.email, password)
    assert client.get(DASHBOARD).status_code == 200
    set_status(member, User.Status.SUSPENDED, actor=None, reason="test")
    response = client.get(DASHBOARD)
    assert response.status_code == 302
    assert response.url.startswith(SIGN_IN)


def test_sign_out_requires_post_and_ends_session(client, member, password):
    sign_in(client, member.email, password)
    assert client.get(reverse("accounts:sign_out")).status_code == 405
    client.post(reverse("accounts:sign_out"))
    assert client.get(DASHBOARD).status_code == 302


def test_repeated_failures_lock_out_the_account(client, member, password):
    for _ in range(5):
        sign_in(client, member.email, "wrong-password")
    response = sign_in(client, member.email, password)
    assert response.status_code == 429
    assert b"Too many sign-in attempts" in response.content
    assert "_auth_user_id" not in client.session


def test_lockout_cannot_be_dodged_with_letter_case(client, member, password):
    for i in range(5):
        variant = member.email.upper() if i % 2 else member.email
        sign_in(client, variant, "wrong-password")
    response = sign_in(client, member.email.title(), password)
    assert response.status_code == 429


@pytest.mark.parametrize("env", ["production"])
def test_seeded_demo_accounts_are_refused_in_production(client, make_user, password, env):
    user = make_user(Role.MEMBER, is_dev_seed=True)
    with override_settings(EVERYBRANCH_ENV=env):
        response = sign_in(client, user.email, password)
    assert response.status_code == 200
    assert "_auth_user_id" not in client.session


def test_seeded_demo_session_is_rejected_if_environment_is_production(client, make_user):
    user = make_user(Role.MEMBER, is_dev_seed=True)
    client.force_login(user, backend="everybranch.accounts.backends.EmailBackend")
    with override_settings(EVERYBRANCH_ENV="production"):
        assert client.get(DASHBOARD).status_code == 302


def test_base_settings_hash_passwords_with_argon2():
    from config.settings import base

    assert base.PASSWORD_HASHERS[0].endswith("Argon2PasswordHasher")


def test_suspending_an_account_ends_its_sessions(client, make_user):
    """Web Server SRG V-206418: access can be cut off immediately."""
    from everybranch.accounts.models import User
    from everybranch.accounts.services import set_status

    member = make_user()
    client.force_login(member)
    assert client.get("/family/").status_code == 200
    set_status(member, User.Status.SUSPENDED, actor=None, reason="test")
    response = client.get("/family/")
    assert response.status_code == 302 and "/sign-in/" in response.url
