"""Profile, directory, tree and branch pages — including what must NOT appear."""

import re

import pytest
from django.urls import reverse

DIRECTORY = reverse("genealogy:directory")
TREE = reverse("genealogy:tree")


def profile_url(p):
    return reverse("genealogy:person", args=[p.pk])


@pytest.fixture
def as_user(client, user):
    def login(email):
        client.force_login(user(email))
        return client

    return login


def text(response) -> str:
    """The page's main content: the header and footer (with its "Privacy" link) left out."""
    html = response.content.decode()
    start, end = html.find("<main"), html.rfind("</main>")
    return html[start:end] if start != -1 and end != -1 else html


# --- access ---------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["genealogy:directory", "genealogy:tree", "genealogy:branches"])
def test_anonymous_visitors_are_sent_to_sign_in(client, family, name):
    response = client.get(reverse(name))
    assert response.status_code == 302


def test_anonymous_cannot_open_a_profile(client, family, person):
    assert client.get(profile_url(person("Josiah Whitlow"))).status_code == 302


def test_admin_without_member_role_cannot_browse(client, make_user, family, person):
    from everybranch.policy import Role

    client.force_login(make_user(Role.ADMIN))
    assert client.get(profile_url(person("Josiah Whitlow"))).status_code == 403


# --- profiles ---------------------------------------------------------------------------
def test_historical_profile_shows_timeline_evidence_and_family(as_user, family, person):
    page = text(as_user("relative@example.test").get(profile_url(person("Josiah Whitlow"))))
    assert "March 12, 1848" in page
    assert "Whitlow Family Bible" in page
    assert "Ashford Hill Cemetery" in page and "plot 14" in page
    assert "Samuel Whitlow" in page  # child
    assert "Verified" in page


def test_conflicting_birth_claims_are_both_shown(as_user, family, person):
    page = text(as_user("relative@example.test").get(profile_url(person("Margaret Brennan"))))
    assert "1901" in page and "May 14, 1903" in page
    assert "Other records disagree" in page
    assert "Disputed" in page
    assert "Contradicts this" in page
    assert "Maggie" in page  # nickname


def test_child_outside_circle_is_not_found(as_user, family, person):
    response = as_user("cousin@example.test").get(profile_url(person("Mia Hale")))
    assert response.status_code == 404


def test_child_in_circle_shows_first_name_only(as_user, family, person):
    page = text(as_user("cousin@example.test").get(profile_url(person("Lily Whitlow"))))
    assert re.search(r"<h1>\s*Lily\s*</h1>", page)
    assert "2015" not in page
    assert "Lily Whitlow" not in page


def test_living_adult_outside_circle_shows_basics_only(as_user, family, person):
    page = text(as_user("cousin@example.test").get(profile_url(person("Casey Hale"))))
    assert "Casey Hale" in page and "Born 1975" in page
    assert "Fairhaven" not in page  # birthplace hidden
    assert "Life timeline" not in page
    assert "Private" in page  # Mia appears only as a placeholder
    assert "Mia" not in page


def test_parent_sees_own_child_in_full(as_user, family, person):
    page = text(as_user("relative@example.test").get(profile_url(person("Mia Hale"))))
    assert "Mia Hale" in page and "2012" in page


def test_restricted_fact_hidden_from_members_but_shown_to_reviewers(as_user, family, person):
    daniel = person("Daniel Whitlow")
    member_page = text(as_user("relative@example.test").get(profile_url(daniel)))
    assert "Adopted as an infant" not in member_page
    assert "Adoption decree" not in member_page
    reviewer_page = text(as_user("historian@example.test").get(profile_url(daniel)))
    assert "Adopted as an infant" in reviewer_page
    assert "Adoption decree" in reviewer_page
    assert "Restricted" in reviewer_page


def test_unverified_relationship_is_labelled(as_user, family, person):
    page = text(as_user("relative@example.test").get(profile_url(person("Joseph Okafor"))))
    assert "Isaac Okafor" in page
    assert "Unverified" in page


def test_relationship_labels(as_user, family, person):
    client = as_user("historian@example.test")
    walter = text(client.get(profile_url(person("Walter Whitlow"))))
    assert "Half-sibling" in walter
    robert = text(client.get(profile_url(person("Robert Whitlow"))))
    assert "Adoptive sibling" in robert  # Daniel
    assert "Step-parent" in robert  # Ellen, through marriage
    harold = text(client.get(profile_url(person("Harold Whitlow"))))
    assert "divorced" in harold
    assert "adoptive" in harold


# --- directory & search --------------------------------------------------------------------
def test_directory_lists_only_what_viewer_may_see(as_user, family):
    page = text(as_user("cousin@example.test").get(DIRECTORY))
    assert "Mia" not in page
    assert "Lily Whitlow" not in page and ">Lily<" in page
    assert "Josiah Whitlow" in page


