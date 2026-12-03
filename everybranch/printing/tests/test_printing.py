"""Printing and preservation (SPEC §35–37, §47 "Printing and Preservation")."""

import hashlib
import io
import json
import re
import zipfile

import pytest
from django.urls import reverse
from pypdf import PdfReader

from everybranch.audit.models import AuditEvent
from everybranch.genealogy.models import Person
from everybranch.printing.models import JobKind, PrintJob, PrivacyMode
from everybranch.printing.worker import process, run_once


def run(user, kind, mode=PrivacyMode.DECEASED, **params) -> PrintJob:
    job = PrintJob.objects.create(
        kind=kind, privacy_mode=mode, params=params, title=f"Test {kind}", requested_by=user
    )
    return process(job)


def pages_text(job) -> list[str]:
    with job.file.open("rb") as handle:
        reader = PdfReader(io.BytesIO(handle.read()))
        return [page.extract_text() or "" for page in reader.pages]


@pytest.fixture
def lily(person):
    return person("Lily Whitlow")


# --- charts --------------------------------------------------------------------------------------
def test_pedigree_continues_on_further_charts_instead_of_shrinking(family, user, lily):
    job = run(
        user("contributor@example.test"),
        JobKind.PEDIGREE,
        PrivacyMode.PERMITTED,
        person_id=str(lily.pk),
        generations=8,
    )
    assert job.status == PrintJob.Status.DONE, job.error
    text = "\n".join(pages_text(job))
    assert job.pages >= 2
    assert "continued on chart 2" in text and "Pedigree chart 2" in text
    assert "Owen Brennan" in text  # reached through the continuation chart
    assert "appears again" in text  # pedigree collapse: George & Margaret were second cousins


def test_privacy_mode_decides_who_appears(family, user, person):
    josiah = person("Josiah Whitlow")
    deceased = run(
        user("relative@example.test"),
        JobKind.DESCENDANTS,
        PrivacyMode.DECEASED,
        person_id=str(josiah.pk),
        generations=7,
    )
    text = "\n".join(pages_text(deceased))
    assert "Samuel Whitlow" in text and "Mia" not in text and "Casey Hale" not in text
    assert "Private" in text
    permitted = run(
        user("relative@example.test"),
        JobKind.DESCENDANTS,
        PrivacyMode.PERMITTED,
        person_id=str(josiah.pk),
        generations=7,
    )
    text = "\n".join(pages_text(permitted))
    assert "Casey Hale" in text and "Mia Hale" in text  # Casey's own child
    assert "Lily Whitlow" not in text  # a cousin's child: first name only


def test_living_root_is_refused_in_deceased_mode(family, user, lily):
    job = run(
        user("contributor@example.test"),
        JobKind.PEDIGREE,
        PrivacyMode.DECEASED,
        person_id=str(lily.pk),
    )
    assert job.status == PrintJob.Status.FAILED
    assert "privacy setting" in job.error


def test_family_group_sheets(family, user, person):
    job = run(
        user("historian@example.test"),
        JobKind.GROUP_SHEET,
        PrivacyMode.DECEASED,
        person_id=str(person("Harold Whitlow").pk),
    )
    text = "\n".join(pages_text(job))
    assert "Betty Hale" in text and "Ellen Marsh" in text
    assert "Robert Whitlow" not in text  # living, excluded in deceased mode
    assert "adoptive" in text or "Private" in text


def test_register_numbers_generations(family, user, person):
    job = run(
        user("historian@example.test"),
        JobKind.REGISTER,
        PrivacyMode.DECEASED,
        person_id=str(person("Josiah Whitlow").pk),
        generations=3,
    )
    text = "\n".join(pages_text(job))
    assert "1. Josiah Whitlow" in text and "Generation 2" in text and "Generation 3" in text


