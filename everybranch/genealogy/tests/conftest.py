import pytest
from django.core.management import call_command

from everybranch.accounts.models import User
from everybranch.genealogy.models import Person
from everybranch.policy.people import Viewer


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
