"""Genealogy collaboration (SPEC §21–23, §47 "Genealogy Collaboration" & "Conflicting Evidence")."""

import pytest
from django.core.exceptions import PermissionDenied
from django.urls import reverse

from everybranch.audit.models import AuditEvent
from everybranch.contributions import services
from everybranch.contributions.models import ChangeSet, ChangeSetStatus, ChangeStatus, Op
from everybranch.contributions.ops import ApplyMode, ChangeError, Decision
from everybranch.genealogy.models import (
    Confidence,
    Fact,
    FactType,
    ParentChild,
    Person,
    PersonCircle,
    ReviewStatus,
)
from everybranch.outbox.models import OutboundEmail


@pytest.fixture
def db_email(settings):
    settings.EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"


def birth(person):
    return Fact.objects.get(person=person, fact_type=FactType.BIRTH, is_preferred=True)


def page(client, url, **params):
    return client.get(url, params).content.decode()


def act(client, changeset, action, body="", **fields):
    return client.post(
        reverse("contributions:act", args=[changeset.pk]),
        {"action": action, "body": body, **fields},
    )


# --- the full journey through the real pages -------------------------------------------------
def test_birth_date_correction_journey(
    client, family, user, person, db_email, django_capture_on_commit_callbacks
):
    priya, eleanor = user("contributor@example.test"), user("historian@example.test")
    hannah = person("Hannah Brennan")
    old = birth(hannah)

    # 1–3. Member finds a relative and proposes a correction with evidence.
    client.force_login(priya)
    profile = page(client, reverse("genealogy:person", args=[hannah.pk]))
    assert "Suggest a correction" in profile
    url = reverse("contributions:suggest_fact", args=[hannah.pk])
    response = client.post(
        f"{url}?fact={old.pk}",
        {
            "fact_id": old.pk,
            "fact_type": FactType.BIRTH,
            "date": "March 1851",
            "place": "Kilcarra",
            "reason": "Parish register transcription.",
            "new_source_title": "Kilcarra parish register",
            "new_source_type": "other",
            "new_source_derivation": "derivative",
            "source_detail": "Entry 112",
        },
    )
    changeset = ChangeSet.objects.filter(submitter=priya).latest("created_at")
    assert response.status_code == 302
    assert changeset.status == ChangeSetStatus.SUBMITTED
    assert birth(hannah).pk == old.pk  # nothing changed yet

    # 4–5. Reviewer compares and asks for more information.
    client.force_login(eleanor)
    review = page(client, reverse("contributions:detail", args=[changeset.pk]))
    assert "The archive says now" in review and "about 1852" in review and "March 1851" in review
    with django_capture_on_commit_callbacks(execute=True):
        act(client, changeset, "request_info", "Is the register an original or a transcription?")
    changeset.refresh_from_db()
    assert changeset.status == ChangeSetStatus.NEEDS_INFO
    mail = OutboundEmail.objects.get(to=[priya.email])
    assert "question about your EveryBranch contribution" in mail.subject

    # 6. Member responds.
    client.force_login(priya)
    act(client, changeset, "respond", "A typed transcription made by the parish in 1990.")
    changeset.refresh_from_db()
    assert changeset.status == ChangeSetStatus.UNDER_REVIEW

    # 7. Reviewer approves.
    client.force_login(eleanor)
    change = changeset.changes.get()
    act(
        client,
        changeset,
        f"approve:{change.pk}",
        **{
            f"{change.pk}-mode": ApplyMode.PREFER_NEW,
            f"{change.pk}-confidence": "probable",
            f"{change.pk}-note": "Thanks, Priya.",
        },
    )
    changeset.refresh_from_db()
    assert changeset.status == ChangeSetStatus.APPROVED

    # 8–9. Profile shows the new value; the old claim is still there as an alternative.
    hannah.refresh_from_db()
    assert hannah.birth.display() == "March 1851"
    client.force_login(user("relative@example.test"))
    profile = page(client, reverse("genealogy:person", args=[hannah.pk]))
    assert "March 1851" in profile and "about 1852" in profile
    assert "Other records disagree" in profile
    assert "Kilcarra parish register" in profile  # evidence travelled with the claim
    old.refresh_from_db()
    assert old.review_status == ReviewStatus.ACCEPTED and not old.is_preferred

    # 10. Audit history records the decision.
    actions = set(
        AuditEvent.objects.filter(context__changeset=str(changeset.pk)).values_list(
            "action", flat=True
        )
    )
    assert {
        "genealogy.contribution_submitted",
        "genealogy.info_requested",
        "genealogy.info_provided",
        "genealogy.change_approved",
    } <= actions


