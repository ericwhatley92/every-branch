"""Regression tests for defects found in the slice 7 bug hunt."""

import pytest
from django.urls import reverse

from everybranch.core.ids import is_uuid, safe_next


@pytest.fixture
def signed_in(client, user):
    def login(email):
        client.logout()
        client.force_login(user(email))
        return client

    return login


def test_is_uuid():
    assert is_uuid("00000000-0000-0000-0000-000000000000")
    assert not is_uuid("x") and not is_uuid(None) and not is_uuid("")


def test_safe_next_refuses_other_sites(rf):
    request = rf.post("/", {"next": "https://evil.example/steal"})
    assert safe_next(request, "/fallback/") == "/fallback/"
    request = rf.post("/", {"next": "/family/circles/"})
    assert safe_next(request, "/fallback/") == "/family/circles/"


def test_malformed_ids_in_query_strings_are_not_server_errors(signed_in, family, person):
    client = signed_in("admin@example.test")
    harold = person("Harold Whitlow")
    urls = [
        reverse("contributions:suggest_fact", args=[harold.pk]) + "?fact=not-a-uuid",
        reverse("printing:center") + "?person=not-a-uuid",
    ]
    for url in urls:
        assert client.get(url).status_code in (200, 404), url


def test_contact_details_are_not_offered_to_ordinary_members(signed_in, family, person):
    page = signed_in("relative@example.test").get(
        reverse("contributions:suggest_fact", args=[person("Harold Whitlow").pk])
    )
    assert page.status_code in (200, 404)
    if page.status_code == 200:
        assert 'value="contact"' not in page.content.decode()


def test_unlinking_an_account_is_audited(signed_in, family, user):
    from everybranch.audit.models import AuditEvent
    from everybranch.genealogy.models import AccountLink

    member = user("relative@example.test")
    assert AccountLink.objects.filter(user=member).exists()
    client = signed_in("admin@example.test")
    client.post(reverse("membership:admin_member", args=[member.pk]), {"action": "unlink"})
    assert not AccountLink.objects.filter(user=member).exists()
    assert AuditEvent.objects.filter(action="account.link_removed").exists()


def test_unknown_roles_are_refused(signed_in, family, user):
    member = user("relative@example.test")
    signed_in("admin@example.test").post(
        reverse("membership:admin_member", args=[member.pk]), {"action": "grant:superuser"}
    )
    assert not member.roles.filter(role="superuser").exists()


def test_reverting_an_added_source_removes_it(family, user):
    from everybranch.contributions import ops, services
    from everybranch.contributions.models import Op
    from everybranch.evidence.models import Source

    historian = user("historian@example.test")
    changeset = services.create_changeset(
        submitter=historian,
        title="A new source",
        reason="Found it",
        changes=[
            {
                "op": Op.ADD_SOURCE,
                "payload": {
                    "evidence": {
                        "new_source": {"title": "Fictional parish register", "source_type": "other"}
                    }
                },
            }
        ],
    )
    change = changeset.changes.get()
    services.approve(change, historian, ops.Decision())
    change.refresh_from_db()
    source_id = change.applied.get("source")
    assert source_id and Source.objects.filter(pk=source_id).exists()
    services.revert(change, historian, "Added by mistake")
    assert not Source.objects.filter(pk=source_id).exists()
