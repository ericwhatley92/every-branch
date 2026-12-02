"""Nicknames ("goes by") are shown with the name, to people who may see the person in full."""

from django.urls import reverse

from everybranch.genealogy.models import NameType, Person, PersonName
from everybranch.genealogy.presenters import person_ref
from everybranch.genealogy.services import known_as, refresh_person
from everybranch.policy.people import Level, access_level


def _name(**kw):
    blank = {"prefix": "", "given": "", "middle": "", "surname": "", "suffix": ""}
    return PersonName(**{**blank, **kw})


def test_known_as_puts_the_nickname_after_the_first_name():
    preferred = _name(given="Robert", middle="James", surname="Fictionale", suffix="Jr.")
    nick = _name(given="Bob", name_type=NameType.NICKNAME)
    assert known_as(preferred, [preferred, nick]) == "Robert “Bob” James Fictionale, Jr."
    assert known_as(preferred, [preferred]) == ""
    same = _name(given="robert", name_type=NameType.NICKNAME)
    assert known_as(preferred, [preferred, same]) == ""  # not worth repeating


def test_demo_nicknames_show_on_the_life_page_and_in_the_tree(client, family, person, user):
    hannah = person("Hannah Brennan")
    assert hannah.known_as == "Hannah “Nan” Brennan"
    client.force_login(user("historian@example.test"))
    page = client.get(reverse("genealogy:person", args=[hannah.pk])).content.decode()
    assert "<h1>Hannah “Nan” Brennan</h1>" in page
    tree = client.get(f"/family/tree/?person={hannah.pk}").content.decode()
    assert "Hannah “Nan” Brennan" in tree


def test_nicknames_follow_full_access_only(family, viewer, person):
    hannah = person("Hannah Brennan")
    for email in ("historian@example.test", "cousin@example.test", "relative@example.test"):
        v = viewer(email)
        ref = person_ref(hannah, access_level(v, hannah))
        if ref.level == Level.FULL:
            assert ref.shown == "Hannah “Nan” Brennan"
        else:
            assert "Nan" not in ref.shown


def test_adding_a_name_of_type_nickname_updates_the_display(family, person):
    harold = person("Harold Whitlow")
    PersonName.objects.create(person=harold, given="Hal", name_type=NameType.NICKNAME)
    refresh_person(harold)
    assert Person.objects.get(pk=harold.pk).known_as == "Harold “Hal” Whitlow"
