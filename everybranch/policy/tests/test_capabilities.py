"""Role → capability matrix (SPEC §29, §47 "Privacy and Authorization" 1–4)."""

import pytest
from django.contrib.auth.models import AnonymousUser

from everybranch.accounts.models import User
from everybranch.policy import Cap, Role, capabilities_for, has_cap

ALL = set(Cap)
MEMBER = {Cap.VIEW_ARCHIVE, Cap.CONTRIBUTE}
REVIEWER = {Cap.REVIEW_GENEALOGY, Cap.VIEW_GENEALOGY_AUDIT}
PUBLISHER = {Cap.PUBLISH}
ADMIN = {
    Cap.MANAGE_MEMBERS,
    Cap.MODERATE,
    Cap.VIEW_FULL_AUDIT,
    Cap.EXPORT_ARCHIVE,
    Cap.MANAGE_SETTINGS,
}


@pytest.mark.parametrize(
    ("roles", "expected"),
    [
        ((Role.MEMBER,), MEMBER),
        ((Role.REVIEWER, Role.MEMBER), REVIEWER | MEMBER),
        ((Role.PUBLISHER, Role.MEMBER), PUBLISHER | MEMBER),
        ((Role.ADMIN, Role.MEMBER), ADMIN | MEMBER),
        ((Role.ADMIN, Role.REVIEWER, Role.PUBLISHER, Role.MEMBER), ALL),
    ],
)
def test_capabilities_are_the_union_of_roles(make_user, roles, expected):
    assert capabilities_for(make_user(*roles)) == expected


def test_anonymous_has_no_capabilities():
    assert capabilities_for(AnonymousUser()) == frozenset()


def test_suspended_user_has_no_capabilities(make_user):
    user = make_user(Role.ADMIN, Role.MEMBER, status=User.Status.SUSPENDED)
    assert capabilities_for(user) == frozenset()


def test_ordinary_member_cannot_review_or_publish(make_user):
    user = make_user(Role.MEMBER)
    assert not has_cap(user, Cap.REVIEW_GENEALOGY)
    assert not has_cap(user, Cap.PUBLISH)


def test_reviewer_cannot_publish(make_user):
    assert not has_cap(make_user(Role.REVIEWER, Role.MEMBER), Cap.PUBLISH)


def test_publisher_cannot_review_genealogy(make_user):
    assert not has_cap(make_user(Role.PUBLISHER, Role.MEMBER), Cap.REVIEW_GENEALOGY)


def test_admin_does_not_imply_editorial_roles(make_user):
    user = make_user(Role.ADMIN, Role.MEMBER)
    assert not has_cap(user, Cap.REVIEW_GENEALOGY)
    assert not has_cap(user, Cap.PUBLISH)
