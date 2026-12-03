"""The dependency map behind ``make test-changed`` gauges changes sensibly."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import test_impact  # noqa: E402

pytestmark = pytest.mark.filterwarnings("ignore")


@pytest.fixture(scope="module")
def project():
    files, deps = test_impact.build_map()
    tests = [f for f in files if test_impact.is_test(f) and not f.startswith("tests/e2e/")]
    return deps, tests


def scope_for(changed, project):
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


def test_small_changes_test_little_and_wide_ones_more(project):
    assert scope_for(["everybranch/scrapbook/views.py"], project) == "minimum"
    assert scope_for(["everybranch/contributions/ops.py"], project) == "medium"
    assert scope_for(["everybranch/policy/people.py"], project) == "full"
    assert scope_for(["config/settings/base.py"], project) == "full"


def test_minimum_picks_the_tests_that_touch_the_change(project, monkeypatch):
    monkeypatch.setattr(test_impact, "changed_files", lambda: ["everybranch/scrapbook/views.py"])
    args = test_impact.plan()
    assert "everybranch/scrapbook/tests/test_scrapbook.py" in args
    assert not any("genealogy" in a for a in args)


def test_docs_only_changes_run_nothing(monkeypatch):
    monkeypatch.setattr(test_impact, "changed_files", lambda: ["docs/CHECKLIST.md", "Makefile"])
    assert test_impact.plan() == []
