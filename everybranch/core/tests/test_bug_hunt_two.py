"""Regression tests for defects found in the second bug-hunt sweep."""

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.template import Context, Template
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from everybranch.core.ids import client_ip
from everybranch.genealogy import branches
from everybranch.genealogy.models import Branch, ParentChild, Visibility


@pytest.fixture
def signed_in(client, family, user):
    def login(email):
        client.logout()
        client.force_login(user(email))
        return client

    return login


def test_branch_membership_ignores_restricted_links(family, person):
    branch = Branch.objects.get(slug="whitlows-of-ashford")
    harold = person("Harold Whitlow")
    assert harold.pk in branches.member_ids(branch)
    ParentChild.objects.filter(child=harold).update(visibility=Visibility.RESTRICTED)
    assert harold.pk not in branches.member_ids(branch)


def test_only_the_owner_can_link_people_to_a_story(signed_in, family, user, person):
    from everybranch.scrapbook.models import Memory

    cousin = user("cousin@example.test")
    story = Memory.objects.exclude(added_by=cousin).filter(visibility="members").first()
    someone = person("Joseph Okafor")
    response = signed_in("cousin@example.test").post(
        reverse("scrapbook:stories_people", args=[story.pk]),
        {"person": str(someone.pk), "action": "add"},
    )
    assert response.status_code in (403, 404)
    assert not story.people.filter(pk=someone.pk).exists()


def test_suggested_photo_tags_cannot_hide_a_photo(family, viewer):
    from everybranch.policy.items import hidden_people, visible_items
    from everybranch.scrapbook.models import MediaItem, PersonTag

    cousin = viewer("cousin@example.test")
    photo = visible_items(cousin, MediaItem).filter(kind="photo").first()
    hidden_child = hidden_people(cousin).first()
    tag = PersonTag.objects.create(
        media=photo, person=hidden_child, status=PersonTag.Status.SUGGESTED
    )
    assert visible_items(cousin, MediaItem).filter(pk=photo.pk).exists()  # suggestion only
    tag.status = PersonTag.Status.CONFIRMED
    tag.save()
    assert not visible_items(cousin, MediaItem).filter(pk=photo.pk).exists()


def test_a_decided_request_cannot_be_decided_again(family, user):
    from everybranch.membership import services
    from everybranch.membership.models import AccessRequest

    admin = user("admin@example.test")
    req = AccessRequest.objects.create(
        name="Fictional Requester", email="requester@example.test", connection="Cousin"
    )
    services.decline_request(req, admin, "No")
    with pytest.raises(services.MembershipError):
        services.approve_request(req, admin)
    with pytest.raises(services.MembershipError):
        services.ask_requester(req, admin, "?")


def test_wiki_page_called_new_still_opens(signed_in):
    client = signed_in("historian@example.test")
    client.post(reverse("handbook:wiki_new"), {"title": "New", "body": "Hello"})
    from everybranch.handbook.models import WikiPage

    page = WikiPage.objects.get(title="New")
    assert page.slug != "new"
    assert client.get(page.get_absolute_url()).status_code == 200


def test_overlong_usernames_are_refused(family, user):
    from everybranch.membership import services

    with pytest.raises(ValidationError):
        services.reassign_username(
            user("relative@example.test"), "a" * 200, user("admin@example.test")
        )


def test_client_ip_uses_the_trusted_proxy_hop(settings):
    request = RequestFactory().get(
        "/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.7"
    )
    settings.TRUSTED_PROXY_COUNT = 0
    assert client_ip(request) == "10.0.0.1"
    settings.TRUSTED_PROXY_COUNT = 1
    assert client_ip(request) == "203.0.113.7"  # the forged left-most address is ignored


def test_stale_running_print_jobs_are_requeued(family, user):
    from everybranch.printing.models import PrintJob
    from everybranch.printing.worker import requeue_stale

    job = PrintJob.objects.create(
        kind="pedigree",
        privacy_mode="deceased",
        requested_by=user("relative@example.test"),
        title="Stuck",
        params={},
        status=PrintJob.Status.RUNNING,
        started_at=timezone.now() - timedelta(hours=2),
        attempts=1,
    )
    assert requeue_stale() == 1
    job.refresh_from_db()
    assert job.status == PrintJob.Status.QUEUED


def test_editor_guides_are_not_linked_for_members(family, user):
    class Req:
        pass

    request = Req()
    request.user = user("contributor@example.test")
    html = Template('{% load help %}{% help_link "members-circles-branches" %}').render(
        Context({"request": request})
    )
    assert html.strip() == ""
    request.user = user("admin@example.test")
    html = Template('{% load help %}{% help_link "members-circles-branches" %}').render(
        Context({"request": request})
    )
    assert "Help:" in html


def test_directory_sort_does_not_order_first_name_only_rows_by_birth(family, viewer):
    from everybranch.genealogy.views import filtered_people
    from everybranch.policy.people import Level

    rows = list(filtered_people(viewer("cousin@example.test"), {"sort": "born"}))
    minimal = [r for r in rows if r.disclosure == Level.MINIMAL]
    # First-name-only rows come after every dated row, in name order — not by hidden dates.
    if minimal:
        first = rows.index(minimal[0])
        assert all(r.disclosure == Level.MINIMAL or r.birth_sort_lo is None for r in rows[first:])
