"""Interactive family tree: in-place updates, gap boxes and who sees the editing tools."""

import re

import pytest
from django.urls import reverse

TREE = reverse("genealogy:tree")


@pytest.fixture
def as_user(client, user):
    def login(email):
        client.force_login(user(email))
        return client

    return login


def test_partial_returns_only_the_tree_section(as_user, family, person):
    client = as_user("relative@example.test")
    harold = person("Harold Whitlow").pk
    partial = client.get(TREE, {"person": harold, "view": "ancestors", "partial": "1"})
    body = partial.content.decode()
    assert "<svg" in body and "<html" not in body and "site-header" not in body
    full = client.get(TREE, {"person": harold, "view": "ancestors"}).content.decode()
    assert "data-tree-section" in full and "data-tree-panel" in full


def test_partial_still_applies_privacy(as_user, family, person):
    response = as_user("cousin@example.test").get(
        TREE, {"person": person("Mia Hale").pk, "partial": "1"}
    )
    assert response.status_code == 404


def test_gaps_appear_only_when_editing_and_fill_up_to_two_parents(family, viewer, person):
    from everybranch.genealogy.tree import build_tree

    v = viewer("contributor@example.test")
    harold = person("Harold Whitlow")
    assert build_tree(v, harold, "ancestors", 8).gaps == 0
    tree = build_tree(v, harold, "ancestors", 8, editable=True)
    assert tree.gaps > 0
    for node in tree.nodes:
        gaps = [c for c in node.children if c.kind == "gap"]
        if gaps:
            assert node.can_edit
            assert len(node.children) == 2
    assert all(n.ref is None for n in tree.nodes if n.kind == "gap")


def test_gap_boxes_and_dialog_render_for_contributors(as_user, family, person):
    page = as_user("contributor@example.test").get(
        TREE, {"person": person("Harold Whitlow").pk, "view": "ancestors", "generations": 8}
    )
    content = page.content.decode()
    assert "tree-node--gap" in content and "data-quick-add" in content
    assert "Approve it now" not in content  # contributors can't approve their own


def test_historians_get_approve_now(as_user, family, person):
    page = as_user("historian@example.test").get(TREE, {"person": person("Harold Whitlow").pk})
    assert "Approve it now" in page.content.decode()


def test_hidden_people_are_never_editable_nodes(family, viewer, person):
    from everybranch.genealogy.tree import build_tree
    from everybranch.policy.people import Level

    tree = build_tree(
        viewer("cousin@example.test"), person("Casey Hale"), "descendants", 3, editable=True
    )
    for node in tree.nodes:
        if node.ref is not None and node.ref.level < Level.FULL:
            assert not node.can_edit


def test_family_view_offers_to_add_a_parent_child_or_partner(client, family, person, user):
    client.force_login(user("historian@example.test"))
    lily = person("Lily Whitlow")
    page = client.get(f"/family/tree/?person={lily.pk}&view=family").content.decode()
    for rel in ("parent", "child", "partner"):
        assert f'data-relationship="{rel}"' in page
        assert f"/family/contribute/{lily.pk}/relative/?relationship={rel}" in page


def test_add_relative_form_preselects_the_chosen_relationship(client, family, person, user):
    client.force_login(user("historian@example.test"))
    lily = person("Lily Whitlow")
    page = client.get(f"/family/contribute/{lily.pk}/relative/?relationship=child").content.decode()
    child = re.search(r'<input[^>]*name="relationship"[^>]*value="child"[^>]*>', page).group(0)
    assert "checked" in child


def test_no_add_buttons_for_people_only_partly_visible(client, family, person, user):
    # A cousin sees Lily (a child outside their circle) by first name only, so can't add to her.
    client.force_login(user("cousin@example.test"))
    lily = person("Lily Whitlow")
    page = client.get(f"/family/tree/?person={lily.pk}&view=family").content.decode()
    assert "data-relationship=" not in page
