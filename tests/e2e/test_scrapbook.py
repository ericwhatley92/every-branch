"""SPEC §47 "Family Contributions" 1–6 in a real browser."""

import io

import pytest
from PIL import Image
from playwright.sync_api import Page, expect

from seed.datasets import DEV_PASSWORD

from .test_sign_in import sign_in

pytestmark = pytest.mark.e2e


def jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (400, 300), (140, 110, 80)).save(out, "JPEG")
    return out.getvalue()


def test_photo_memory_and_recipe(page: Page, seeded_site):
    sign_in(page, seeded_site, "contributor@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/album/add/")
    page.get_by_label("Choose a photo or scan").set_input_files(
        {"name": "barn.jpg", "mimeType": "image/jpeg", "buffer": jpeg()}
    )
    page.get_by_label("Caption").fill("The old barn")
    page.get_by_label("When was it taken or made?").fill("about 1950")
    page.get_by_role("button", name="Add to our book").click()
    expect(page.get_by_role("heading", name="The old barn")).to_be_visible()
    expect(page.locator("figure img")).to_be_visible()

    # Another member identifies someone in it.
    page.get_by_role("button", name="Sign out").click()
    sign_in(page, seeded_site, "relative@example.test", DEV_PASSWORD)
    page.goto(f"{seeded_site}/family/album/")
    page.get_by_role("link", name="The old barn").click()
    page.get_by_placeholder("Find a relative in the archive").fill("harold")
    page.get_by_role("button", name="Find").first.click()
    page.get_by_role("button", name="Harold Whitlow").click()
    expect(page.get_by_text("Suggested by Casey Hale")).to_be_visible()

    # A memory and a recipe appear straight away.
    page.goto(f"{seeded_site}/family/stories/add/")
    page.get_by_label("Give it a title").fill("The barn dance")
    page.get_by_label("Tell it in your own words").fill("Everyone came, even the Okafors.")
    page.get_by_role("button", name="Add to our book").click()
    expect(page.get_by_text("not a checked historical record")).to_be_visible()

    page.goto(f"{seeded_site}/family/kitchen/add/")
    page.get_by_label("Recipe name").fill("Barn Dance Punch")
    page.get_by_label("Ingredients").fill("Cider\nGinger ale")
    page.get_by_label("How to make it").fill("Mix in a big bowl.")
    page.get_by_role("button", name="Add to our book").click()
    page.get_by_role("link", name="Print this recipe").click()
    expect(page.get_by_text("Ginger ale")).to_be_visible()