# --- books -------------------------------------------------------------------------------------
def test_family_book_with_correct_index_page_numbers(family, user, person):
    job = run(
        user("historian@example.test"),
        JobKind.BOOK,
        PrivacyMode.DECEASED,
        person_id=str(person("Josiah Whitlow").pk),
        direction="descendants",
        generations=4,
    )
    assert job.status == PrintJob.Status.DONE, job.error
    pages = pages_text(job)
    full = "\n".join(pages)
    for heading in (
        "Contents",
        "Pedigree charts",
        "The people",
        "Index of names",
        "Photographs",
        "Family recipes",
    ):
        assert heading in full, heading
    assert "Edition of" in pages[0]
    assert "disputed" in full.lower()  # Margaret's birth year (labels print in capitals)
    # Index: "Brennan … Margaret (….) N" — page N must hold Margaret's biography.
    start = max(i for i, p in enumerate(pages) if "Index of names" in p)  # not the contents
    index_text = "\n".join(pages[start:])
    match = re.search(r"^Margaret\b[^\n]*?(\d+)\s*$", index_text, re.M)
    assert match, index_text[:2000]
    page_no = int(match.group(1))
    assert "Margaret Brennan" in pages[page_no - 1]
    # Maiden and married names are indexed too.
    assert re.search(r"Whitlow[\s\S]*Margaret \(married name\)", full)


def test_book_never_prints_living_people_in_deceased_mode(family, user, person):
    # Requested by the historian, whose own name (on the cover) isn't a person in the tree.
    job = run(
        user("historian@example.test"),
        JobKind.BOOK,
        PrivacyMode.DECEASED,
        person_id=str(person("Josiah Whitlow").pk),
        direction="descendants",
        generations=7,
    )
    full = "\n".join(pages_text(job))
    for living in Person.objects.exclude(privacy_tier="historical"):
        assert living.display_name not in full, living.display_name


def test_public_mode_uses_only_published_pages(family, user, person):
    job = run(
        user("relative@example.test"),
        JobKind.BOOK,
        PrivacyMode.PUBLIC,
        person_id=str(person("Josiah Whitlow").pk),
        direction="descendants",
        generations=3,
    )
    full = "\n".join(pages_text(job))
    assert "Eli Whitlow" in full  # published life page
    # Walter has no public life page and appears in no published photo or article.
    assert "Walter" not in full
    assert "Family recipes" not in full or "Soda Bread" in full


def test_book_generation_is_audited(family, user, person):
    run(
        user("historian@example.test"),
        JobKind.BOOK,
        PrivacyMode.DECEASED,
        person_id=str(person("Eli Whitlow").pk),
        sections=["biographies", "index"],
    )
    assert AuditEvent.objects.filter(action="archive.book_generated").exists()


# --- exports -------------------------------------------------------------------------------------
def test_full_archive_export_is_self_describing(family, user):
    job = run(user("admin@example.test"), JobKind.ARCHIVE, PrivacyMode.PERMITTED, full=True)
    assert job.status == PrintJob.Status.DONE, job.error
    with job.file.open("rb") as handle:
        archive = zipfile.ZipFile(io.BytesIO(handle.read()))
    names = set(archive.namelist())
    assert {
        "manifest.json",
        "README.txt",
        "family.ged",
        "data/people.jsonl",
        "data/facts.jsonl",
    } <= names
    manifest = json.loads(archive.read("manifest.json"))
    assert manifest["files"]["data/people.jsonl"]["records"] == Person.objects.count()
    for name, entry in manifest["files"].items():
        assert hashlib.sha256(archive.read(name)).hexdigest() == entry["sha256"], name
    assert any(n.startswith("media/originals/") for n in names)
    contributors = archive.read("data/contributors.jsonl").decode()
    assert "password" not in contributors and "@example.test" not in contributors
    facts = [json.loads(line) for line in archive.read("data/facts.jsonl").decode().splitlines()]
    assert any(f["confidence"] == "disputed" for f in facts)  # claims survive export
    assert AuditEvent.objects.filter(action="archive.archive_generated").exists()


