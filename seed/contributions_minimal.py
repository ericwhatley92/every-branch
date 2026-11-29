"""Seeded contributions in every workflow state (SPEC §43), created through the real services.

All fictional. Two items are inserted directly to represent proposals that became invalid after
they were written (an ancestry cycle), so the review screen's validation can be tried out.
"""

from datetime import timedelta

from django.utils import timezone

from everybranch.contributions import services
from everybranch.contributions.models import (
    ChangeSet,
    ChangeSetStatus,
    ChangeStatus,
    Op,
    ProposedChange,
)
from everybranch.contributions.ops import ApplyMode, Decision
from everybranch.genealogy.models import Confidence, Fact, FactType, Person

ORIGINAL = "original"


def _p(name: str, **extra) -> Person:
    return Person.objects.get(display_name=name, **extra)


def _fact(person: str, fact_type: str) -> Fact:
    return (
        Fact.objects.get(person=_p(person), fact_type=fact_type, is_preferred=True)
        if fact_type in ("birth", "death")
        else Fact.objects.filter(person=_p(person), fact_type=fact_type).first()
    )


def _ev(title, source_type="other", derivation=ORIGINAL, detail=""):
    return {
        "new_source": {"title": title, "source_type": source_type, "derivation": derivation},
        "detail": detail,
    }


def _one(submitter, title, reason, op, payload, subject, **targets):
    return services.create_changeset(
        submitter=submitter,
        title=title,
        reason=reason,
        subject=subject,
        changes=[{"op": op, "payload": payload, **targets}],
    )


