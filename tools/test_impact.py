"""Gauge how far a change reaches and run a matching amount of testing (``make test-changed``).

A dependency map of the project:
  * Python modules -> the modules they import (read from the code, including imports inside
    functions);
  * templates -> the Python and template files that name them (render, include, extends);
  * static files -> the templates that load them;
  * an app's tests -> that app's views and URLs too (they reach them through the test client).

The changed files (since origin/main: committed, edited or new) are located in the map, then:

  minimum  the changed files and what directly uses them (1 step), and the tests touching those
  medium   out to 4 steps of "is used by"
  full     the whole suite

Without SCOPE=..., the scope is gauged from the change: shared foundations (settings, the
privacy policy, test setup, demo data, dependencies) mean full; data models, services, forms,
migrations or a wide reach mean medium; templates, views, scripts and tests alone mean minimum.

Prints the pytest arguments on stdout (nothing when no test is affected) and the reasoning on
stderr. ``--explain`` adds which tests were chosen and why. Python 3.8 standard library only:
it runs on the host, where git is.
"""

import ast
import os
import re
import subprocess
import sys
from collections import defaultdict, deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPTH = {"minimum": 1, "medium": 4}
EVERYTHING = ["everybranch", "tests"]

# Changes here can break anything: test everything.
SHARED = (
    "config/",
    "conftest.py",
    "pyproject.toml",
    "uv.lock",
    "Dockerfile",
    "docker-compose.yml",
    "seed/",
    "everybranch/devtools/",
    "everybranch/policy/",
    "templates/base.html",
    "templates/layouts/",
)
# Never affect the Python tests.
IGNORED = (
    "docs/",
    "tests/e2e/",
    "tools/",
    ".claude/",
    "README.md",
    "LICENSE",
    "CLAUDE.md",
    "Makefile",
    ".gitignore",
    "neon.ts",
    "package.json",
    "package-lock.json",
    "skills-lock.json",
    "vercel.json",
    "requirements.txt",
)
# Files whose changes ripple widely: at least medium.
WIDE = re.compile(
    r"(models|services|ops|forms|presenters|graph|integrity|people)\.py$|/migrations/"
)


def git(*args):
    # A developer tool: the developer's own git, with fixed arguments.
    out = subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return [line.strip() for line in out.stdout.decode().splitlines() if line.strip()]


def changed_files():
    base = "origin/main" if git("rev-parse", "--verify", "-q", "origin/main") else "HEAD"
    files = set(git("diff", "--name-only", base))
    files |= set(git("ls-files", "--others", "--exclude-standard"))
    return sorted(f for f in files if os.path.exists(os.path.join(ROOT, f)) or f.endswith(".py"))


# --- the map ------------------------------------------------------------------------------
def project_files():
    found = []
    for top in ("everybranch", "templates", "static", "tests", "config"):
        for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, top)):
            dirnames[:] = [d for d in dirnames if d not in ("__pycache__", "node_modules")]
            for name in filenames:
                if name.endswith((".py", ".html", ".txt", ".js", ".css", ".md", ".svg")):
                    path = os.path.relpath(os.path.join(dirpath, name), ROOT)
                    found.append(path.replace("\\", "/"))
    return found


def module_name(path):
    mod = path[:-3].replace("/", ".")
    return mod[: -len(".__init__")] if mod.endswith(".__init__") else mod


def python_imports(path, modules):
    """Project modules imported by a Python file (absolute and relative imports)."""
    try:
        tree = ast.parse(open(os.path.join(ROOT, path), encoding="utf-8").read())
    except (SyntaxError, UnicodeDecodeError):
        return set()
    here = module_name(path)
    package = here if path.endswith("__init__.py") else here.rpartition(".")[0]
    found = set()

    def add(name):
        while name:  # the module itself, or the package that defines the name
            if name in modules:
                found.add(modules[name])
                return
            name = name.rpartition(".")[0]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = package.split(".")
                parts = parts[: len(parts) - (node.level - 1)]
                base = ".".join(p for p in [*parts, base] if p)
            for alias in node.names:
                add(f"{base}.{alias.name}")
    return found


def template_name(path):
    """everybranch/genealogy/templates/genealogy/tree.html -> genealogy/tree.html"""
    if "/templates/" in path:
        return path.split("/templates/", 1)[1]
    if path.startswith("templates/"):
        return path[len("templates/") :]
    return None


def static_name(path):
    if path.startswith("static/"):
        return path[len("static/") :]
    if "/static/" in path:
        return path.split("/static/", 1)[1]
    return None


