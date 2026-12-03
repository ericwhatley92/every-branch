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


def test_hourglass_shows_ancestors_descendants_and_siblings(family, viewer, person):
    from everybranch.genealogy.tree import build_tree

    v = viewer("historian@example.test")
    lily, owen = person("Lily Whitlow"), person("Owen Whitlow")
    tree = build_tree(v, lily, "hourglass", 3)
    assert tree.nodes[0].ref.id == str(lily.pk)  # the focal person comes first
    sibling_ids = [s.ref.id for s in tree.siblings]
    assert str(owen.pk) in sibling_ids
    focal, brother = tree.nodes[0], next(s for s in tree.siblings if s.ref.id == str(owen.pk))
    assert brother.y == focal.y and brother.x > focal.x  # same row, younger to the right
    parents = tree.up_root.children
    assert parents and all(p.y < focal.y for p in parents)  # ancestors above
    assert min(n.x for n in tree.nodes) >= 0 and max(n.x for n in tree.nodes) < tree.width


def test_descendant_views_offer_add_a_child_boxes_and_they_can_be_hidden(family, viewer, person):
    from everybranch.genealogy.tree import build_tree

    v = viewer("historian@example.test")
    harold = person("Harold Whitlow")
    tree = build_tree(v, harold, "descendants", 2, editable=True)
    child_gaps = [n for n in tree.nodes if n.kind == "gap"]
    assert child_gaps and all(g.relationship == "child" for g in child_gaps)
    assert build_tree(v, harold, "descendants", 2, editable=True, gaps=False).gaps == 0
    assert build_tree(v, harold, "hourglass", 2, editable=True, gaps=False).gaps == 0


def test_default_view_is_the_hourglass_and_the_box_switch_is_remembered(as_user, family, person):
    client = as_user("historian@example.test")
    lily = person("Lily Whitlow")
    page = client.get(f"{TREE}?person={lily.pk}").content.decode()
    assert "ancestors &amp; descendants" in page and "data-gap" in page
    assert "data-gap" not in client.get(f"{TREE}?person={lily.pk}&add_boxes=0").content.decode()
    assert "data-gap" not in client.get(f"{TREE}?person={lily.pk}").content.decode()  # remembered
    assert "data-gap" in client.get(f"{TREE}?person={lily.pk}&add_boxes=1").content.decode()


def test_hourglass_list_view_has_ancestors_siblings_and_descendants(as_user, family, person):
    client = as_user("historian@example.test")
    lily = person("Lily Whitlow")
    page = client.get(f"{TREE}?person={lily.pk}&view=hourglass&format=list").content.decode()
    assert "<h2>Ancestors</h2>" in page and "<h2>Brothers and sisters</h2>" in page
    assert "Owen" in page


@pytest.mark.parametrize("view", ["hourglass", "ancestors", "descendants", "cousins"])
@pytest.mark.parametrize("who", ["Harold Whitlow", "Lily Whitlow"])
def test_no_two_boxes_overlap(family, viewer, person, view, who):
    from everybranch.genealogy.tree import BOX_W, build_tree

    v = viewer("historian@example.test")
    tree = build_tree(v, person(who), view, 3, editable=True)
    spots = [(round(n.x), round(n.y)) for n in tree.nodes]
    assert len(spots) == len(set(spots))
    for row in {y for _, y in spots}:
        xs = sorted(x for x, y in spots if y == row)
        assert all(b - a >= BOX_W for a, b in zip(xs, xs[1:], strict=False))


# --- partners and the aunts, uncles & cousins view ----------------------------------------
def test_partners_get_their_own_boxes_and_can_be_switched_off(family, viewer, person):
    from everybranch.genealogy.models import Union
    from everybranch.genealogy.tree import build_tree

    harold = person("Harold Whitlow")
    spouses = {
        str(u.partner_b_id if u.partner_a_id == harold.pk else u.partner_a_id)
        for u in Union.objects.filter(partner_a=harold) | Union.objects.filter(partner_b=harold)
    }
    v = viewer("historian@example.test")
    tree = build_tree(v, harold, "hourglass", 2, editable=True)
    boxes = [n for n in tree.nodes if n.is_partner]
    assert spouses <= {n.ref.id for n in boxes}
    assert all(n.can_edit for n in boxes)  # selectable and editable like anyone else
    assert any(e.get("partner") for e in tree.edges)
    off = build_tree(v, harold, "hourglass", 2, editable=True, partners=False)
    assert not any(n.is_partner for n in off.nodes)


def test_a_parents_other_partner_appears_in_the_ancestors(family, viewer, person):
    """A step-parent (a parent's partner who isn't this person's parent) gets a box."""
    from everybranch.genealogy.models import ParentChild, Person, PersonName, Union
    from everybranch.genealogy.tree import build_tree

    lily = person("Lily Whitlow")
    parent = ParentChild.objects.filter(child=lily).select_related("parent").first().parent
    step = Person.objects.create(living_status="deceased", display_name="Opal Stepford")
    PersonName.objects.create(person=step, given="Opal", surname="Stepford", is_preferred=True)
    Union.objects.create(partner_a=parent, partner_b=step)
    tree = build_tree(viewer("historian@example.test"), lily, "ancestors", 2, editable=True)
    assert any(n.is_partner and n.ref.id == str(step.pk) for n in tree.nodes)


def test_cousins_view_shows_aunts_uncles_and_cousins(family, viewer, person, as_user):
    from everybranch.genealogy import graph
    from everybranch.genealogy.tree import build_tree

    lily = person("Lily Whitlow")
    tree = build_tree(viewer("historian@example.test"), lily, "cousins", 3, editable=True)
    shown = {n.ref.id for n in tree.nodes if n.ref}
    assert tree.nodes[0].ref.id == str(lily.pk)  # the focal person comes first
    parents = [lk.parent_id for lk in graph.parent_links([lily.pk])]
    grandparents = [lk.parent_id for lk in graph.parent_links(parents)]
    aunts_uncles = {lk.child_id for lk in graph.child_links(grandparents)} - set(parents)
    cousins = {lk.child_id for lk in graph.child_links(aunts_uncles)}
    assert {str(p) for p in parents} <= shown
    assert {str(p) for p in aunts_uncles | cousins} <= shown
    # Each side is labelled in the list version.
    page = (
        as_user("historian@example.test")
        .get(f"{TREE}?person={lily.pk}&view=cousins&format=list")
        .content.decode()
    )
    assert "'s family</h2>" in page
