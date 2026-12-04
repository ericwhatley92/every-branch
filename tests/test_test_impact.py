"""The dependency map behind ``make test-changed`` gauges changes sensibly."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import test_impact  # noqa: E402


@pytest.fixture(scope="module")
def project():
    files, deps = test_impact.build_map()
    tests = [f for f in files if test_impact.is_test(f) and not f.startswith("tests/e2e/")]
    return deps, tests


def level_for(changed, project):
    deps, tests = project
    return test_impact.gauge(changed, deps, tests)[0]


def test_the_map_follows_imports_templates_and_static_files(project):
    deps, _ = project
    views = deps["everybranch/genealogy/views.py"]
    assert "everybranch/genealogy/tree.py" in views  # a relative import
    assert "everybranch/genealogy/templates/genealogy/tree.html" in views  # render()
    tree_page = deps["everybranch/genealogy/templates/genealogy/tree.html"]
    assert "static/js/tree.js" in tree_page  # {% static %}
    # An app's tests reach its views through the test client.
    assert (
        "everybranch/genealogy/views.py"
        in deps["everybranch/genealogy/tests/test_tree_interactive.py"]
    )


def test_heavier_changes_get_higher_levels(project):
    assert level_for(["everybranch/contributions/tests/test_correct_name.py"], project) == 0
    assert level_for(["everybranch/genealogy/world.py"], project) == 1
    assert level_for(["everybranch/contributions/forms.py"], project) == 2
    assert level_for(["everybranch/contributions/ops.py"], project) == 3
    # A model with few users. (Scrapbook's models reach over 60% of the tests at level 4, so
    # they run the whole suite instead; that's the gauge working, so it's not the example.)
    assert level_for(["everybranch/printing/models.py"], project) == 4
    assert level_for(["everybranch/policy/people.py"], project) == test_impact.FULL
    assert level_for(["config/settings/base.py"], project) == test_impact.FULL


def test_more_files_raise_the_level(project):
    one = level_for(["everybranch/scrapbook/views.py"], project)
    five = [
        "everybranch/scrapbook/views.py",
        "everybranch/scrapbook/forms.py",
        "everybranch/scrapbook/templates/scrapbook/album.html",
        "static/css/scrapbook.css",
        "everybranch/scrapbook/tests/test_scrapbook.py",
    ]
    assert level_for(five, project) > one


def test_each_level_reaches_at_least_as_far_as_the_one_before(project):
    deps, _ = project
    counts = [
        len(test_impact.select(["everybranch/genealogy/tree.py"], deps, level)[0])
        for level in range(test_impact.FULL)
    ]
    assert counts == sorted(counts) and counts[0] < counts[-1]


def test_a_level_that_would_reach_most_tests_runs_them_all(project):
    assert level_for(["everybranch/genealogy/models.py"], project) == test_impact.FULL


def test_scope_accepts_numbers_names_and_the_old_words():
    parse = test_impact.parse_scope
    assert parse("") is None and parse("3") == 3 and parse("near") == 2
    assert parse("minimum") == 1 and parse("medium") == 4 and parse("full") == 6
    with pytest.raises(SystemExit):
        parse("huge")


def test_focused_picks_just_the_changed_test(monkeypatch):
    changed = ["everybranch/contributions/tests/test_correct_name.py"]
    monkeypatch.setattr(test_impact, "changed_files", lambda: changed)
    assert test_impact.plan()[-1] == changed[0]


def test_docs_only_changes_run_nothing(monkeypatch):
    monkeypatch.setattr(test_impact, "changed_files", lambda: ["docs/CHECKLIST.md", "Makefile"])
    assert test_impact.plan() == []
