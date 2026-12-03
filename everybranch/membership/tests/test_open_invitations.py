"""Inviting is open to everyone (owner decision, December 2026): any member can invite, invited
relatives get in straight away, and the invitation is easy to find. All people are fictional."""

import pytest
from django.urls import reverse

from everybranch.accounts.models import User
from everybranch.genealogy.models import AccountLink
from everybranch.membership import services
from everybranch.membership.models import Invitation, LinkRequest, SiteSettings

PASSWORD = "Bright-maple-leaves-42"


@pytest.fixture(autouse=True)
def db_email(settings):
    settings.EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"


def join(client, token, email):
    return client.post(
        reverse("membership:join", args=[token]),
        {"display_name": "Sam Hale", "email": email, "password1": PASSWORD, "password2": PASSWORD},
    )


def test_member_invitations_let_people_straight_in_by_default(client, family, user):
    assert not SiteSettings.load().member_invites_need_approval
    _, token = services.create_invitation(inviter=user("relative@example.test"), name="Sam")
    join(client, token, "sam@example.test")
    assert User.objects.get(email="sam@example.test").status == User.Status.ACTIVE


def test_every_member_sees_the_invite_button_and_dashboard_banner(client, family, user):
    client.force_login(user("relative@example.test"))
    page = client.get(reverse("home:dashboard")).content.decode()
    assert 'class="side-nav__cta" href="/family/invite/"' in page
    assert "data-invite-banner" in page
    # Only once in the menu: it's the button, not also a link in the Contribute group.
    assert page.count('href="/family/invite/"') == 2


def test_the_editorial_menu_has_no_invite_button(client, family, user):
    client.force_login(user("admin@example.test"))
    page = client.get(reverse("contributions:queue")).content.decode()
    assert "side-nav__cta" not in page


def test_living_relatives_life_page_offers_an_invitation(client, family, user, person):
    client.force_login(user("contributor@example.test"))
    daniel = person("Daniel Whitlow")
    page = client.get(reverse("genealogy:person", args=[daniel.pk])).content.decode()
    assert f'/family/invite/?person={daniel.pk}">Invite Daniel to join' in page


@pytest.mark.parametrize("name", ["Lily Whitlow", "Priya Lindqvist"])
def test_no_invitation_for_children_or_people_with_accounts(client, family, user, person, name):
    client.force_login(user("contributor@example.test"))
    page = client.get(reverse("genealogy:person", args=[person(name).pk])).content.decode()
    assert "data-invite-person" not in page


def test_inviting_from_a_life_page_prefills_the_name_and_asks_for_the_link(
    client, family, user, person
):
    priya = user("contributor@example.test")
    daniel = person("Daniel Whitlow")
    client.force_login(priya)
    form = client.get(reverse("membership:invite") + f"?person={daniel.pk}").content.decode()
    assert 'value="Daniel Whitlow"' in form and f'name="person" value="{daniel.pk}"' in form

    client.post(reverse("membership:invite"), {"name": "Daniel Whitlow", "person": daniel.pk})
    inv = Invitation.objects.get(invited_by=priya, name="Daniel Whitlow")
    assert inv.person == daniel
    client.logout()
    join(client, services.resend_invitation(inv, priya), "dan@example.test")
    newcomer = User.objects.get(email="dan@example.test")
    assert newcomer.status == User.Status.ACTIVE
    # A member can't hand out a life-page link (it widens access): an administrator confirms.
    assert not AccountLink.objects.filter(user=newcomer).exists()
    assert LinkRequest.objects.filter(user=newcomer, person=daniel).exists()


def test_a_person_who_cannot_be_invited_is_ignored(client, family, user, person):
    client.force_login(user("contributor@example.test"))
    lily = person("Lily Whitlow")  # a child
    page = client.get(reverse("membership:invite") + f"?person={lily.pk}").content.decode()
    assert 'name="person"' not in page and "Lily" not in page.split("<main", 1)[1]
