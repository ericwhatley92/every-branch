import itertools

import pytest

from everybranch.accounts.models import User
from everybranch.accounts.services import create_user, set_status
from everybranch.policy import Role

PASSWORD = "Correct-horse-battery-9"
_counter = itertools.count(1)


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
