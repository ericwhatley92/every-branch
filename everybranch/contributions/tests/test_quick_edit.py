"""The family tree's in-place editor for a selected person's basics (JSON endpoint)."""

import pytest
from django.urls import reverse

from everybranch.contributions.models import ChangeStatus, Op, ProposedChange


def quick_edit(pk):
    return reverse("contributions:quick_edit", args=[pk])


@pytest.fixture
def signed_in(client, user):
    def login(email):
        client.logout()
        client.force_login(user(email))
        return client

    return login


def test_get_returns_current_basics_and_links(signed_in, family, person):
    harold = person("Harold Whitlow")
    data = signed_in("contributor@example.test").get(quick_edit(harold.pk)).json()
    assert data["birth"]["date"] and "1923" in data["birth"]["date"]
    assert {"date", "place"} <= set(data["death"])
    labels = [link["label"] for link in data["links"]]
    assert "Share a memory or story" in labels and "Add a photo or document" in labels
    assert "Connect to someone already in the tree" in labels
    story = next(link["url"] for link in data["links"] if "story" in link["label"])
    assert f"person={harold.pk}" in story


def test_changed_date_becomes_a_reviewed_correction(signed_in, family, person):
    client = signed_in("contributor@example.test")
    harold = person("Harold Whitlow")
    response = client.post(
        quick_edit(harold.pk),
        {"birth_date": "about 1924", "birth_place": "", "birth_changed": "1"},
    )
    data = response.json()
    assert response.status_code == 200 and data["ok"] and not data["approved"]
    change = ProposedChange.objects.get(changeset__title__contains="from the family tree")
    assert change.op == Op.CORRECT_FACT and change.status == ChangeStatus.PENDING
    harold.refresh_from_db()
    assert harold.birth_sort_lo.year == 1923  # unchanged until reviewed


def test_unchanged_fields_are_not_submitted(signed_in, family, person):
    response = signed_in("contributor@example.test").post(
        quick_edit(person("Harold Whitlow").pk), {"birth_date": "1923"}
    )
    assert response.status_code == 400
    assert "Nothing has changed" in response.json()["errors"][0]


def test_bad_dates_are_reported(signed_in, family, person):
    response = signed_in("contributor@example.test").post(
        quick_edit(person("Harold Whitlow").pk),
        {"death_date": "a while back maybe", "death_changed": "1"},
    )
    assert response.status_code == 400 and response.json()["errors"][0].startswith("Died")


def test_historian_can_approve_now(signed_in, family, person):
    client = signed_in("historian@example.test")
    harold = person("Harold Whitlow")
    data = client.post(
        quick_edit(harold.pk),
        {"birth_place": "Cedar Hollow", "birth_changed": "1", "approve_now": "1"},
    ).json()
    assert data["ok"] and data["approved"]


def test_needs_contribute_and_full_access(client, signed_in, family, person):
    harold = person("Harold Whitlow")
    assert client.get(quick_edit(harold.pk)).status_code == 302
    cousin = signed_in("cousin@example.test")
    assert cousin.get(quick_edit(person("Mia Hale").pk)).status_code == 404
