"""Performance budgets (slice 7): pages must not slow down as the family grows.

The family is the minimal dataset plus generated fictional relatives. The budgets are query
counts, which are stable across machines; the important property is that they don't grow with
the number of people (no N+1 queries). Larger runs: ``make seed DATASET=large`` / ``stress``.
"""

import time

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from everybranch.genealogy.models import Person

pytestmark = pytest.mark.slow


@pytest.fixture
def big_family(family):
    """The minimal family plus 400 generated fictional relatives (rolled back after the test)."""
    from everybranch.genealogy.services import recompute_coverage, refresh_all
    from seed.builder import Builder
    from seed.family_generated import generate

    builder = Builder()
    builder.people["owen_b"] = Person.objects.get(display_name="Owen Brennan")
    builder.people["mary_d"] = Person.objects.get(display_name="Mary Doyle")
    generate(builder, 400)
    refresh_all()
    recompute_coverage()
    assert Person.objects.count() > 400


def _queries(client, url):
    with CaptureQueriesContext(connection) as ctx:
        start = time.perf_counter()
        response = client.get(url)
        elapsed = time.perf_counter() - start
    assert response.status_code == 200, url
    return len(ctx.captured_queries), elapsed


BUDGETS = {  # url builder -> max queries
    "dashboard": (lambda p: reverse("home:dashboard"), 40),
    "directory": (lambda p: reverse("genealogy:directory"), 25),
    "directory search": (lambda p: reverse("genealogy:directory") + "?q=brennan", 25),
    "person": (lambda p: reverse("genealogy:person", args=[p.pk]), 60),
    "ancestors": (
        lambda p: f"{reverse('genealogy:tree')}?person={p.pk}&view=ancestors&generations=8",
        60,
    ),
    "descendants": (
        lambda p: f"{reverse('genealogy:tree')}?person={p.pk}&view=descendants&generations=6",
        60,
    ),
    "family": (lambda p: f"{reverse('genealogy:tree')}?person={p.pk}&view=family", 60),
    "branch": (lambda p: reverse("genealogy:branch", args=["brennans-of-kilcarra"]), 30),
    "public search": (lambda p: reverse("public:search") + "?q=brennan", 25),
}


def test_pages_and_tree_stay_within_budget_on_a_large_family(client, big_family, user, viewer):
    # One test, so the 400-person family is built once rather than once per page.
    from everybranch.genealogy.tree import MAX_NODES, build_tree

    client.force_login(user("contributor@example.test"))
    owen = Person.objects.get(display_name="Owen Brennan")
    over = []
    for name, (url_for, budget) in BUDGETS.items():
        count, elapsed = _queries(client, url_for(owen))
        if count > budget:
            over.append(f"{name}: {count} queries (budget {budget})")
        if elapsed >= 5:
            over.append(f"{name}: {elapsed:.1f}s")
    assert not over, over

    tree = build_tree(viewer("contributor@example.test"), owen, "descendants", 6, editable=True)
    assert len(tree.nodes) <= MAX_NODES + 50  # partners/gaps never explode the diagram
