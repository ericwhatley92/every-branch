"""Adding someone who isn't connected to anyone yet, including the first person in the tree."""

import pytest
from django.urls import reverse

from everybranch.contributions import ops, services
from everybranch.contributions.models import ChangeSet, ChangeSetStatus, Op
from everybranch.genealogy.models import AccountLink, Fact, ParentChild, Person, Union
from everybranch.membership.models import LinkRequest
from everybranch.policy import Role

URL = "/family/contribute/new/"
# Roles as create_admin grants them; a reviewer is also a member.
ADMIN = (Role.ADMIN, Role.REVIEWER, Role.PUBLISHER, Role.MEMBER)
REVIEWER = (Role.REVIEWER, Role.MEMBER)
ME = {"given": "Orla", "surname": "Fictionale", "sex": "female", "living_status": "living"}


@pytest.fixture
def empty_tree(db):
    """The live site's starting point: accounts, but nobody in the tree. The shared demo seed
    is emptied inside this test's transaction, so it's back for the next test."""
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(f"TRUNCATE {Person._meta.db_table} CASCADE")
    assert not Person.objects.exists()


def test_empty_tree_offers_to_start_it(client, empty_tree, make_user):
    client.force_login(make_user(*ADMIN))
    page = client.get(reverse("genealogy:tree")).content.decode()
    assert "Start the family tree" in page
    assert f"{URL}?me=1" in page


def test_administrator_adds_themselves_as_the_first_person(client, empty_tree, make_user):
    admin = make_user(*ADMIN)
    client.force_login(admin)
    form = client.get(f"{URL}?me=1").content.decode()
    assert "Start the family tree" in form and 'name="this_is_me"' in form
    response = client.post(URL, {**ME, "born": "1990", "this_is_me": "on", "approve_now": "on"})
    person = Person.objects.get()
    assert response.status_code == 302
    assert response.url == f"{reverse('genealogy:tree')}?person={person.pk}&view=family"
    assert str(person) == "Orla Fictionale"
    birth = Fact.objects.get(person=person, fact_type="birth")
    assert birth.date_year == 1990 and birth.date_month is None  # no invented precision
    assert AccountLink.objects.get(user=admin).person == person
    assert not ParentChild.objects.exists() and not Union.objects.exists()
    assert ChangeSet.objects.get().status == ChangeSetStatus.APPROVED
    # The tree now starts from them.
    assert "Orla" in client.get(reverse("genealogy:tree")).content.decode()


def test_ordinary_member_goes_through_review(client, empty_tree, make_user):
    member = make_user(Role.MEMBER)
    client.force_login(member)
    form = client.get(URL).content.decode()
    assert 'name="approve_now"' not in form
    response = client.post(URL, {**ME, "this_is_me": "on", "approve_now": "on"})
    assert response.status_code == 302
    assert not Person.objects.exists()  # nothing changes until a family historian approves
    changeset = ChangeSet.objects.get()
    assert changeset.status == ChangeSetStatus.SUBMITTED
    assert changeset.title == "Add Orla Fictionale to the family tree"
    assert not LinkRequest.objects.exists()


def test_reviewer_who_is_not_an_administrator_requests_the_link(client, empty_tree, make_user):
    reviewer = make_user(*REVIEWER)
    client.force_login(reviewer)
    client.post(URL, {**ME, "this_is_me": "on", "approve_now": "on"})
    person = Person.objects.get()
    assert not AccountLink.objects.exists()
    assert LinkRequest.objects.get(user=reviewer, person=person).status == "pending"


def test_linked_members_are_not_offered_this_is_me(client, family, user):
    client.force_login(user("relative@example.test"))
    assert AccountLink.objects.filter(user__email="relative@example.test").exists()
    assert 'name="this_is_me"' not in client.get(URL).content.decode()


def test_similar_names_are_flagged_before_adding(client, family, make_user):
    client.force_login(make_user(*ADMIN))
    before = Person.objects.count()
    harold = {"given": "Harold", "surname": "Whitlow", "sex": "male", "living_status": "deceased"}
    page = client.post(URL, harold)
    assert "already here" in page.content.decode()
    assert Person.objects.count() == before
    client.post(
        URL,
        {**harold, "confirm_new": "on", "approve_now": "on"},
    )
    assert Person.objects.count() == before + 1


def test_add_to_our_book_links_to_adding_someone_new(client, family, user):
    client.force_login(user("relative@example.test"))
    assert URL in client.get(reverse("contributions:add_to_book")).content.decode()


def test_a_relationship_needs_a_relative_and_vice_versa(empty_tree, make_user):
    admin = make_user(*ADMIN)
    with pytest.raises(ops.ChangeError, match="related"):
        services.create_changeset(
            submitter=admin,
            title="x",
            reason="x",
            changes=[{"op": Op.ADD_PERSON, "payload": {**ME, "relationship": "parent"}}],
        )


def test_undo_hides_the_added_person(client, empty_tree, make_user):
    admin = make_user(*ADMIN)
    client.force_login(admin)
    client.post(URL, {**ME, "approve_now": "on"})
    change = ChangeSet.objects.get().changes.get()
    services.revert(change, admin, "Added by mistake")
    assert Person.objects.get().visibility == "restricted"


def test_goes_by_is_saved_as_a_nickname(client, empty_tree, make_user):
    client.force_login(make_user(*ADMIN))
    client.post(URL, {**ME, "nickname": "Ollie", "approve_now": "on"})
    person = Person.objects.get()
    assert person.known_as == "Orla “Ollie” Fictionale"
    assert person.names.filter(name_type="nickname", given="Ollie").exists()