def test_conflicting_evidence_kept_as_disputed_alternative(family, user, person):
    priya, eleanor = user("contributor@example.test"), user("historian@example.test")
    josiah = person("Josiah Whitlow")
    old = birth(josiah)
    cs = services.create_changeset(
        submitter=priya,
        title="Different birth year",
        reason="An 1850 census gives age 1.",
        subject=josiah,
        changes=[
            {
                "op": Op.CORRECT_FACT,
                "target_fact": old,
                "payload": {"fact_type": "birth", "date": "1849"},
            }
        ],
    )
    services.approve(
        cs.changes.get(),
        eleanor,
        Decision(mode=ApplyMode.ALTERNATIVE, confidence=Confidence.DISPUTED, mark_disputed=True),
    )
    old.refresh_from_db()
    assert old.is_preferred and old.confidence == Confidence.DISPUTED
    alt = Fact.objects.get(person=josiah, fact_type="birth", is_preferred=False)
    assert alt.date.display() == "1849" and alt.confidence == Confidence.DISPUTED


# --- authorization -------------------------------------------------------------------------
def test_ordinary_member_cannot_approve(client, family, user):
    cs = ChangeSet.objects.filter(status=ChangeSetStatus.SUBMITTED).first()
    client.force_login(user("relative@example.test"))
    change = cs.changes.first()
    response = act(client, cs, f"approve:{change.pk}")
    assert response.status_code in (403, 404)
    change.refresh_from_db()
    assert change.status == ChangeStatus.PENDING


def test_publisher_cannot_approve_genealogy(family, user):
    cs = ChangeSet.objects.filter(status=ChangeSetStatus.SUBMITTED).first()
    with pytest.raises(PermissionDenied):
        services.approve(cs.changes.first(), user("editor@example.test"), Decision())


def test_review_queue_requires_reviewer(client, family, user):
    client.force_login(user("editor@example.test"))
    assert client.get(reverse("contributions:queue")).status_code == 403
    client.force_login(user("historian@example.test"))
    assert client.get(reverse("contributions:queue")).status_code == 200


def test_members_only_see_their_own_contributions(client, family, user):
    casey_cs = ChangeSet.objects.filter(submitter__email="relative@example.test").first()
    client.force_login(user("contributor@example.test"))
    assert client.get(reverse("contributions:detail", args=[casey_cs.pk])).status_code == 404
    client.force_login(user("relative@example.test"))
    assert client.get(reverse("contributions:detail", args=[casey_cs.pk])).status_code == 200


def test_cannot_contribute_about_people_you_cannot_fully_see(client, family, user, person):
    client.force_login(user("cousin@example.test"))
    for name in ("Mia Hale", "Casey Hale", "Lily Whitlow"):
        url = reverse("contributions:suggest_fact", args=[person(name).pk])
        assert client.get(url).status_code == 404, name


def test_restricted_fact_cannot_be_targeted_by_members(client, family, user, person):
    daniel = person("Daniel Whitlow")
    adoption = Fact.objects.get(person=daniel, fact_type="adoption")
    client.force_login(user("relative@example.test"))
    url = reverse("contributions:suggest_fact", args=[daniel.pk])
    assert client.get(url, {"fact": adoption.pk}).status_code == 404


