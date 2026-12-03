"""Every URL the app exposes, checked against who may reach it (slice 7 authorization matrix).

Walking the URL resolver means a new page can't be added without being covered here: private
areas must send anonymous visitors to sign in, the Editor's Desk must refuse ordinary members,
and nothing may crash on a bogus id.
"""

import uuid

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse

PUBLIC_PREFIXES = (
    "/about/",
    "/privacy/",
    "/accessibility/",
    "/.well-known/security.txt",
    "/history/",
    "/stories/",
    "/kitchen/",
    "/photos/",
    "/public-media/",
    "/search/",
    "/sitemap.xml",
    "/robots.txt",
    "/sign-in/",
    "/sign-out/",
    "/password-reset/",
    "/request-access/",
    "/join/",
)
PRIVATE_PREFIXES = ("/family/", "/editorial/")
SAMPLE = {
    "uuid": str(uuid.UUID(int=0)),
    "int": "1",
    "slug": "no-such-thing",
    "str": "no-such-thing",
    "path": "no/such/thing",
}


def _walk(patterns, prefix=""):
    for p in patterns:
        route = prefix + str(p.pattern)
        if isinstance(p, URLResolver):
            yield from _walk(p.url_patterns, route)
        elif isinstance(p, URLPattern):
            yield route


def _concrete(route: str) -> str:
    out = route
    for conv, value in SAMPLE.items():
        while f"<{conv}:" in out:
            start = out.index(f"<{conv}:")
            end = out.index(">", start)
            out = out[:start] + value + out[end + 1 :]
    return "/" + out.lstrip("^").rstrip("$")


def all_urls():
    urls = sorted({_concrete(r) for r in _walk(get_resolver().url_patterns)})
    return [u for u in urls if not u.startswith("/__dev__/")]


URLS = all_urls()
PRIVATE = [u for u in URLS if u.startswith(PRIVATE_PREFIXES)]
EDITORIAL = [u for u in URLS if u.startswith("/editorial/")]


def test_every_url_is_classified():
    unknown = [u for u in URLS if u != "/" and not u.startswith(PRIVATE_PREFIXES + PUBLIC_PREFIXES)]
    assert not unknown, f"Classify these URLs as public or private: {unknown}"
    assert len(PRIVATE) > 50  # the walk really found the app


@pytest.mark.parametrize("url", PRIVATE)
def test_anonymous_visitors_never_reach_private_pages(client, db, url):
    sign_in = reverse("accounts:sign_in")
    for method in ("get", "post"):
        response = getattr(client, method)(url)
        assert response.status_code in (302, 405), (method, url, response.status_code)
        if response.status_code == 302:
            assert response.url.startswith(sign_in), (method, url, response.url)


@pytest.mark.parametrize("url", EDITORIAL)
def test_ordinary_members_are_refused_the_editors_desk(client, member, url):
    client.force_login(member)
    for method in ("get", "post"):
        response = getattr(client, method)(url)
        assert response.status_code in (403, 404, 405), (method, url, response.status_code)


@pytest.mark.parametrize("url", URLS)
def test_bogus_ids_never_crash(client, admin, url):
    client.force_login(admin)
    response = client.get(url)
    assert response.status_code < 500, (url, response.status_code)
