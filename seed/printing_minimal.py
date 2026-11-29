"""Example print jobs (SPEC §43 "previously generated family book examples").

In development the examples are rendered straight away so there's something to download. In
tests they stay queued, which keeps the test suite fast and also covers the "waiting" state.
"""

from django.conf import settings

from everybranch.genealogy.models import Person
from everybranch.printing.models import JobKind, PrintJob, PrivacyMode
from everybranch.printing.worker import process


def build(users: dict) -> None:
    eleanor, casey = users["historian@example.test"], users["relative@example.test"]
    josiah = Person.objects.get(display_name="Josiah Whitlow")
    jobs = [
        PrintJob.objects.create(
            kind=JobKind.BOOK,
            privacy_mode=PrivacyMode.DECEASED,
            requested_by=eleanor,
            title="The Whitlows of Ashford County",
            params={"person_id": str(josiah.pk), "direction": "descendants", "generations": 4},
        ),
        PrintJob.objects.create(
            kind=JobKind.PEDIGREE,
            privacy_mode=PrivacyMode.PERMITTED,
            requested_by=casey,
            title="Pedigree of Mia Hale",
            params={
                "person_id": str(Person.objects.get(display_name="Mia Hale").pk),
                "generations": 8,
            },
        ),
    ]
    if settings.EVERYBRANCH_ENV == "development":
        for job in jobs:
            process(job)
