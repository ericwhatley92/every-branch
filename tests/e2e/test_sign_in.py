"""Real-browser authentication journeys through the actual sign-in form (SPEC §41)."""

import re

import pytest
from playwright.sync_api import Page, expect

from seed.datasets import DEV_PASSWORD

pytestmark = pytest.mark.e2e


def sign_in(page: Page, base: str, email: str, password: str) -> None:
    page.goto(f"{base}/sign-in/")
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_load_state()


def test_member_signs_in_and_out(page: Page, seeded_site):
    page.goto(seeded_site)
    expect(page.get_by_role("heading", level=1)).to_contain_text("Every branch belongs")

    sign_in(page, seeded_site, "contributor@example.test", DEV_PASSWORD)
    expect(page.get_by_role("heading", name="Welcome, Priya")).to_be_visible()
    expect(page.get_by_role("link", name="Editor's Desk")).to_have_count(0)

    page.get_by_role("button", name="Sign out").click()
    expect(page).to_have_url(f"{seeded_site}/")
    page.goto(f"{seeded_site}/family/")
    expect(page).to_have_url(re.compile(r"/sign-in/"))


def test_wrong_password_and_suspended_account_are_refused(page: Page, seeded_site):
    sign_in(page, seeded_site, "relative@example.test", "not-it")
    expect(page.get_by_role("alert")).to_contain_text("don't match an active account")

    sign_in(page, seeded_site, "suspended@example.test", DEV_PASSWORD)
    expect(page.get_by_role("alert")).to_be_visible()


def test_admin_reaches_audit_history(page: Page, seeded_site):
    sign_in(page, seeded_site, "admin@example.test", DEV_PASSWORD)
    page.get_by_role("link", name="Editor's Desk").first.click()
    page.get_by_role("link", name="Audit History").first.click()
    expect(page.get_by_role("heading", name="Audit History")).to_be_visible()
    expect(page.locator(".audit-item").first).to_be_visible()  # newest first, 50 per page


def test_password_reset_through_local_inbox(page: Page, seeded_site):
    page.goto(f"{seeded_site}/sign-in/")
    page.get_by_role("link", name="Forgotten your password?").click()
    page.get_by_label("Email").fill("relative@example.test")
    page.get_by_role("button", name="Send reset link").click()
    expect(page.get_by_role("heading", name="Check your email")).to_be_visible()

    page.goto(f"{seeded_site}/__dev__/inbox/")
    page.get_by_role("link", name="Reset your EveryBranch password").click()
    page.get_by_role("link", name=re.compile(r"password-reset")).click()

    new_password = "Fresh-garden-path-31"
    page.get_by_label("New password", exact=True).fill(new_password)
    page.get_by_label("New password confirmation").fill(new_password)
    page.get_by_role("button", name="Save new password").click()
    expect(page.get_by_role("heading", name="Your password has been changed")).to_be_visible()

    sign_in(page, seeded_site, "relative@example.test", new_password)
    expect(page.get_by_role("heading", name="Welcome, Casey")).to_be_visible()
