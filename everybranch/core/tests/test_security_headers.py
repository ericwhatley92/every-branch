from django.urls import reverse


def test_public_pages_send_csp_and_are_cacheable(client, db):
    response = client.get(reverse("home:index"))
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "no-store" not in response.headers.get("Cache-Control", "")


def test_signed_in_responses_are_never_cached(client, member):
    client.force_login(member)
    for name in ("home:index", "home:dashboard", "accounts:settings"):
        response = client.get(reverse(name))
        assert response.headers["Cache-Control"] == "private, no-store", name
