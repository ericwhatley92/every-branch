"""SPEC §47 "Registration and Invitations" in a real browser."""

import pytest
from playwright.sync_api import Page, expect

from seed.datasets import DEV_PASSWORD

from .test_sign_in import sign_in

pytestmark = pytest.mark.e2e


def test_visitor_requests_access_and_joins(page: Page, seeded_site):
    page.goto(seeded_site)
    page.get_by_role("link", name="Ask to join").click()
    page.get_by_label("Your name").fill("Morgan Brennan")
    page.get_by_label("Your email address").fill("morgan@example.test")
    page.get_by_label("How are you connected to the family?").fill(
        "Michael Brennan's great-grandson."
    )
    page.get_by_role("button", name="Send my request").click()
    expect(page.get_by_role("heading", name="Thank you")).to_be_visible()

    sign_in(page, seeded_site, "admin@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/editorial/access-requests/")
    page.get_by_role("link", name="Morgan Brennan").click()
    page.get_by_role("button", name="Approve and send invitation").click()
    expect(page.get_by_text("An invitation was emailed")).to_be_visible()
    page.get_by_role("button", name="Sign out").click()

    page.goto(f"{seeded_site}/__dev__/inbox/")
    page.get_by_role("link", name="invited you to EveryBranch").first.click()
    page.get_by_role("link", name="/join/").click()
    expect(page.get_by_role("heading", name="Welcome to the family book")).to_be_visible()
    page.get_by_label("Choose a password").fill("Quiet-river-stones-88")
    page.get_by_label("Type it again").fill("Quiet-river-stones-88")
    page.get_by_role("button", name="Create my account").click()
    expect(page.get_by_role("heading", name="Welcome, Morgan")).to_be_visible()