def test_gedcom_dates_and_privacy(family, user):
    job = run(user("relative@example.test"), JobKind.GEDCOM, PrivacyMode.DECEASED)
    with job.file.open("rb") as handle:
        ged = handle.read().decode()
    assert ged.startswith("0 HEAD") and ged.rstrip().endswith("0 TRLR")
    assert "2 DATE ABT 1852" in ged and "2 DATE BET 1923 AND 1925" in ged
    assert "2 DATE 12 MAR 1848" in ged
    assert "Casey" not in ged and "Lily" not in ged
    assert "2 PEDI adopted" not in ged  # Daniel (adopted) is living, so excluded


# --- access to jobs ------------------------------------------------------------------------------
def test_members_cannot_export_the_whole_archive(client, family, user):
    client.force_login(user("relative@example.test"))
    assert client.get(reverse("printing:archive")).status_code == 403
    assert client.post(reverse("printing:archive_start"), {"kind": "archive"}).status_code == 403
    client.force_login(user("admin@example.test"))
    assert client.post(reverse("printing:archive_start"), {"kind": "archive"}).status_code == 302


def test_downloads_belong_to_the_requester(client, family, user, person):
    job = run(
        user("contributor@example.test"),
        JobKind.GROUP_SHEET,
        PrivacyMode.DECEASED,
        person_id=str(person("Samuel Whitlow").pk),
    )
    url = reverse("printing:download", args=[job.pk])
    client.force_login(user("relative@example.test"))
    assert client.get(url).status_code == 404
    client.force_login(user("contributor@example.test"))
    response = client.get(url)
    assert response.status_code == 200 and response["Content-Type"] == "application/pdf"


def test_print_page_queues_a_job_and_worker_completes_it(client, family, user, person):
    client.force_login(user("relative@example.test"))
    client.post(
        reverse("printing:center"),
        {
            "kind": "pedigree",
            "privacy_mode": "deceased",
            "generations": "4",
            "person_id": person("Samuel Whitlow").pk,
        },
    )
    job = PrintJob.objects.filter(requested_by__email="relative@example.test").latest("created_at")
    assert job.status == PrintJob.Status.QUEUED
    assert run_once()
    job.refresh_from_db()
    assert job.status == PrintJob.Status.DONE and job.pages >= 1
    assert "Download" in client.get(reverse("printing:center")).content.decode()


def test_public_gedcom_carries_only_the_published_page(family, user, person):
    """Public mode means the published snapshot: a fact added after publication, or a name
    that was never published, must not leak into a shared GEDCOM file."""
    from everybranch.core.fuzzydate import FuzzyDate
    from everybranch.core.models import set_fuzzy
    from everybranch.genealogy.models import Fact, FactType, NameType, PersonName

    eli = person("Eli Whitlow")  # has a published life page
    later = Fact(person=eli, fact_type=FactType.RESIDENCE, value="Secret Street")
    set_fuzzy(later, FuzzyDate.parse("1901"))
    later.save()
    PersonName.objects.create(person=eli, given="Hidden", name_type=NameType.NICKNAME)

    job = run(user("relative@example.test"), JobKind.GEDCOM, PrivacyMode.PUBLIC)
    with job.file.open("rb") as handle:
        ged = handle.read().decode()
    assert "Eli Whitlow" in ged
    assert "Secret Street" not in ged and "Hidden" not in ged
    assert "Walter" not in ged  # no published page


def test_gedcom_lines_never_contain_line_breaks(family, user, person):
    from everybranch.genealogy.models import PersonName

    name = PersonName.objects.filter(person=person("Eli Whitlow"), is_preferred=True).first()
    name.given = "Eli\n0 @X1@ INDI"
    name.save()
    job = run(user("admin@example.test"), JobKind.GEDCOM, PrivacyMode.PERMITTED)
    with job.file.open("rb") as handle:
        ged = handle.read().decode()
    assert "\n0 @X1@ INDI" not in ged
