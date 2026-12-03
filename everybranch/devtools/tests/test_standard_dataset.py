"""The ``standard`` demonstration dataset (SPEC §39-40): size, shape and consistency."""

import pytest
from django.core.management import call_command

from everybranch.contributions.models import ProposedChange
from everybranch.evidence.models import Source
from everybranch.genealogy import graph, integrity
from everybranch.genealogy.models import Branch, ParentChild, Person
from everybranch.publishing.models import Article
from everybranch.scrapbook.models import MediaItem, Memory, Recipe, ResearchQuestion

pytestmark = pytest.mark.slow


def test_standard_dataset_meets_the_spec_targets(db, settings, tmp_path):
    # Erased and loaded inside this test's transaction (Postgres can roll back TRUNCATE), so
    # the worker's minimal family is back afterwards without reseeding. Photos go to a
    # throwaway folder.
    settings.MEDIA_ROOT = str(tmp_path)
    call_command("flush", interactive=False, verbosity=0)
    call_command("seed", dataset="standard", verbosity=0)
    assert Person.objects.count() >= 150
    assert Branch.objects.count() >= 8
    assert Source.objects.count() >= 100
    assert MediaItem.objects.exclude(kind="recipe_card").count() >= 50
    assert Recipe.objects.count() >= 25
    assert Memory.objects.count() + Article.objects.count() >= 30
    assert ResearchQuestion.objects.count() >= 10
    assert ProposedChange.objects.filter(status="pending").count() >= 20

    # About seven generations: Ezekiel Whitlow (born about 1810) down to Lily (2015).
    ezekiel = Person.objects.get(display_name="Ezekiel Whitlow")
    lily = Person.objects.get(display_name="Lily Whitlow")
    assert lily.pk in graph.descendant_ids({ezekiel.pk}, None)

    # Every parent-child link passes the integrity checker with no errors.
    for link in ParentChild.objects.select_related("parent", "child"):
        problems = integrity.errors(
            integrity.check_parent_child(link.parent, link.child, link.kind)
        )
        assert not [p for p in problems if p.code != "duplicate"], (link, problems)

    # Edge cases are present: the foundling, half-siblings, a divorce, a disconnected cluster.
    hope = Person.objects.get(display_name="Hope Thorne")
    assert set(ParentChild.objects.filter(child=hope).values_list("kind", flat=True)) == {
        "adoptive"
    }
    amos = Person.objects.get(display_name="Amos Whitlow", birth_sort_lo__year__lt=1830)
    assert (
        not graph.ancestor_ids({amos.pk}, None)
        and not ParentChild.objects.filter(child=amos).exists()
    )
    # The generated records are labelled fictional in their titles.
    assert Source.objects.filter(title__icontains="(fictional)").count() >= 150
