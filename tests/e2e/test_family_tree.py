"""SPEC §47 "Family Tree": find a relative, read their life page, explore the tree."""

import re

import pytest
from playwright.sync_api import Page, expect

from seed.datasets import DEV_PASSWORD

from .test_sign_in import sign_in

pytestmark = pytest.mark.e2e


def test_member_finds_a_relative_and_explores_the_tree(page: Page, seeded_site):
    sign_in(page, seeded_site, "relative@example.test", DEV_PASSWORD)
    page.get_by_role("link", name="People", exact=True).first.click()
    page.get_by_label("Name").fill("margaret")
    page.get_by_role("button", name="Search").click()
    page.get_by_role("link", name="Margaret Brennan").click()

    # Shown with her nickname.
    expect(page.get_by_role("heading", level=1)).to_have_text("Margaret “Maggie” Brennan")
    expect(page.get_by_text("Other records disagree")).to_be_visible()
    page.get_by_text("Evidence (2)").first.click()  # census supports, headstone contradicts
    expect(page.get_by_text("1910 U.S. Census").first).to_be_visible()

    page.get_by_role("link", name="See in the family tree").click()
    expect(page.locator("svg.tree-svg")).to_be_visible()
    page.get_by_label("Descendants", exact=True).check()
    page.get_by_role("button", name="Update").click()
    expect(page.locator("svg.tree-svg")).to_contain_text("Harold Whitlow")

    page.get_by_role("link", name="Show this tree as a list").click()
    expect(page.locator(".tree-list")).to_contain_text("Dorothy Whitlow")


def test_tree_selects_people_in_place_and_fills_a_gap(page: Page, seeded_site):
    sign_in(page, seeded_site, "contributor@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/tree/?q=harold&view=ancestors")
    page.get_by_role("link", name="Harold Whitlow").first.click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Harold Whitlow's family")
    page.locator("#generations").select_option("8")
    expect(page).to_have_url(re.compile("generations=8"))

    # Selecting a box opens the panel; the page does not reload.
    page.evaluate("window.__marker = 1")
    page.locator("a[data-person]").nth(1).dispatch_event("click")
    panel = page.locator("[data-tree-panel]")
    expect(panel).to_be_visible()
    assert page.evaluate("window.__marker") == 1

    # Fill a missing parent from a gap box.
    page.locator("a[data-gap]").first.dispatch_event("click")
    dialog = page.locator("dialog[data-quick-add]")
    expect(dialog).to_be_visible()
    dialog.get_by_label("First name").fill("Testa")
    dialog.get_by_label("Surname at birth").fill("Quayleford")
    dialog.get_by_role("button", name="Add to the tree").click()
    expect(dialog).to_be_hidden()
    expect(page.locator(".tree-node--pending")).to_contain_text("Testa Quayleford")
    assert page.evaluate("window.__marker") == 1


def test_historian_adds_a_middle_name_from_the_tree(page: Page, seeded_site):
    sign_in(page, seeded_site, "historian@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/tree/?q=harold&view=ancestors")
    page.get_by_role("link", name="Harold Whitlow").first.click()
    page.locator("a[data-person]", has_text="Harold Whitlow").first.dispatch_event("click")
    panel = page.locator("[data-tree-panel]")
    panel.get_by_text("Edit details").click()
    expect(panel.get_by_label("First name(s)")).to_have_value("Harold")
    expect(panel.get_by_label("Approve now")).to_be_checked()  # the default for historians
    panel.get_by_label("Middle name(s)").fill("Ernest")
    panel.get_by_role("button", name="Save changes").click()
    expect(page.locator("svg.tree-svg")).to_contain_text("Harold Ernest Whitlow")


def test_double_click_centres_the_tree(page: Page, seeded_site):
    sign_in(page, seeded_site, "historian@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/tree/?q=harold&view=ancestors")
    page.get_by_role("link", name="Harold Whitlow").first.click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Harold Whitlow's family")
    other = page.locator("a[data-person]").nth(1)
    name = other.get_attribute("data-name")
    other.dispatch_event("dblclick")
    expect(page.get_by_role("heading", level=1)).to_have_text(f"{name}'s family")


def test_children_outside_the_circle_stay_private(page: Page, seeded_site):
    sign_in(page, seeded_site, "cousin@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/people/?q=mia")
    expect(page.get_by_role("status")).to_contain_text("0 people")


def test_add_parent_dialog_shows_only_what_is_needed(page: Page, seeded_site):
    from everybranch.genealogy.models import ParentChild, Person, PersonName, Union

    harold = Person.objects.get(display_name="Harold Whitlow")
    union = (
        Union.objects.filter(partner_a=harold).first()
        or Union.objects.filter(partner_b=harold).first()
    )
    partner = union.partner_b if union.partner_a_id == harold.pk else union.partner_a
    kid = Person.objects.create(living_status="deceased", display_name="Ivo Whitlow")
    PersonName.objects.create(person=kid, given="Ivo", surname="Whitlow", is_preferred=True)
    ParentChild.objects.create(parent=harold, child=kid)

    sign_in(page, seeded_site, "historian@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/tree/?person={kid.pk}")
    page.locator("a[data-person]", has_text="Ivo").first.dispatch_event("click")
    page.locator("[data-tree-panel] [data-add=parent]").click()
    dialog = page.locator("dialog[data-quick-add]")
    expect(dialog).to_be_visible()

    # Only what applies: no death date for someone living; no married name for a man.
    expect(dialog.get_by_label("Died")).to_be_visible()
    dialog.get_by_label("Living?").select_option("living")
    expect(dialog.get_by_label("Died")).to_be_hidden()
    dialog.get_by_label("Sex").select_option("male")
    expect(dialog.get_by_label("Married surname")).to_be_hidden()

    # Someone already in the tree: the new-person fields go away.
    choice = dialog.get_by_label("Already in the tree?")
    expect(choice).to_be_visible()
    choice.select_option(str(partner.pk))
    expect(dialog.get_by_label("First name")).to_be_hidden()
    dialog.get_by_role("button", name="Connect").click()
    expect(dialog).to_be_hidden()
    assert ParentChild.objects.filter(parent=partner, child=kid).exists()


def test_selecting_a_person_does_not_move_the_tree(page: Page, seeded_site):
    """The side panel narrows the diagram; boxes must stay under the pointer, or a
    double-click lands on the wrong spot."""
    page.set_viewport_size({"width": 1600, "height": 1000})
    sign_in(page, seeded_site, "historian@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/tree/?q=harold")
    page.get_by_role("link", name="Harold Whitlow").first.click()
    box = page.locator(".tree-node--focal a[data-person]")  # always in view
    box.scroll_into_view_if_needed()
    before = box.bounding_box()
    box.click()
    expect(page.locator("[data-tree-panel]")).to_be_visible()
    after = box.bounding_box()
    assert abs(after["x"] - before["x"]) < 2 and abs(after["y"] - before["y"]) < 2
    assert abs(after["width"] - before["width"]) < 2
