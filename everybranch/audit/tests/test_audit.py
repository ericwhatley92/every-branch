import pytest
from django.db import DatabaseError, transaction
from django.urls import reverse

from everybranch.audit.models import AuditEvent, Category
from everybranch.audit.services import REDACTED, record, scrub
from everybranch.policy import Role

HISTORY = reverse("audit:history")


def test_scrub_removes_secret_looking_keys_recursively():
    data = {
        "password": "x",
        "nested": {"reset_token": "y", "name": "Ada"},
        "items": [{"api_key": 1}],
    }
    assert scrub(data) == {
        "password": REDACTED,
        "nested": {"reset_token": REDACTED, "name": "Ada"},
        "items": [{"api_key": REDACTED}],
    }


def test_record_captures_actor_entity_and_values(member):
    event = record(
        actor=member,
        category=Category.SYSTEM,
        action="test.thing",
        entity=member,
        summary="Did a thing",
        before={"a": 1},
        after={"a": 2, "password": "secret"},
        reason="because",
    )
    assert event.actor == member
    assert event.actor_label == member.display_name
    assert event.entity_type == "accounts.user"
    assert event.entity_id == str(member.pk)
    assert event.after == {"a": 2, "password": REDACTED}


def test_system_actions_have_a_readable_actor(db):
    event = record(actor=None, category=Category.SYSTEM, action="x", summary="y")
    assert event.actor is None
    assert event.actor_label == "EveryBranch (system)"


def test_audit_events_cannot_be_updated_or_deleted(db):
    # Each attempt runs in its own savepoint, so the refused statement doesn't break the test's
    # transaction; no real commits are needed.
    event = record(actor=None, category=Category.SYSTEM, action="x", summary="original")
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEvent.objects.filter(pk=event.pk).update(summary="rewritten")
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEvent.objects.filter(pk=event.pk).delete()
    assert AuditEvent.objects.get(pk=event.pk).summary == "original"


def test_account_changes_are_audited(make_user):
    user = make_user(Role.REVIEWER, Role.MEMBER)
    actions = set(
        AuditEvent.objects.filter(entity_id=str(user.pk)).values_list("action", flat=True)
    )
    assert {"account.created", "account.role_granted"} <= actions


def test_member_cannot_view_audit_history(client, member):
    client.force_login(member)
    assert client.get(HISTORY).status_code == 403


def test_anonymous_is_sent_to_sign_in(client, db):
    response = client.get(HISTORY)
    assert response.status_code == 302


def test_admin_sees_all_categories(client, make_user):
    admin = make_user(Role.ADMIN, Role.MEMBER)
    record(actor=None, category=Category.GENEALOGY, action="g", summary="Genealogy change")
    client.force_login(admin)
    content = client.get(HISTORY).content.decode()
    assert "Genealogy change" in content
    assert "Created an account" in content


def test_reviewer_sees_only_genealogy_history(client, make_user):
    reviewer = make_user(Role.REVIEWER, Role.MEMBER)
    record(actor=None, category=Category.GENEALOGY, action="g", summary="Genealogy change")
    client.force_login(reviewer)
    content = client.get(HISTORY).content.decode()
    assert "Genealogy change" in content
    assert "Created an account" not in content
    # Requesting a hidden category falls back to what they may see.
    content = client.get(HISTORY, {"category": Category.ACCOUNT}).content.decode()
    assert "Created an account" not in content