def build(users: dict) -> None:
    priya, casey, ngozi = (
        users["contributor@example.test"],
        users["relative@example.test"],
        users["cousin@example.test"],
    )
    eleanor = users["historian@example.test"]
    now = timezone.now()

    # 1. Submitted: a birth-date correction with evidence.
    hannah = _p("Hannah Brennan")
    _one(
        priya,
        "Hannah's baptism record says 1851",
        "I found Hannah in a transcription of the Kilcarra parish register.",
        Op.CORRECT_FACT,
        {
            "fact_type": FactType.BIRTH,
            "date": "March 1851",
            "place": "Kilcarra",
            "evidence": _ev(
                "Kilcarra parish baptism register (transcription)",
                "other",
                "derivative",
                "Entry 112, 1851",
            ),
        },
        hannah,
        target_fact=_fact("Hannah Brennan", FactType.BIRTH),
    )

    # 2. Submitted: a new detail, from memory.
    _one(
        casey,
        "Grandpa Harold's job at the tool works",
        "Mom always said he worked at Fairhaven Tool & Die until he retired.",
        Op.ADD_FACT,
        {
            "fact_type": FactType.OCCUPATION,
            "date": "the 1950s",
            "place": "Fairhaven",
            "value": "Machinist, Fairhaven Tool & Die",
            "evidence": _ev("Family recollection (Linda Whitlow)", "testimony", "testimony"),
        },
        _p("Harold Whitlow"),
        target_person=_p("Harold Whitlow"),
    )

    # 3. Under review: another name.
    cs = _one(
        priya,
        "Martha's married name",
        "Her name appears as Martha Pryce in a 1915 church directory.",
        Op.ADD_NAME,
        {"name_type": "married", "given": "Martha", "surname": "Pryce"},
        _p("Martha Whitlow"),
        target_person=_p("Martha Whitlow"),
    )
    services.start_review(cs, eleanor)

    # 4. Needs information: a new relative.
    cs = _one(
        casey,
        "Betty Hale's father",
        "I think Grandma Betty's father was called Walter.",
        Op.ADD_PERSON,
        {
            "relationship": "parent",
            "given": "Walter",
            "surname": "Hale",
            "sex": "male",
            "living_status": "deceased",
            "born": "abt 1900",
            "parent_kind": "biological",
        },
        _p("Betty Hale"),
        target_person=_p("Betty Hale"),
    )
    services.request_info(
        cs,
        eleanor,
        "Thanks, Casey! Where does the name Walter come from? "
        "A letter, a document, or a family story?",
    )

    # 5. Approved, with evidence.
    cs = _one(
        priya,
        "Eli's Purple Heart",
        "The casualty card notes the award; Dorothy also mentions it.",
        Op.ADD_FACT,
        {"fact_type": FactType.ACHIEVEMENT, "date": "1918", "value": "Purple Heart (posthumous)"},
        _p("Eli Whitlow"),
        target_person=_p("Eli Whitlow"),
    )
    services.approve(
        cs.changes.get(),
        eleanor,
        Decision(confidence=Confidence.PROBABLE),
        "Thank you, Priya. Lovely find.",
    )

    # 6. Partially approved.
    linda = _p("Linda Whitlow")
    cs = services.create_changeset(
        submitter=casey,
        title="Mom's details",
        subject=linda,
        reason="From my own memory and Mom's letters.",
        changes=[
            {
                "op": Op.ADD_FACT,
                "target_person": linda,
                "payload": {"fact_type": FactType.RESIDENCE, "date": "1975", "place": "Fairhaven"},
            },
            {
                "op": Op.ADD_NAME,
                "target_person": linda,
                "payload": {"name_type": "nickname", "given": "Lindy"},
            },
        ],
    )
    first, second = cs.changes.all()
    services.approve(first, eleanor, Decision(confidence=Confidence.VERIFIED))
    services.reject(second, eleanor, "Only one letter uses it; let's leave it out for now.")

    # 7. Not accepted.
    cs = _one(
        ngozi,
        "Joseph's birth year",
        "Someone at the reunion said he was born in 1885.",
        Op.CORRECT_FACT,
        {"fact_type": FactType.BIRTH, "date": "1885"},
        _p("Joseph Okafor"),
        target_fact=_fact("Joseph Okafor", FactType.BIRTH),
    )
    services.reject(
        cs.changes.get(),
        eleanor,
        "His 1921 arrival record gives his age as 31, which fits 1890 better.",
    )

    # 8. Stale: proposed, then the same detail was changed by an approved correction.
    samuel_job = Fact.objects.get(person=_p("Samuel Whitlow"), fact_type=FactType.OCCUPATION)
    _one(
        priya,
        "Samuel was a farrier",
        "His obituary calls him a farrier.",
        Op.CORRECT_FACT,
        {"fact_type": FactType.OCCUPATION, "date": "1910", "value": "Farrier"},
        _p("Samuel Whitlow"),
        target_fact=samuel_job,
    )
    cs = _one(
        casey,
        "Samuel the blacksmith",
        "The 1910 census lists him as a blacksmith.",
        Op.CORRECT_FACT,
        {"fact_type": FactType.OCCUPATION, "date": "1910", "value": "Blacksmith"},
        _p("Samuel Whitlow"),
        target_fact=samuel_job,
    )
    services.approve(
        cs.changes.get(),
        eleanor,
        Decision(mode=ApplyMode.ALTERNATIVE, confidence=Confidence.PROBABLE),
    )

    # 9. Approved as a disputed alternative (conflicting evidence).
    cs = _one(
        casey,
        "Nan may have died in December 1919",
        "Her funeral card in the family Bible says December 1919.",
        Op.CORRECT_FACT,
        {
            "fact_type": FactType.DEATH,
            "date": "December 1919",
            "place": "Millbrook",
            "evidence": _ev("Funeral card tucked in the Whitlow Bible", "family_bible"),
        },
        hannah,
        target_fact=_fact("Hannah Brennan", FactType.DEATH),
    )
    services.approve(
        cs.changes.get(),
        eleanor,
        Decision(mode=ApplyMode.ALTERNATIVE, confidence=Confidence.DISPUTED, mark_disputed=True),
        "Both dates have some support; keeping January 1920 shown for now.",
    )

    # 10. Approved, then reversed.
    cs = _one(
        priya,
        "Ruth's graduation",
        "Found in a 1904 school program.",
        Op.ADD_FACT,
        {"fact_type": FactType.GRADUATION, "date": "1904", "value": "Millbrook Normal School"},
        _p("Ruth Whitlow"),
        target_person=_p("Ruth Whitlow"),
    )
    change = cs.changes.get()
    services.approve(change, eleanor, Decision())
    services.revert(change, eleanor, "Wrong Ruth: the program lists Ruth Thorne, not Ruth Whitlow.")

    # 11. Withdrawn and 12. Draft.
    cs = _one(
        ngozi,
        "Esther's maiden name",
        "Maybe Esther Nwosu?",
        Op.ADD_NAME,
        {"name_type": "alias", "given": "Esther", "surname": "Nwosu"},
        _p("Esther"),
        target_person=_p("Esther"),
    )
    services.withdraw(cs, ngozi)
    services.create_changeset(
        submitter=ngozi,
        title="Grandma Ruth's wedding photo caption",
        draft=True,
        reason="The back of the photo says “Ruth & Samuel, 1949”.",
        subject=_p("Ruth Adeyemi"),
        changes=[
            {
                "op": Op.ADD_SOURCE,
                "target_person": _p("Ruth Adeyemi"),
                "payload": {"evidence": _ev("Wedding photograph, inscribed on the back", "other")},
            }
        ],
    )

    # 13–14. Proposals that would create an ancestry cycle (validation demo).
    harold, george = _p("Harold Whitlow"), _p("George Whitlow")
    for status in (ChangeSetStatus.SUBMITTED, ChangeSetStatus.REJECTED):
        cs = ChangeSet.objects.create(
            submitter=priya,
            subject=george,
            status=status,
            submitted_at=now - timedelta(days=40),
            title="George's father?"
            if status == ChangeSetStatus.SUBMITTED
            else "Harold as George's parent",
            reason="A typed family tree from the 1980s seems to show this.",
        )
        ProposedChange.objects.create(
            changeset=cs,
            op=Op.ADD_PARENT_LINK,
            payload={"parent_id": str(harold.pk), "child_id": str(george.pk), "kind": "biological"},
            status=ChangeStatus.PENDING
            if status == ChangeSetStatus.SUBMITTED
            else ChangeStatus.REJECTED,
            reviewer_note=""
            if status == ChangeSetStatus.SUBMITTED
            else "Harold is George's son, so this would make George his own grandfather.",
        )

    # Spread submission dates over recent months so the archive feels lived-in.
    for i, cs in enumerate(
        ChangeSet.objects.exclude(status=ChangeSetStatus.DRAFT).order_by("created_at")
    ):
        when = now - timedelta(days=90 - i * 6)
        ChangeSet.objects.filter(pk=cs.pk).update(submitted_at=when, created_at=when)
