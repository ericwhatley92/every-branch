"""Correcting a recorded name (e.g. adding a middle name), and "approve now" for historians."""

import pytest
from django.urls import reverse

from everybranch.contributions import services
from everybranch.contributions.models import ChangeStatus, Op, ProposedChange
from everybranch.genealogy.models import NameType, PersonName

REASON = {"reason": "It's on the family Bible page"}


@pytest.fixture
def signed_in(client, user):
    def login(email):
        client.logout()
        client.force_login(user(email))
        return client

    return login


def fix_url(person, name=None):
    args = [person.pk, name.pk] if name else [person.pk]
    return reverse("contributions:correct_name", args=args)


def main_name(person):
    return person.names.get(is_preferred=True)


def test_form_starts_with_the_current_name(signed_in, family, person):
    harold = person("Harold Whitlow")
    page = signed_in("contributor@example.test").get(fix_url(harold)).content.decode()
    assert 'value="Harold"' in page and 'value="Whitlow"' in page
    assert 'name="middle"' in page
    assert 'name="approve_now"' not in page  # not a family historian


def test_member_correction_waits_for_review(signed_in, family, person):
    harold = person("Harold Whitlow")
    name = main_name(harold)
    client = signed_in("contributor@example.test")
    response = client.post(
        fix_url(harold), {"given": "Harold", "middle": "Ernest", "surname": "Whitlow", **REASON}
    )
    assert response.status_code == 302
    change = ProposedChange.objects.get(op=Op.CORRECT_NAME)
    assert change.status == ChangeStatus.PENDING
    assert change.payload["middle"] == "Ernest" and change.payload["name_id"] == name.pk
    name.refresh_from_db()
    assert name.middle == ""  # unchanged until reviewed


def test_historian_approves_by_default_and_it_can_be_reversed(signed_in, family, person, user):
    harold = person("Harold Whitlow")
    client = signed_in("historian@example.test")
    form = client.get(fix_url(harold)).content.decode()
    assert 'name="approve_now" value="1" checked' in form
    response = client.post(
        fix_url(harold),
        {"given": "Harold", "middle": "Ernest", "surname": "Whitlow", "approve_now": "1", **REASON},
    )
    assert response.status_code == 302
    assert response.url == reverse("genealogy:person", args=[harold.pk])
    harold.refresh_from_db()
    assert harold.display_name == "Harold Ernest Whitlow"
    change = ProposedChange.objects.get(op=Op.CORRECT_NAME)
    assert change.status == ChangeStatus.APPROVED
    page = client.get(reverse("genealogy:person", args=[harold.pk])).content.decode()
    assert "Harold Ernest Whitlow" in page

    services.revert(change, user("historian@example.test"), "Wrong person")
    harold.refresh_from_db()
    assert harold.display_name == "Harold Whitlow"


def test_historian_can_untick_to_send_for_review(signed_in, family, person):
    harold = person("Harold Whitlow")
    signed_in("historian@example.test").post(
        fix_url(harold), {"given": "Harold", "middle": "Ernest", "surname": "Whitlow", **REASON}
    )
    assert ProposedChange.objects.get(op=Op.CORRECT_NAME).status == ChangeStatus.PENDING


def test_unchanged_or_emptied_names_are_refused(signed_in, family, person):
    harold = person("Harold Whitlow")
    client = signed_in("contributor@example.test")
    same = client.post(fix_url(harold), {"given": "Harold", "surname": "Whitlow", **REASON})
    assert "Nothing has changed" in same.content.decode()
    empty = client.post(fix_url(harold), {"given": "", "surname": "", **REASON})
    assert "at least a first name or a surname" in empty.content.decode()
    assert not ProposedChange.objects.filter(op=Op.CORRECT_NAME).exists()


def test_other_names_can_be_corrected_from_the_life_page(signed_in, family, person):
    harold = person("Harold Whitlow")
    nick = PersonName.objects.create(person=harold, given="Hal", name_type=NameType.NICKNAME)
    client = signed_in("historian@example.test")
    page = client.get(reverse("genealogy:person", args=[harold.pk])).content.decode()
    assert fix_url(harold, nick) in page and fix_url(harold) in page
    client.post(fix_url(harold, nick), {"given": "Hank", "approve_now": "1", **REASON})
    nick.refresh_from_db()
    assert nick.given == "Hank"
    harold.refresh_from_db()
    assert harold.known_as == "Harold “Hank” Whitlow"


def test_a_name_of_someone_else_is_not_found(signed_in, family, person):
    other = main_name(person("Mia Hale"))
    harold = person("Harold Whitlow")
    response = signed_in("historian@example.test").get(fix_url(harold, other))
    assert response.status_code == 404


# --- the family tree's quick editor -------------------------------------------------------
def quick_edit(pk):
    return reverse("contributions:quick_edit", args=[pk])


def test_quick_edit_shows_and_corrects_the_name(signed_in, family, person):
    harold = person("Harold Whitlow")
    client = signed_in("historian@example.test")
    data = client.get(quick_edit(harold.pk)).json()
    assert data["names"] == {"given": "Harold", "middle": "", "surname": "Whitlow", "nickname": ""}
    reply = client.post(
        quick_edit(harold.pk),
        {
            "given": "Harold",
            "middle": "Ernest",
            "surname": "Whitlow",
            "name_changed": "1",
            "nickname": "Hal",
            "nickname_changed": "1",
            "approve_now": "1",
        },
    ).json()
    assert reply["ok"] and reply["approved"]
    harold.refresh_from_db()
    assert harold.display_name == "Harold Ernest Whitlow"
    assert harold.known_as == "Harold “Hal” Ernest Whitlow"


def test_quick_edit_name_goes_to_review_for_members(signed_in, family, person):
    harold = person("Harold Whitlow")
    reply = (
        signed_in("contributor@example.test")
        .post(
            quick_edit(harold.pk),
            {"given": "Harold", "middle": "E.", "surname": "Whitlow", "name_changed": "1"},
        )
        .json()
    )
    assert reply["ok"] and not reply["approved"]
    assert ProposedChange.objects.get(op=Op.CORRECT_NAME).status == ChangeStatus.PENDING


def test_quick_edit_refuses_an_empty_name(signed_in, family, person):
    response = signed_in("contributor@example.test").post(
        quick_edit(person("Harold Whitlow").pk), {"given": "", "surname": "", "name_changed": "1"}
    )
    assert response.status_code == 400 and response.json()["errors"][0].startswith("Name")


def test_tree_approve_boxes_are_ticked_for_historians(signed_in, family):
    page = signed_in("historian@example.test").get(reverse("genealogy:tree")).content.decode()
    assert page.count('name="approve_now" value="1" checked') == 2
