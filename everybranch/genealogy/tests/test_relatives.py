import pytest

from everybranch.genealogy.branches import member_ids
from everybranch.genealogy.models import Branch, PersonCircle
from everybranch.genealogy.relatives import classify_sibling, relatives_of


def sibling_kinds(person):
    return {s.person.display_name: s.kind for s in relatives_of(person).siblings}


@pytest.mark.parametrize(
    ("mine_blood", "mine_all", "theirs_blood", "theirs_all", "expected"),
    [
        ({1, 2}, {1, 2}, {1, 2}, {1, 2}, "full"),
        ({1}, {1}, {1}, {1}, "full"),  # only one parent known for both
        ({1, 2}, {1, 2}, {1, 3}, {1, 3}, "half"),
        ({1, 2}, {1, 2}, set(), {1, 4}, "adoptive"),
        ({1, 2}, {1, 2}, {5, 6}, {5, 6}, None),
    ],
)
def test_classify_sibling(mine_blood, mine_all, theirs_blood, theirs_all, expected):
    assert classify_sibling(mine_blood, mine_all, theirs_blood, theirs_all) == expected


def test_sibling_kinds_in_the_seeded_family(family, person):
    assert sibling_kinds(person("Walter Whitlow"))["George Whitlow"] == "half"
    robert = sibling_kinds(person("Robert Whitlow"))
    assert robert["Linda Whitlow"] == "full"
    assert robert["Daniel Whitlow"] == "adoptive"
    assert sibling_kinds(person("Samuel Whitlow"))["Ada Whitlow"] == "full"
    assert len(sibling_kinds(person("Samuel Whitlow"))) == 5  # a large family


def test_step_parents_are_inferred_through_marriage(family, person):
    steps = {p.display_name for p, _ in relatives_of(person("George Whitlow")).step_parents}
    assert steps == {"Lydia Thorne"}


def test_children_are_grouped_by_other_parent(family, person):
    groups = relatives_of(person("Harold Whitlow")).partner_groups
    by_partner = {
        g.partner.display_name: {c.child.display_name for c in g.children}
        for g in groups
        if g.partner
    }
    assert by_partner["Betty Hale"] == {"Robert Whitlow", "Linda Whitlow"}
    assert by_partner["Ellen Marsh"] == {"Daniel Whitlow"}


def test_children_without_a_recorded_other_parent(family, person):
    groups = relatives_of(person("Casey Hale")).partner_groups
    assert any(g.partner is None and g.children for g in groups)


def test_circle_coverage_follows_the_tree(family, person):
    def circles(name, **extra):
        return set(
            PersonCircle.objects.filter(person=person(name, **extra)).values_list(
                "circle__slug", flat=True
            )
        )

    assert circles("Lily Whitlow") == {"whitlow-brennan", "okafor"}
    assert circles("Priya Lindqvist") == {"whitlow-brennan", "okafor"}  # partner of Rowan
    assert circles("Mia Hale") == {"whitlow-brennan"}
    assert circles("Ngozi Okafor") == {"okafor"}
    assert circles("John Hale", summary__startswith="A different") == set()


def test_branch_membership(family, person):
    whitlows = member_ids(Branch.objects.get(slug="whitlows-of-ashford"))
    assert person("Lily Whitlow").pk in whitlows
    assert person("Priya Lindqvist").pk in whitlows  # partner
    assert person("Joseph Okafor").pk not in whitlows
    curated = member_ids(Branch.objects.get(slug="ashford-hill"))
    assert len(curated) == 4