# --- review mechanics ----------------------------------------------------------------------
def test_partial_approval(family, user, person):
    priya, eleanor = user("contributor@example.test"), user("historian@example.test")
    ada = person("Ada Whitlow")
    cs = services.create_changeset(
        submitter=priya,
        title="Ada",
        reason="Letters",
        subject=ada,
        changes=[
            {
                "op": Op.ADD_FACT,
                "target_person": ada,
                "payload": {"fact_type": "residence", "date": "1900", "place": "Millbrook"},
            },
            {
                "op": Op.ADD_NAME,
                "target_person": ada,
                "payload": {"name_type": "nickname", "given": "Addie"},
            },
        ],
    )
    first, second = cs.changes.all()
    services.approve(first, eleanor, Decision())
    cs.refresh_from_db()
    assert cs.status == ChangeSetStatus.UNDER_REVIEW
    services.reject(second, eleanor, "No evidence.")
    cs.refresh_from_db()
    assert cs.status == ChangeSetStatus.PARTIALLY_APPROVED


def test_stale_proposal_needs_acknowledgement(family, user):
    eleanor = user("historian@example.test")
    stale = ChangeSet.objects.get(title="Samuel was a farrier").changes.get()
    with pytest.raises(ChangeError, match="changed since"):
        services.approve(stale, eleanor, Decision())
    stale.refresh_from_db()
    assert stale.status == ChangeStatus.PENDING
    services.approve(stale, eleanor, Decision(mode=ApplyMode.ALTERNATIVE, acknowledge_stale=True))
    stale.refresh_from_db()
    assert stale.status == ChangeStatus.APPROVED


def test_cycle_proposal_cannot_be_approved(client, family, user, person):
    eleanor = user("historian@example.test")
    cs = ChangeSet.objects.get(title="George's father?")
    client.force_login(eleanor)
    assert "be approved: " in page(client, reverse("contributions:detail", args=[cs.pk]))
    with pytest.raises(ChangeError, match="ancestor"):
        services.approve(cs.changes.get(), eleanor, Decision())
    assert not ParentChild.objects.filter(
        parent=person("Harold Whitlow"), child=person("George Whitlow")
    ).exists()


def test_cycle_proposal_cannot_be_submitted(family, user, person):
    with pytest.raises(ChangeError, match="ancestor"):
        services.create_changeset(
            submitter=user("contributor@example.test"),
            title="x",
            reason="y",
            changes=[
                {
                    "op": Op.ADD_PARENT_LINK,
                    "payload": {
                        "parent_id": str(person("Lily Whitlow").pk),
                        "child_id": str(person("Josiah Whitlow").pk),
                    },
                }
            ],
        )


def test_revert_restores_previous_claim_and_keeps_history(family, user, person):
    priya, eleanor = user("contributor@example.test"), user("historian@example.test")
    edith = person("Edith Whitlow")
    old = birth(edith)
    cs = services.create_changeset(
        submitter=priya,
        title="Edith",
        reason="r",
        subject=edith,
        changes=[
            {
                "op": Op.CORRECT_FACT,
                "target_fact": old,
                "payload": {"fact_type": "birth", "date": "1903"},
            }
        ],
    )
    change = cs.changes.get()
    services.approve(change, eleanor, Decision(mode=ApplyMode.REPLACE))
    edith.refresh_from_db()
    assert edith.birth.display() == "1903"
    services.revert(change, eleanor, "The 1903 date was a typo in the transcription.")
    edith.refresh_from_db()
    old.refresh_from_db()
    assert edith.birth.display() == "1902"
    assert old.is_preferred and old.review_status == ReviewStatus.ACCEPTED
    new = Fact.objects.get(pk=change.applied["fact"])
    assert new.review_status == ReviewStatus.RETRACTED
    actions = list(
        AuditEvent.objects.filter(context__changeset=str(cs.pk)).values_list("action", flat=True)
    )
    assert "genealogy.change_approved" in actions and "genealogy.change_reverted" in actions


def test_revert_requires_a_reason(family, user):
    eleanor = user("historian@example.test")
    approved = ChangeSet.objects.get(title="Eli's Purple Heart").changes.get()
    with pytest.raises(ChangeError):
        services.revert(approved, eleanor, "  ")


