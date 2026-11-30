"""Restricted relationships stay hidden on every surface (bug hunt, slice 7).

A parent-child link or partnership marked restricted was hidden on the life page but still drawn
in the tree, printed, published and implied by siblings. These tests pin every surface.
"""

import pytest

from everybranch.genealogy.models import ParentChild, Union, Visibility
from everybranch.genealogy.relatives import relatives_of
from everybranch.genealogy.tree import build_tree
from everybranch.policy.people import RelationshipFilter


@pytest.fixture
def hidden_parent(family, person):
    """Harold's link to one of his parents, marked restricted."""
    harold = person("Harold Whitlow")
    link = ParentChild.objects.filter(child=harold, review_status="accepted").first()
    link.visibility = Visibility.RESTRICTED
    link.save()
    return harold, link


def test_tree_hides_restricted_parent_from_ordinary_members(hidden_parent, viewer):
    harold, link = hidden_parent
    tree = build_tree(viewer("relative@example.test"), harold, "ancestors", 1, editable=True)
    shown = {n.ref.id for n in tree.nodes if n.ref and n.ref.id}
    assert str(link.parent_id) not in shown


def test_reviewers_still_see_it(hidden_parent, viewer):
    harold, link = hidden_parent
    tree = build_tree(viewer("historian@example.test"), harold, "ancestors", 1)
    assert str(link.parent_id) in {n.ref.id for n in tree.nodes if n.ref}


def test_descendant_tree_hides_it_too(hidden_parent, viewer):
    harold, link = hidden_parent
    tree = build_tree(viewer("relative@example.test"), link.parent, "descendants", 1)
    assert str(harold.pk) not in {n.ref.id for n in tree.nodes if n.ref}


def test_siblings_are_not_inferred_through_a_hidden_link(hidden_parent, viewer):
    harold, link = hidden_parent
    rel = relatives_of(harold, RelationshipFilter(viewer("relative@example.test")))
    assert link.parent_id not in {lk.parent_id for lk in rel.parents}
    hidden_only = {s.person.pk for s in relatives_of(harold).siblings if s.via == [link.parent]}
    assert not hidden_only & {s.person.pk for s in rel.siblings}


def test_public_view_never_includes_restricted(hidden_parent):
    harold, link = hidden_parent
    rel = relatives_of(harold, RelationshipFilter(None))
    assert link.parent_id not in {lk.parent_id for lk in rel.parents}


def test_restricted_partnership_hidden_in_descendant_tree(family, person, viewer):
    union = Union.objects.filter(review_status="accepted").first()
    union.visibility = Visibility.RESTRICTED
    union.save()
    someone = union.partner_a
    tree = build_tree(viewer("relative@example.test"), someone, "descendants", 1)
    root = tree.nodes[0]
    assert union.partner_b.display_name not in {p.name for p in root.partners}


def test_print_scope_drops_restricted_links(hidden_parent):
    from everybranch.printing.data import parent_links

    harold, link = hidden_parent
    assert link.pk not in {lk.pk for lk in parent_links(harold)}
