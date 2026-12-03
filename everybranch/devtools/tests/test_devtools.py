import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.urls import reverse

from everybranch.accounts.models import User
from everybranch.audit.models import AuditEvent
from everybranch.policy import Role
from seed.datasets import ACCOUNTS, DEV_PASSWORD


@pytest.fixture
def seeded(family):
    """The minimal dataset (loaded once per test worker; see conftest.py)."""


def test_minimal_seed_creates_the_documented_accounts(seeded):
    users = {u.email: u for u in User.objects.all()}
    assert {spec.email for spec in ACCOUNTS} <= set(users)
    assert users["pending@example.test"].status == User.Status.PENDING  # member-invited
    for spec in ACCOUNTS:
        user = users[spec.email]
        assert user.is_dev_seed
        assert user.role_names == frozenset(spec.roles)
        assert user.status == spec.status
        assert user.check_password(DEV_PASSWORD)
    assert users["suspended@example.test"].status == User.Status.SUSPENDED
    admin = users["admin@example.test"]
    assert admin.role_names == {Role.ADMIN, Role.REVIEWER, Role.PUBLISHER, Role.MEMBER}


def test_seed_records_history(seeded):
    assert AuditEvent.objects.filter(action="account.created").count() >= len(ACCOUNTS)


def test_seed_refuses_to_overwrite_existing_data(seeded):
    with pytest.raises(CommandError, match="already has accounts"):
        call_command("seed", dataset="minimal", verbosity=0)


def test_seed_reset_restores_the_original_state(seeded, settings, tmp_path):
    # The reset erases and reloads inside this test's transaction (Postgres can roll back
    # TRUNCATE), so the worker's seeded family comes back afterwards. It also deletes uploaded
    # files, so it gets its own folder rather than the worker's shared one.
    settings.MEDIA_ROOT = str(tmp_path)
    User.objects.filter(email="relative@example.test").update(display_name="Changed")
    call_command("seed", dataset="minimal", reset=True, yes=True, verbosity=0)
    assert User.objects.get(email="relative@example.test").display_name == "Casey Hale"
    assert User.objects.filter(email__in=[a.email for a in ACCOUNTS]).count() == len(ACCOUNTS)


def test_seed_refuses_to_run_in_production(db):
    with override_settings(EVERYBRANCH_ENV="production"):
        with pytest.raises(CommandError, match="only be loaded in development or test"):
            call_command("seed", dataset="minimal", verbosity=0)


def test_toolbar_switches_to_seeded_account_and_audits_it(client, seeded):
    target = User.objects.get(email="contributor@example.test")
    response = client.post(reverse("devtools:switch_user"), {"user": str(target.pk)})
    assert response.status_code == 302
    assert client.get(reverse("home:dashboard")).status_code == 200
    assert AuditEvent.objects.filter(action="dev.switched_user", entity_id=str(target.pk))


def test_toolbar_cannot_switch_to_non_seeded_or_suspended_accounts(client, seeded, member):
    response = client.post(reverse("devtools:switch_user"), {"user": str(member.pk)})
    assert response.status_code == 404
    suspended = User.objects.get(email="suspended@example.test")
    response = client.post(reverse("devtools:switch_user"), {"user": str(suspended.pk)})
    assert response.status_code == 404


def test_toolbar_switch_ignores_offsite_next(client, seeded):
    target = User.objects.get(email="contributor@example.test")
    response = client.post(
        reverse("devtools:switch_user"), {"user": str(target.pk), "next": "https://evil.test/"}
    )
    assert response.url == reverse("home:dashboard")


def test_switch_to_anonymous_signs_out(client, seeded):
    client.force_login(User.objects.get(email="admin@example.test"))
    client.post(reverse("devtools:switch_user"), {"user": "anonymous"})
    assert client.get(reverse("home:dashboard")).status_code == 302


def test_reset_requires_typed_confirmation(client, seeded):
    User.objects.filter(email="relative@example.test").update(display_name="Changed")
    client.post(reverse("devtools:reset"), {"dataset": "minimal", "confirm": "reset"})
    assert User.objects.get(email="relative@example.test").display_name == "Changed"


def test_toolbar_is_rendered_in_test_environment(client, seeded):
    content = client.get("/").content.decode()
    assert "dev-toolbar" in content
    assert "contributor@example.test" in content
    assert "suspended@example.test" not in content


def test_inbox_lists_and_shows_messages(client, db, settings):
    from django.core.mail import send_mail

    settings.EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"
    send_mail("Hello cousin", "Visit http://localhost:8000/x", "a@example.test", ["b@example.test"])
    listing = client.get(reverse("devtools:inbox")).content.decode()
    assert "Hello cousin" in listing
    from everybranch.outbox.models import OutboundEmail

    detail = client.get(reverse("devtools:inbox_detail", args=[OutboundEmail.objects.get().pk]))
    assert b'href="http://localhost:8000/x"' in detail.content
