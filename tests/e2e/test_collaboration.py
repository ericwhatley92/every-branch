"""SPEC §47 "Genealogy Collaboration" in a real browser."""

import pytest
from playwright.sync_api import Page, expect

from seed.datasets import DEV_PASSWORD

from .test_sign_in import sign_in

pytestmark = pytest.mark.e2e


def test_member_suggests_and_reviewer_approves_a_correction(page: Page, seeded_site):
    sign_in(page, seeded_site, "contributor@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/people/?q=ada+whitlow")
    page.get_by_role("link", name="Ada Whitlow").click()
    page.get_by_role("link", name="Suggest a correction").first.click()

    page.get_by_label("When?").fill("June 1876")
    page.get_by_label("How do you know?").fill("Her christening card gives June 1876.")
    page.get_by_label("Or describe the source").fill("Christening card, St. Mark's (fictional)")
    page.get_by_role("button", name="Send for review").click()
    expect(page.get_by_text("A family historian will review this")).to_be_visible()

    page.get_by_role("button", name="Sign out").click()
    sign_in(page, seeded_site, "historian@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/editorial/review/")
    page.get_by_role("link", name="Correction to Ada Whitlow's birth").click()
    expect(page.get_by_text("The archive says now")).to_be_visible()
    page.get_by_role("button", name="Approve").first.click()
    expect(page.get_by_text("Approved and added to the archive")).to_be_visible()

    page.goto(f"{seeded_site}/family/people/?q=ada+whitlow")
    page.get_by_role("link", name="Ada Whitlow").click()
    expect(page.get_by_text("June 1876").first).to_be_visible()
    expect(page.get_by_text("Other records disagree")).to_be_visible()
