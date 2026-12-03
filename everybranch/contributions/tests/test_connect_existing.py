"""Adding a parent, child or partner who's already in the tree: "+ Parent" / "+ Child" lead to
the connect page with the relationship already chosen, so only the other person is searched."""

import re

import pytest
from django.urls import reverse

from everybranch.contributions.models import Op, ProposedChange


@pytest.fixture
def two(family, person):
    """Two fictional people with no recorded link between them."""
    return person("Grace Okafor"), person("Walter Whitlow")


def connect(pk, **query):
    url = reverse("contributions:connect", args=[pk])
    return url + ("?" + "&".join(f"{k}={v}" for k, v in query.items()) if query else "")


def test_adding_a_parent_asks_for_the_parent_and_keeps_the_choice(client, two, user):
    grace, walter = two
    client.force_login(user("historian@example.test"))
    page = client.get(connect(grace.pk, relation="child_of", q="Walter")).content.decode()
    assert "Find Grace Okafor&#x27;s parent" in page or "Find Grace Okafor's parent" in page
    assert '<input type="hidden" name="relation" value="child_of">' in page
    assert f"?other={walter.pk}&amp;relation=child_of" in page  # the search result keeps it

    chosen = client.get(connect(grace.pk, other=walter.pk, relation="child_of")).content.decode()
    assert re.search(r'<input[^>]*value="child_of"[^>]*checked', chosen)
    assert "relation=child_of" in chosen  # "choose someone else" keeps it too


def test_connecting_from_add_a_parent_makes_them_the_parent(client, two, user):
    grace, walter = two
    client.force_login(user("historian@example.test"))
    response = client.post(
        connect(grace.pk, other=walter.pk, relation="child_of"),
        {"relation": "child_of", "other": str(walter.pk), "kind": "biological", "reason": "x"},
    )
    assert response.status_code == 302
    assert ProposedChange.objects.filter(
        op=Op.ADD_PARENT_LINK,
        payload__parent_id=str(walter.pk),
        payload__child_id=str(grace.pk),
    ).exists()


def test_unknown_relation_is_ignored(client, two, user):
    grace, _ = two
    client.force_login(user("historian@example.test"))
    page = client.get(connect(grace.pk, relation="<script>")).content.decode()
    assert "Who should Grace Okafor be connected with?" in page
    assert "<script>" not in page.split("<main", 1)[1].split("</main>", 1)[0]


def test_full_add_form_links_to_connecting_someone_already_here(client, two, user):
    grace, _ = two
    client.force_login(user("historian@example.test"))
    url = reverse("contributions:add_relative", args=[grace.pk])
    child = client.get(url + "?relationship=child").content.decode()
    assert connect(grace.pk, relation="parent_of").replace("&", "&amp;") in child
    assert "relation=child_of" not in child
    every = client.get(url).content.decode()
    for relation in ("child_of", "parent_of", "partner_of"):
        assert f"relation={relation}" in every


def test_tree_pop_up_has_the_connect_link(client, two, user):
    grace, _ = two
    client.force_login(user("historian@example.test"))
    page = client.get(f"/family/tree/?person={grace.pk}").content.decode()
    assert "data-connect-url=" in page and 'data-field="connect-existing"' in page
