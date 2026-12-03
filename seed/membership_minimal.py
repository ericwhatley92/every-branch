"""Seeded membership workflow states (SPEC §41, §43). All people are fictional."""

from datetime import timedelta

from django.utils import timezone

from everybranch.accounts.models import User
from everybranch.genealogy.models import Circle, Person
from everybranch.membership import services
from everybranch.membership.models import AccessRequest, Invitation, LinkRequest, SiteSettings
from everybranch.policy import Role

from .datasets_common import DEV_PASSWORD


def build(users: dict) -> None:
    admin, priya = users["admin@example.test"], users["contributor@example.test"]
    whitlow = Circle.objects.get(slug="whitlow-brennan")
    SiteSettings.load()

    # Access requests in each state.
    services.submit_access_request(
        name="Sam Delacroix",
        email="applicant@example.test",
        connection="I'm Anne Delacroix's son — Dorothy was my grandmother.",
        known_relatives="Dorothy and Frank Delacroix, Harold Whitlow",
    )
    asked = services.submit_access_request(
        name="Pat Lindqvist",
        email="pat.lindqvist@example.test",
        connection="I think we're related through Clara Lindqvist?",
    )
    services.ask_requester(asked, admin, "Which of Clara's siblings is your ancestor?")
    declined = services.submit_access_request(
        name="Genealogy Research Co.",
        email="sales@example.test",
        connection="We'd love to help digitize your records for a fee.",
    )
    services.decline_request(declined, admin, "Commercial request.")

    # Approved request → active invitation for the "invited" account (link is in the dev inbox).
    approved = services.submit_access_request(
        name="Taylor Marchetti",
        email="invited@example.test",
        connection="Rose Marchetti was my great-great-aunt.",
    )
    services.approve_request(approved, admin, roles=[Role.MEMBER], circles=[whitlow])

    # Accepted, expired and revoked invitations.
    accepted, _ = services.create_invitation(inviter=admin, name="Ngozi Okafor", email="")
    Invitation.objects.filter(pk=accepted.pk).update(
        status=Invitation.Status.ACCEPTED,
        accepted_by=users["cousin@example.test"],
        accepted_at=timezone.now() - timedelta(days=60),
    )
    expired, _ = services.create_invitation(
        inviter=priya, name="Old Friend", relationship="family friend"
    )
    Invitation.objects.filter(pk=expired.pk).update(expires_at=timezone.now() - timedelta(days=3))
    revoked, _ = services.create_invitation(
        inviter=admin, name="Wrong Address", email="typo@example.test"
    )
    services.revoke_invitation(revoked, admin)

    # A member invited her brother; he accepted and is waiting for approval. (Member invitations
    # normally let people straight in; approval is on just for this example of the other rule.)
    SiteSettings.objects.update_or_create(pk=1, defaults={"member_invites_need_approval": True})
    sponsored, token = services.create_invitation(
        inviter=priya, name="Jamie Lindqvist", relationship="my brother", circles=[whitlow]
    )
    jamie = services.accept_invitation(
        token, display_name="Jamie Lindqvist", email="pending@example.test", password=DEV_PASSWORD
    )
    User.objects.filter(pk=jamie.pk).update(is_dev_seed=True)
    SiteSettings.objects.filter(pk=1).update(member_invites_need_approval=False)

    # Someone says a life page is theirs.
    LinkRequest.objects.create(
        user=users["editor@example.test"],
        person=Person.objects.get(display_name="Thomas Hale"),
        note="I go by Theo — Thomas is my legal name.",
    )

    assert AccessRequest.objects.count() == 4