# --- adding people and relationships ---------------------------------------------------------
def test_add_relative_creates_person_link_and_coverage(family, user, person):
    priya, eleanor = user("contributor@example.test"), user("historian@example.test")
    owen = person("Owen Whitlow")
    cs = services.create_changeset(
        submitter=priya,
        title="Owen's baby sister",
        reason="Born last month!",
        subject=owen,
        changes=[
            {
                "op": Op.ADD_PERSON,
                "target_person": person("Rowan Whitlow"),
                "payload": {
                    "relationship": "child",
                    "given": "Iris",
                    "surname": "Whitlow",
                    "sex": "female",
                    "living_status": "living",
                    "born": "October 2026",
                },
            }
        ],
    )
    services.approve(cs.changes.get(), eleanor, Decision(confidence=Confidence.VERIFIED))
    iris = Person.objects.get(display_name="Iris Whitlow")
    assert iris.privacy_tier == "minor"
    assert ParentChild.objects.filter(parent=person("Rowan Whitlow"), child=iris).exists()
    assert PersonCircle.objects.filter(person=iris).count() == 2  # both family circles


def test_duplicate_warning_when_adding_a_relative(client, family, user, person):
    client.force_login(user("relative@example.test"))
    michael = person("Michael Brennan")
    url = reverse("contributions:add_relative", args=[michael.pk])
    body = client.post(
        url,
        {
            "relationship": "child",
            "given": "Margaret",
            "surname": "Brennan",
            "sex": "female",
            "living_status": "deceased",
            "born": "1901",
            "reason": "She's his daughter",
        },
    ).content.decode()
    assert "Is this someone who" in body and "Margaret Brennan" in body
    assert not ChangeSet.objects.filter(title__contains="Margaret Brennan as child").exists()


def test_connect_partners_and_add_name_and_source(family, user, person):
    priya, eleanor = user("contributor@example.test"), user("historian@example.test")
    edith, john = person("Edith Whitlow"), person("John Hale", summary__startswith="A different")
    cs = services.create_changeset(
        submitter=priya,
        title="Many things",
        reason="r",
        changes=[
            {
                "op": Op.ADD_UNION,
                "payload": {
                    "partner_a": str(edith.pk),
                    "partner_b": str(john.pk),
                    "married": "1925",
                },
            },
            {
                "op": Op.ADD_NAME,
                "target_person": edith,
                "payload": {"name_type": "nickname", "given": "Edie"},
            },
            {
                "op": Op.ADD_SOURCE,
                "target_person": edith,
                "target_fact": birth(edith),
                "payload": {
                    "evidence": {
                        "new_source": {"title": "Edith's baptism card", "source_type": "other"}
                    }
                },
            },
        ],
    )
    for change in cs.changes.all():
        services.approve(change, eleanor, Decision())
    assert edith.names.filter(given="Edie").exists()
    assert birth(edith).citations.filter(source__title="Edith's baptism card").exists()
    cs.refresh_from_db()
    assert cs.status == ChangeSetStatus.APPROVED


def test_invalid_date_is_explained(client, family, user, person):
    client.force_login(user("relative@example.test"))
    url = reverse("contributions:suggest_fact", args=[person("Ada Whitlow").pk])
    body = client.post(
        url, {"fact_type": "residence", "date": "February 30, 1900", "reason": "x"}
    ).content.decode()
    assert "exist in that month" in body


def test_draft_submit_and_withdraw(family, user, person):
    priya = user("contributor@example.test")
    ada = person("Ada Whitlow")
    cs = services.create_changeset(
        submitter=priya,
        title="Draft",
        reason="r",
        draft=True,
        subject=ada,
        changes=[
            {
                "op": Op.ADD_NAME,
                "target_person": ada,
                "payload": {"name_type": "nickname", "given": "Addie"},
            }
        ],
    )
    assert cs.status == ChangeSetStatus.DRAFT
    services.submit_draft(cs, priya)
    assert cs.status == ChangeSetStatus.SUBMITTED
    with pytest.raises(PermissionDenied):
        services.withdraw(cs, user("relative@example.test"))
    services.withdraw(cs, priya)
    assert cs.status == ChangeSetStatus.WITHDRAWN


def test_seed_covers_every_workflow_state(family):
    statuses = set(ChangeSet.objects.values_list("status", flat=True))
    assert statuses == set(ChangeSetStatus.values)
    assert set(Fact.objects.values_list("review_status", flat=True)) >= {"accepted", "retracted"}
