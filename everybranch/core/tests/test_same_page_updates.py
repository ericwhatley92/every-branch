"""ADR-0006 server side: background requests get redirects reported, not followed."""

from django.urls import reverse

from seed.datasets import DEV_PASSWORD

SWAP = {"HTTP_X_EVERYBRANCH_SWAP": "1"}


def test_redirect_is_reported_to_page_swap(client, family):
    response = client.post(
        reverse("accounts:sign_in"),
        {"username": "contributor@example.test", "password": DEV_PASSWORD},
        **SWAP,
    )
    assert response.status_code == 204
    assert response.headers["X-EveryBranch-Location"]
    # Signing in still worked: the new session cookie came with the reported redirect.
    assert client.get(reverse("home:dashboard")).status_code == 200


def test_ordinary_requests_redirect_as_usual(client, family):
    response = client.post(
        reverse("accounts:sign_in"),
        {"username": "contributor@example.test", "password": DEV_PASSWORD},
    )
    assert response.status_code == 302


def test_non_redirects_are_untouched(client, db):
    response = client.get(reverse("home:index"), **SWAP)
    assert response.status_code == 200
    assert "X-EveryBranch-Location" not in response.headers
