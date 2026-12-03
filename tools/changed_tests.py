"""Which tests to run for what has changed (used by ``make test-changed``).

Looks at files changed since origin/main: committed but not pushed, edited, or new. Prints the
test paths to run, or nothing when no change can affect the Python tests (docs only, say).
Shared foundations (settings, the privacy policy, core, the demo data) run everything.

This is a quick check while working. Run the whole suite (``make test``) before pushing.
Runs on the host, so keep it to the Python standard library (3.8 is enough).
"""

import subprocess
import sys

EVERYTHING = ["everybranch", "tests"]

# Changes here can break anything: run the whole suite.
SHARED = (
    "config/",
    "conftest.py",
    "pyproject.toml",
    "uv.lock",
    "Dockerfile",
    "docker-compose.yml",
    "seed/",
    "everybranch/core/",
    "everybranch/policy/",
    "everybranch/devtools/",
)

# Apps whose tests also exercise another app closely (the family tree uses contributions).
ALSO = {
    "genealogy": ["contributions"],
    "contributions": ["genealogy"],
    "accounts": ["membership"],
    "membership": ["accounts"],
}

# Changes here never affect the Python tests.
IGNORED = (
    "docs/",
    "tests/e2e/",
    "README.md",
    "LICENSE",
    "CLAUDE.md",
    "Makefile",
    "tools/",
    ".claude/",
    ".gitignore",
)


def changed_files():
    def git(*args):
        # A developer tool: runs the developer's own git with fixed arguments.
        out = subprocess.run(["git", *args], capture_output=True, text=True, check=False)  # noqa: S603, S607
        return [line.strip() for line in out.stdout.splitlines() if line.strip()]

    base = "origin/main" if git("rev-parse", "--verify", "-q", "origin/main") else "HEAD"
    files = set(git("diff", "--name-only", base))
    files |= set(git("ls-files", "--others", "--exclude-standard"))
    return sorted(files)


def tests_for(files):
    paths = set()
    for path in files:
        outside_app_docs = path.endswith(".md") and not path.startswith("everybranch/")
        if path.startswith(IGNORED) or outside_app_docs:
            continue
        if path.startswith(SHARED):
            return EVERYTHING
        parts = path.split("/")
        if parts[0] == "everybranch" and len(parts) > 2:
            app = parts[1]
            paths.add(f"everybranch/{app}")
            paths.update(f"everybranch/{other}" for other in ALSO.get(app, []))
        elif parts[0] == "templates":
            paths.update(["everybranch/core", "everybranch/home"])  # page checks, a11y
        elif path.startswith(("tests/", "static/", "vercel.json")):
            paths.add("tests/test_project.py")
        else:
            return EVERYTHING  # something unfamiliar: be safe
    return sorted(paths)


if __name__ == "__main__":
    files = changed_files()
    paths = tests_for(files)
    sys.stderr.write(f"{len(files)} changed file(s) -> {' '.join(paths) or 'no Python tests'}\n")
    print(" ".join(paths))
