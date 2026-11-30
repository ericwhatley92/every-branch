"""The relationship calculator: words, paths, in-laws and privacy."""

import pytest
from django.urls import reverse

from everybranch.genealogy.models import ParentChild, Visibility
from everybranch.genealogy.relationship import blood_word, relationship, sentence


class P:
    def __init__(self, sex):
        self.sex = sex


M, F, U = P("male"), P("female"), P("unknown")


@pytest.mark.parametrize(
    "b, up, down, half, word",
    [
        (M, 1, 0, False, "father"),
        (F, 2, 0, False, "grandmother"),
        (M, 3, 0, False, "great-grandfather"),
        (F, 4, 0, False, "great-great-grandmother"),
        (M, 5, 0, False, "3× great-grandfather"),
        (F, 0, 1, False, "daughter"),
        (U, 0, 3, False, "great-grandchild"),
        (M, 1, 1, False, "brother"),
        (F, 1, 1, True, "half-sister"),
        (F, 1, 2, False, "niece"),
        (M, 1, 3, False, "great-nephew"),
        (F, 2, 1, False, "aunt"),
        (M, 3, 1, False, "great-uncle"),
        (U, 2, 2, False, "first cousin"),
        (U, 2, 3, False, "first cousin once removed"),
        (U, 3, 3, False, "second cousin"),
        (U, 4, 2, False, "first cousin twice removed"),
        (U, 5, 4, False, "third cousin once removed"),
    ],
)
def test_words(b, up, down, half, word):
    assert blood_word(b, up, down, half) == word


def test_ancestor_and_path(family, viewer, person):
    v = viewer("relative@example.test")
    rel = relationship(v, person("Rowan Whitlow"), person("Harold Whitlow"))
    assert rel.word == "grandfather"
    assert [p.display_name for p in rel.up] == ["Rowan Whitlow", "Robert Whitlow", "Harold Whitlow"]


def test_cousins(family, viewer, person):
    v = viewer("admin@example.test")
    rel = relationship(v, person("Rowan Whitlow"), person("Casey Hale"))
    assert rel.word == "first cousin"
    assert rel.ancestor.display_name in ("Harold Whitlow", "Betty Hale")


def test_half_siblings_from_two_marriages(family, viewer, person):
    v = viewer("admin@example.test")
    rel = relationship(v, person("George Whitlow"), person("Walter Whitlow"))
    assert rel.word == "half-brother"


def test_spouse_and_in_laws(family, viewer, person):
    v = viewer("admin@example.test")
    assert relationship(v, person("Rowan Whitlow"), person("Priya Lindqvist")).word == "wife"
    assert (
        relationship(v, person("Priya Lindqvist"), person("Robert Whitlow")).word == "father-in-law"
    )


def test_adoption_is_noted(family, viewer, person):
    v = viewer("admin@example.test")
    rel = relationship(v, person("Daniel Whitlow"), person("Harold Whitlow"))
    assert rel.word == "father" and rel.adoptive
    text = sentence(rel, "Daniel Whitlow", "Harold Whitlow", a_is_viewer=False)
    assert text == "Harold Whitlow is Daniel Whitlow's father (through adoption)."


def test_unrelated_people(family, viewer, person):
    assert relationship(viewer("admin@example.test"), person("Mia Hale"), person("Esther")) is None


def test_restricted_links_are_not_followed(family, viewer, person):
    harold, robert = person("Harold Whitlow"), person("Robert Whitlow")
    ParentChild.objects.filter(parent=harold, child=robert).update(visibility=Visibility.RESTRICTED)
    relative = viewer("cousin@example.test")
    rel = relationship(relative, person("Rowan Whitlow"), harold)
    assert rel is None or rel.word != "grandfather"
    assert relationship(viewer("historian@example.test"), person("Rowan Whitlow"), harold)


def test_life_page_says_how_you_are_related(client, family, user, person):
    client.force_login(user("contributor@example.test"))  # Priya
    page = client.get(reverse("genealogy:person", args=[person("Lily Whitlow").pk]))
    assert "Lily Whitlow is your daughter." in page.content.decode()


def test_calculator_page(client, family, user, person):
    client.force_login(user("relative@example.test"))
    url = reverse("genealogy:relationship")
    page = client.get(url, {"a": person("Rowan Whitlow").pk, "b": person("Harold Whitlow").pk})
    assert "Harold Whitlow is Rowan Whitlow" in page.content.decode()
    assert "grandfather" in page.content.decode()
