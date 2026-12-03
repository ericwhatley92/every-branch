import itertools

import pytest

from everybranch.accounts.models import User
from everybranch.accounts.services import create_user, set_status
from everybranch.policy import Role

PASSWORD = "Correct-horse-battery-9"
_counter = itertools.count(1)


SEED_DATASET = "minimal"
SEED_MARKER_EMAIL = "admin@example.test"


@pytest.fixture(scope="session")
def session_media():
    """One upload folder per test worker (never the real archive's files). Seeded photos live
    here, so every test can read them; uploads get unique names, so tests don't collide.

    It's kept between runs, like the worker's test database (``--reuse-db``), because the
    seeded photos in that database point at files here. Deleting ``var/`` rebuilds both."""
    import os
    from pathlib import Path

    worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
    path = Path(__file__).resolve().parent / "var" / "test-media" / worker
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


@pytest.fixture(autouse=True)
def isolated_media(settings, session_media):
    settings.MEDIA_ROOT = session_media


def _is_e2e_run(config) -> bool:
    return "e2e" in (config.option.markexpr or "") and "not e2e" not in config.option.markexpr


def _seed_if_empty():
    if not User.objects.filter(email=SEED_MARKER_EMAIL).exists():
        call_command("seed", dataset=SEED_DATASET, verbosity=0)


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker, session_media, request):
    """Speed: load the fictional family ONCE per test worker, committed, instead of once per
    test. Each test still runs in a transaction that is rolled back, so every test starts from
    exactly the same seeded state. (Browser tests seed their own live site instead.)"""
    if _is_e2e_run(request.config):
        return
    from django.conf import settings as django_settings

    django_settings.MEDIA_ROOT = session_media
    with django_db_blocker.unblock():
        _seed_if_empty()


_emptied = False


@pytest.fixture(autouse=True)
def _reseed_after_transactional_tests(request, django_db_blocker):
    """Tests that need real commits (django_db(transaction=True)) empty the database when they
    finish; put the seeded family back for the tests that follow on this worker.

    The reseed happens when the NEXT test starts (or the session ends): the emptying runs in
    pytest-django's own teardown, which may come after this fixture's, so reseeding at this
    test's teardown could be wiped straight away. Prefer the plain ``db`` fixture: Postgres
    rolls back even TRUNCATE, so most "needs a flush" tests don't need real commits."""
    global _emptied
    if _emptied and not _is_e2e_run(request.config):
        with django_db_blocker.unblock():
            _seed_if_empty()
        _emptied = False
    yield
    marker = request.node.get_closest_marker("django_db")
    if marker and marker.kwargs.get("transaction"):
        _emptied = True


@pytest.fixture(scope="session", autouse=True)
def _reseed_at_session_end(request, django_db_blocker):
    """Leave every worker's reused test database seeded for the next run (--reuse-db)."""
    yield
    if _emptied and not _is_e2e_run(request.config):
        with django_db_blocker.unblock():
            _seed_if_empty()


@pytest.fixture
def password() -> str:
    return PASSWORD


@pytest.fixture
def make_user(db):
    """Create a user with the given roles (default: Member) and status."""

    def _make(
        *roles: str,
        email: str | None = None,
        status: str = User.Status.ACTIVE,
        is_dev_seed: bool = False,
        name: str | None = None,
    ) -> User:
        n = next(_counter)
        user = create_user(
            email=email or f"person{n}@example.test",
            display_name=name or f"Test Person {n}",
            password=PASSWORD,
            roles=roles or (Role.MEMBER,),
            is_dev_seed=is_dev_seed,
        )
        if status != User.Status.ACTIVE:
            set_status(user, status, actor=None)
        return user

    return _make


@pytest.fixture
def member(make_user) -> User:
    return make_user(Role.MEMBER)


@pytest.fixture
def admin(make_user) -> User:
    return make_user(Role.ADMIN, Role.REVIEWER, Role.PUBLISHER, Role.MEMBER)


# --- Seeded fictional family (shared by genealogy and contribution tests) ---
from django.core.management import call_command  # noqa: E402

from everybranch.genealogy.models import Person  # noqa: E402
from everybranch.policy.people import Viewer  # noqa: E402


@pytest.fixture
def family(db):
    """The fictional demonstration family. Already loaded once per worker (see
    django_db_setup); seeded here only if a previous test emptied the database."""
    _seed_if_empty()


@pytest.fixture
def person():
    def get(name: str, **extra) -> Person:
        return Person.objects.get(display_name=name, **extra)

    return get


@pytest.fixture
def user():
    def get(email: str) -> User:
        return User.objects.get(email=email)

    return get


@pytest.fixture
def viewer(user):
    def get(email: str) -> Viewer:
        return Viewer.for_user(user(email))

    return get
