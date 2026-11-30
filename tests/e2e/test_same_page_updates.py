"""ADR-0006: searching, adding and filtering update the page in place — no reload, no jump."""

import re

import pytest
from playwright.sync_api import Page, expect

from seed.datasets import DEV_PASSWORD

from .test_sign_in import sign_in

pytestmark = pytest.mark.e2e


def test_circle_editor_keeps_place_and_typing(page: Page, seeded_site):
    sign_in(page, seeded_site, "admin@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/editorial/circles/new/")
    page.get_by_label("Name").fill("A fictional test circle")
    page.evaluate("window.__marker = 1")
    find = page.get_by_label("Find an ancestor to anchor the circle")
    find.scroll_into_view_if_needed()
    before = page.evaluate("window.scrollY")
    find.fill("okafor")
    find.press("Enter")
    add = page.get_by_role("button", name="Add").first
    expect(add).to_be_visible()
    assert page.evaluate("window.__marker") == 1  # same document: no reload
    assert abs(page.evaluate("window.scrollY") - before) < 5
    expect(page.get_by_label("Name")).to_have_value("A fictional test circle")
    add.click()
    expect(page.get_by_role("button", name="Remove")).to_be_visible()
    assert page.evaluate("window.__marker") == 1


def test_directory_search_updates_in_place_and_back_works(page: Page, seeded_site):
    sign_in(page, seeded_site, "relative@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/people/")
    page.evaluate("window.__marker = 1")
    page.get_by_label("Name").fill("brennan")
    page.get_by_role("button", name="Search").click()
    expect(page).to_have_url(re.compile(r"/family/people/\?q=brennan"))
    expect(page.locator(".people-list")).to_contain_text("Brennan")
    assert page.evaluate("window.__marker") == 1
    page.go_back()
    expect(page).to_have_url(f"{seeded_site}/family/people/")
