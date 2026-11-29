"""SPEC §47 "Family Tree": find a relative, read their life page, explore the tree."""

import pytest
from playwright.sync_api import Page, expect

from seed.datasets import DEV_PASSWORD

from .test_sign_in import sign_in

pytestmark = pytest.mark.e2e


def test_member_finds_a_relative_and_explores_the_tree(page: Page, seeded_site):
    sign_in(page, seeded_site, "relative@example.test", DEV_PASSWORD)
    page.get_by_role("link", name="People Directory").first.click()
    page.get_by_label("Name").fill("margaret")
    page.get_by_role("button", name="Search").click()
    page.get_by_role("link", name="Margaret Brennan").click()

    expect(page.get_by_role("heading", level=1)).to_have_text("Margaret Brennan")
    expect(page.get_by_text("Other records disagree")).to_be_visible()
    page.get_by_text("Evidence (2)").first.click()  # census supports, headstone contradicts
    expect(page.get_by_text("1910 U.S. Census").first).to_be_visible()

    page.get_by_role("link", name="See in the family tree").click()
    expect(page.locator("svg.tree-svg")).to_be_visible()
    page.get_by_label("Descendants").check()
    page.get_by_role("button", name="Update").click()
    expect(page.locator("svg.tree-svg")).to_contain_text("Harold Whitlow")

    page.get_by_role("link", name="Show this tree as a list").click()
    expect(page.locator(".tree-list")).to_contain_text("Dorothy Whitlow")


def test_children_outside_the_circle_stay_private(page: Page, seeded_site):
    sign_in(page, seeded_site, "cousin@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/people/?q=mia")
    expect(page.get_by_role("status")).to_contain_text("0 people")