def test_search_does_not_leak_through_hidden_names(as_user, family):
    cousin = as_user("cousin@example.test")
    # Lily is visible to Ngozi by first name only; her surname must not match.
    assert ">Lily<" not in text(cousin.get(DIRECTORY, {"q": "lily whitlow"}))
    assert ">Lily<" in text(cousin.get(DIRECTORY, {"q": "lily"}))
    # Linda's married name (Hale) is hidden at BASIC, so it can't be searched.
    assert "Linda Whitlow" not in text(cousin.get(DIRECTORY, {"q": "hale linda"}))
    # Mia is a placeholder: no search finds her, and the count reflects that.
    page = text(cousin.get(DIRECTORY, {"q": "mia"}))
    assert "0 people" in page


def test_maiden_and_married_names_are_searchable_with_full_access(as_user, family):
    page = text(as_user("relative@example.test").get(DIRECTORY, {"q": "linda hale"}))
    assert "Linda Whitlow" in page
    page = text(as_user("relative@example.test").get(DIRECTORY, {"q": "maggie"}))
    assert "Margaret Brennan" in page and "Maggie Brennan" in page  # incl. possible duplicate


def test_birth_year_filter_ignores_people_whose_year_is_hidden(as_user, family):
    page = text(as_user("cousin@example.test").get(DIRECTORY, {"born_from": "2010"}))
    assert ">Lily<" not in page
    page = text(as_user("relative@example.test").get(DIRECTORY, {"born_from": "2010"}))
    assert "Mia Hale" in page


def test_identical_names_are_both_listed(as_user, family):
    page = text(as_user("relative@example.test").get(DIRECTORY, {"q": "john hale"}))
    assert page.count(">John Hale<") == 2


def test_place_filter(as_user, family):
    page = text(as_user("relative@example.test").get(DIRECTORY, {"place": "kilcarra"}))
    assert "Patrick Brennan" in page and "Josiah Whitlow" not in page


def test_branch_filter_and_pages(as_user, family):
    client = as_user("cousin@example.test")
    page = text(client.get(DIRECTORY, {"branch": "okafor-family"}))
    assert "Joseph Okafor" in page and "Josiah Whitlow" not in page
    branch = text(client.get(reverse("genealogy:branch", args=["whitlows-of-ashford"])))
    assert "Josiah Whitlow" in branch and "Mia" not in branch
    listing = text(client.get(reverse("genealogy:branches")))
    assert "Resting at Ashford Hill" in listing


# --- tree ------------------------------------------------------------------------------
def test_tree_defaults_to_the_viewers_own_person(as_user, family):
    page = text(as_user("contributor@example.test").get(TREE))
    assert "Priya Lindqvist" in page and "<svg" in page


def test_descendant_tree_shows_private_placeholder_not_child(as_user, family, person):
    page = text(
        as_user("cousin@example.test").get(
            TREE, {"person": person("Casey Hale").pk, "view": "descendants"}
        )
    )
    assert "tree-node--private" in page
    assert "Mia" not in page


def test_ancestor_tree_marks_uncertain_and_can_hide_it(as_user, family, person):
    client = as_user("relative@example.test")
    joseph = person("Joseph Okafor").pk
    page = text(client.get(TREE, {"person": joseph, "view": "ancestors"}))
    assert "Isaac Okafor" in page and "tree-edge--uncertain" in page
    page = text(client.get(TREE, {"person": joseph, "view": "ancestors", "certain_only": "1"}))
    assert "Isaac Okafor" not in page


def test_pedigree_collapse_is_shown_once_with_a_reference(family, viewer, person):
    from everybranch.genealogy.tree import build_tree

    tree = build_tree(viewer("relative@example.test"), person("Harold Whitlow"), "ancestors", 6)
    owens = [n for n in tree.nodes if n.ref.name == "Owen Brennan"]
    assert len(owens) == 2
    assert sum(1 for n in owens if n.duplicate_of) == 1


def test_generation_depth_is_bounded(family, viewer, person):
    from everybranch.genealogy.tree import build_tree

    v = viewer("relative@example.test")
    one = build_tree(v, person("Lily Whitlow"), "ancestors", 1)
    assert {n.generation for n in one.nodes} == {0, 1}
    assert any(n.has_more for n in one.nodes)
    huge = build_tree(v, person("Lily Whitlow"), "ancestors", 99)
    assert huge.generations == 8


def test_list_and_family_views_render(as_user, family, person):
    client = as_user("relative@example.test")
    rowan = person("Rowan Whitlow").pk
    listing = text(client.get(TREE, {"person": rowan, "view": "ancestors", "format": "list"}))
    assert "tree-list" in listing and "Grace Okafor" in listing
    fam = text(client.get(TREE, {"person": rowan, "view": "family"}))
    assert "Priya Lindqvist" in fam
    # Lily is a child outside Casey's own household: first name only, even here.
    assert ">Lily<" in fam and "Lily Whitlow" not in fam


def test_tree_for_hidden_focal_person_is_not_found(as_user, family, person):
    response = as_user("cousin@example.test").get(TREE, {"person": person("Mia Hale").pk})
    assert response.status_code == 404


def test_tree_search_respects_privacy(as_user, family):
    page = text(as_user("cousin@example.test").get(TREE, {"q": "mia"}))
    assert "No one matches" in page
