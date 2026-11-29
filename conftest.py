import itertools

import pytest

from everybranch.accounts.models import User
from everybranch.accounts.services import create_user, set_status
from everybranch.policy import Role

PASSWORD = "Correct-horse-battery-9"
_counter = itertools.count(1)


@pytest.fixture(autouse=True)
def isolated_media(settings, tmp_path):
    """Every test gets its own upload folder; tests never touch real archive files."""
    settings.MEDIA_ROOT = str(tmp_path / "media")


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
    call_command("seed", dataset="minimal", verbosity=0)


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
