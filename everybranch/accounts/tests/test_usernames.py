import pytest

from everybranch.accounts.models import User
from everybranch.accounts.services import create_user
from everybranch.accounts.usernames import assign_username, base_username


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Priya Lindqvist", "priya.lindqvist"),
        ("Zoë O'Brien-Hale", "zoe.obrienhale"),
        ("Mary Ann Smith", "mary.smith"),
        ("John Smith Jr.", "john.smith"),
        ("Cher", "cher"),
        ("  ", "member"),
        ("José  Núñez", "jose.nunez"),
    ],
)
def test_base_username(name, expected):
    assert base_username(name) == expected


def test_collisions_get_the_next_number():
    taken = {"john.hale", "john.hale2"}
    assert assign_username("John Hale", taken.__contains__) == "john.hale3"


def test_accounts_are_assigned_usernames_and_cannot_choose(db):
    first = create_user(email="a@example.test", display_name="John Hale", password="x" * 12)
    second = create_user(email="b@example.test", display_name="John Hale", password="x" * 12)
    assert (first.username, second.username) == ("john.hale", "john.hale2")
    # Changing your display name doesn't change your username.
    first.display_name = "Johnny Hale"
    first.save()
    first.refresh_from_db()
    assert first.username == "john.hale"
    assert "username" not in [f.name for f in User._meta.get_fields() if f.editable]


def test_account_settings_cannot_change_username(client, member):
    client.force_login(member)
    original = member.username
    client.post("/family/account/", {"display_name": "New Name", "username": "hacker"})
    member.refresh_from_db()
    assert member.username == original
    assert member.display_name == "New Name"
