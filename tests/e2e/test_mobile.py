"""Phone-sized screens: a folding menu, compact tree options and a bottom-sheet panel."""

import pytest
from playwright.sync_api import Page, expect

from seed.datasets import DEV_PASSWORD

from .test_sign_in import sign_in

pytestmark = pytest.mark.e2e


@pytest.fixture
def phone(page: Page):
    page.set_viewport_size({"width": 375, "height": 812})
    return page


def test_menu_folds_on_phones(phone: Page, seeded_site):
    sign_in(phone, seeded_site, "relative@example.test", DEV_PASSWORD)
    phone.goto(f"{seeded_site}/family/")
    sign_out = phone.get_by_role("button", name="Sign out")
    expect(sign_out).to_be_hidden()
    phone.locator(".site-menu__toggle").click()
    expect(sign_out).to_be_visible()
    expect(phone.get_by_role("link", name="Our Family")).to_be_visible()


def test_tree_on_a_phone(phone: Page, seeded_site):
    sign_in(phone, seeded_site, "relative@example.test", DEV_PASSWORD)
    phone.goto(f"{seeded_site}/family/tree/?view=descendants")
    # Options are summarised in one line; the tree is on the first screen.
    expect(phone.locator(".tree-options__summary")).to_contain_text("Showing: descendants")
    expect(phone.locator("#generations")).to_be_hidden()
    box = phone.locator("svg.tree-svg").bounding_box()
    assert box and box["y"] < 812
    phone.locator("a[data-person]").first.dispatch_event("click")
    panel = phone.locator("[data-tree-panel]")
    expect(panel).to_be_visible()
    assert panel.bounding_box()["height"] < 812 * 0.6  # a sheet, not a full-screen cover