def build_map():
    """{file: set of files it depends on}."""
    files = project_files()
    modules = {module_name(f): f for f in files if f.endswith(".py")}
    deps = defaultdict(set)
    texts = {}
    for f in files:
        if f.endswith((".py", ".html", ".txt")):
            try:
                texts[f] = open(os.path.join(ROOT, f), encoding="utf-8").read()
            except UnicodeDecodeError:
                texts[f] = ""
        if f.endswith(".py"):
            deps[f] |= python_imports(f, modules)

    # Templates and static files are used by the files that name them.
    named = {}
    for f in files:
        name = template_name(f) if f.endswith((".html", ".txt")) else None
        name = name or (static_name(f) if f.endswith((".js", ".css", ".svg")) else None)
        if name:
            named[f] = name
    for user, text in texts.items():
        for f, name in named.items():
            if f != user and ('"' + name + '"' in text or "'" + name + "'" in text):
                deps[user].add(f)

    # An app's tests reach its views and URLs through the test client; markdown in an app
    # (the help guides) is read by that app.
    for f in files:
        parts = f.split("/")
        if parts[0] == "everybranch" and len(parts) > 3 and parts[2] == "tests":
            app = parts[1]
            for target in ("views.py", "urls.py"):
                path = f"everybranch/{app}/{target}"
                if path in modules.values():
                    deps[f].add(path)
            for g in files:
                if g.startswith(f"everybranch/{app}/") and g.endswith(".md"):
                    deps[f].add(g)
    return files, deps


def is_test(path):
    return os.path.basename(path).startswith("test_") and path.endswith(".py")


def reach(changed, deps, depth):
    """Files within ``depth`` steps of "is used by" from the changed ones."""
    users = defaultdict(set)
    for f, used in deps.items():
        for u in used:
            users[u].add(f)
    seen = {f: 0 for f in changed}
    queue = deque(changed)
    while queue:
        f = queue.popleft()
        if seen[f] >= depth:
            continue
        for u in users.get(f, ()):
            if u not in seen:
                seen[u] = seen[f] + 1
                queue.append(u)
    return seen, users


# --- gauge and plan ------------------------------------------------------------------------
def gauge(relevant, deps, all_tests):
    if any(f.startswith(SHARED) for f in relevant):
        hit = next(f for f in relevant if f.startswith(SHARED))
        return "full", f"{hit} is shared by everything"
    if len(relevant) > 15:
        return "full", f"{len(relevant)} files changed"
    seen, _ = reach(relevant, deps, DEPTH["medium"])
    wide_tests = [f for f in seen if is_test(f)]
    if len(wide_tests) > 0.6 * len(all_tests):
        return "full", f"the change reaches {len(wide_tests)} of {len(all_tests)} test files"
    wide = [f for f in relevant if WIDE.search(f)]
    if wide:
        return "medium", f"{wide[0]} is used widely (models, services, forms or data)"
    if len(relevant) > 4:
        return "medium", f"{len(relevant)} files changed"
    return "minimum", "only views, templates, scripts or tests changed"


def plan(scope=None, explain=False):
    say = sys.stderr.write
    changed = changed_files()
    relevant = [
        f
        for f in changed
        if not f.startswith(IGNORED)
        and not (f.endswith(".md") and not f.startswith("everybranch/"))
    ]
    if not relevant:
        say(f"{len(changed)} changed file(s); none affect the Python tests.\n")
        return []
    files, deps = build_map()
    all_tests = [f for f in files if is_test(f) and not f.startswith("tests/e2e/")]
    reason = "requested"
    if not scope:
        scope, reason = gauge(relevant, deps, all_tests)
    say(f"{len(relevant)} relevant changed file(s). Scope: {scope.upper()} ({reason}).\n")
    if any(f.endswith((".js", ".html", ".css")) for f in relevant):
        say('Templates or scripts changed: consider `make e2e ARGS="-k ..."` too.\n')
    if scope == "full":
        return ["-n", "auto", *EVERYTHING]

    seen, users = reach(relevant, deps, DEPTH[scope])
    # Tests that touch anything within reach (a test's own imports count as touching).
    chosen = {f for f in seen if is_test(f)}
    for f in list(seen):
        chosen |= {u for u in users.get(f, ()) if is_test(u)}
    chosen = sorted(f for f in chosen if not f.startswith("tests/e2e/"))
    if explain:
        for f in sorted(seen, key=lambda k: (seen[k], k)):
            say(f"  step {seen[f]}: {f}\n")
        say("Tests:\n" + "".join(f"  {t}\n" for t in chosen))
    say(f"{len(chosen)} of {len(all_tests)} test files.\n")
    if not chosen:
        return []
    workers = ["-p", "no:xdist"] if len(chosen) <= 4 else ["-n", str(min(6, len(chosen) // 3 + 1))]
    return [*workers, *chosen]


if __name__ == "__main__":
    scope = os.environ.get("SCOPE") or None
    if scope and scope not in ("minimum", "medium", "full", "min", "med"):
        sys.exit("SCOPE must be minimum, medium or full")
    scope = {"min": "minimum", "med": "medium"}.get(scope, scope)
    print(" ".join(plan(scope, explain="--explain" in sys.argv)))
