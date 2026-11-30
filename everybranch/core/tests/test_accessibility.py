"""Automated accessibility checks over the main pages (slice 7; WCAG 2.2 AA targets).

These catch the mechanical failures (missing labels, alt text, headings, duplicate ids, page
language and titles). They don't replace testing with a screen reader and keyboard — see
docs/accessibility.md for the manual checklist.
"""

from html.parser import HTMLParser

import pytest
from django.urls import reverse

VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}
UNLABELLED_TYPES = {"hidden", "submit", "button", "reset", "image"}


class Audit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []
        self.ids: dict[str, int] = {}
        self.label_for: set[str] = set()
        self.controls: list[tuple[str, dict, bool]] = []
        self.h1 = 0
        self.lang = ""
        self.title = ""
        self.in_title = False
        self.label_depth = 0
        self.skip_link = False
        self.open: list[dict] = []  # links/buttons collecting their text

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if "id" in a:
            self.ids[a["id"]] = self.ids.get(a["id"], 0) + 1
        if tag == "html":
            self.lang = a.get("lang", "")
        elif tag == "title":
            self.in_title = True
        elif tag == "h1":
            self.h1 += 1
        elif tag == "label":
            self.label_depth += 1
            if a.get("for"):
                self.label_for.add(a["for"])
        elif tag == "img" and "alt" not in a:
            self.problems.append(f"img without alt: {a.get('src', '')[:60]}")
        elif tag in ("input", "select", "textarea"):
            if tag != "input" or a.get("type", "text") not in UNLABELLED_TYPES:
                named = bool(a.get("aria-label") or a.get("aria-labelledby") or a.get("title"))
                self.controls.append((tag, a, named or self.label_depth > 0))
        if tag == "a" and a.get("href", "").startswith("#main"):
            self.skip_link = True
        if tag in ("a", "button") and "href" in a or tag == "button":
            named = bool(a.get("aria-label") or a.get("aria-labelledby") or a.get("title"))
            self.open.append({"tag": tag, "text": "", "named": named, "attrs": a})
        if tag in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "label":
            self.label_depth = max(0, self.label_depth - 1)
        elif tag in ("a", "button") and self.open and self.open[-1]["tag"] == tag:
            item = self.open.pop()
            if not item["named"] and not item["text"].strip():
                self.problems.append(f"{tag} without an accessible name: {item['attrs']}")

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        for item in self.open:
            item["text"] += data

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def report(self) -> list[str]:
        problems = list(self.problems)
        if not self.lang:
            problems.append("<html> has no lang")
        if not self.title.strip():
            problems.append("empty <title>")
        if self.h1 != 1:
            problems.append(f"{self.h1} <h1> elements (want exactly 1)")
        if not self.skip_link:
            problems.append("no skip link to #main")
        problems += [f"duplicate id: {i}" for i, n in self.ids.items() if n > 1]
        for tag, a, labelled in self.controls:
            if not labelled and a.get("id") not in self.label_for:
                problems.append(f"{tag} without a label: name={a.get('name')}")
        return problems


def audit(html: str) -> list[str]:
    parser = Audit()
    parser.feed(html)
    return parser.report()


def test_the_checker_catches_problems():
    bad = "<html><title></title><h1>a</h1><h1>b</h1><img src=x><input name=q><a href=/></a>"
    found = " ".join(audit(bad))
    for expected in ("lang", "title", "2 <h1>", "alt", "label", "accessible name", "skip"):
        assert expected in found


PUBLIC = [
    "home:index",
    "home:about",
    "accounts:sign_in",
    "accounts:password_reset",
    "membership:request_access",
    "public:history",
    "public:articles",
    "public:recipes",
    "public:search",
]
MEMBER = [
    "home:dashboard",
    "genealogy:directory",
    "genealogy:tree",
    "genealogy:relationship",
    "genealogy:branches",
    "scrapbook:album_list",
    "scrapbook:stories_list",
    "scrapbook:kitchen_list",
    "contributions:add_to_book",
    "contributions:mine",
    "membership:invite",
    "accounts:settings",
    "printing:center",
    "handbook:index",
    "handbook:roles",
]
EDITORIAL = [
    "home:editors_desk",
    "contributions:queue",
    "membership:admin_requests",
    "membership:admin_members",
    "audit:history",
    "printing:archive",
    "publishing:desk",
    "genealogy:branch_manage",
    "genealogy:branch_new",
    "genealogy:imports",
    "genealogy:duplicates",
]


def _url(name):
    try:
        return reverse(name)
    except Exception:  # noqa: BLE001 - a renamed route should fail clearly below
        pytest.fail(f"Unknown route {name}")


@pytest.mark.parametrize("name", PUBLIC)
def test_public_pages(client, family, name):
    response = client.get(_url(name))
    assert response.status_code == 200
    assert audit(response.content.decode()) == []


@pytest.mark.parametrize("name", MEMBER)
def test_member_pages(client, family, user, name):
    client.force_login(user("contributor@example.test"))
    response = client.get(_url(name))
    assert response.status_code == 200
    assert audit(response.content.decode()) == []


@pytest.mark.parametrize("name", EDITORIAL)
def test_editorial_pages(client, family, user, name):
    client.force_login(user("admin@example.test"))
    response = client.get(_url(name))
    assert response.status_code == 200
    assert audit(response.content.decode()) == []


def test_person_page_and_tree_views(client, family, user, person):
    client.force_login(user("contributor@example.test"))
    harold = person("Harold Whitlow").pk
    pages = [reverse("genealogy:person", args=[harold])] + [
        f"{reverse('genealogy:tree')}?person={harold}&view={v}"
        for v in ("ancestors", "descendants", "family")
    ]
    for url in pages:
        assert audit(client.get(url).content.decode()) == [], url
