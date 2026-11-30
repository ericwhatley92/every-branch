"""GEDCOM import: parsing, preview with matches, import as unverified, privacy, undo."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from everybranch.audit.models import AuditEvent
from everybranch.genealogy import gedcom_import as gi
from everybranch.genealogy.models import (
    Confidence,
    Fact,
    GedcomImport,
    ParentChild,
    Person,
    PrivacyTier,
    ReviewStatus,
    Visibility,
)

# A small, entirely fictional file in the shape other programs export.
SAMPLE = """0 HEAD
1 SOUR FICTIONAL_TREE_APP
1 GEDC
2 VERS 5.5.1
1 CHAR UTF-8
0 @I1@ INDI
1 NAME Ambrose /Quillfeather/
1 SEX M
1 BIRT
2 DATE ABT 1840
2 PLAC Wrenford, Ashford County, Ohio, USA
1 DEAT
2 DATE 12 MAR 1901
1 OCCU Cooper
1 FAMS @F1@
0 @I2@ INDI
1 NAME Temperance /Oddway/
1 SEX F
1 BIRT
2 DATE BET 1842 AND 1845
1 DEAT
2 DATE 1910
1 FAMS @F1@
0 @I3@ INDI
1 NAME Lettice /Quillfeather/
1 SEX F
1 BIRT
2 DATE 4 JUN 1866
1 FAMC @F1@
0 @I4@ INDI
1 NAME Barnaby /Quillfeather/
1 SEX M
1 BIRT
2 DATE 1990
1 FAMC @F1@
2 PEDI adopted
1 NOTE Adopted as an
2 CONT adult (fictional).
0 @I5@ INDI
1 NAME Margaret /Brennan/
1 SEX F
1 BIRT
2 DATE 1901
0 @F1@ FAM
1 HUSB @I1@
1 WIFE @I2@
1 MARR
2 DATE 1864
1 CHIL @I3@
1 CHIL @I4@
0 TRLR
"""


@pytest.fixture
def historian(client, family, user):
    client.force_login(user("historian@example.test"))
    return client


def upload(client, text=SAMPLE, name="quillfeather.ged"):
    return client.post(
        reverse("genealogy:imports"),
        {"file": SimpleUploadedFile(name, text.encode("utf-8"), content_type="text/plain")},
    )


def test_parse_reads_people_families_dates_and_notes():
    people, families = gi.parse(SAMPLE)
    assert len(people) == 5 and len(families) == 1
    ambrose = people["@I1@"]
    assert ambrose.name() == {"given": "Ambrose", "surname": "Quillfeather", "type": "birth"}
    assert gi.fuzzy(ambrose.event("birth")["date"]).display() == "about 1840"
    assert gi.fuzzy(people["@I2@"].event("birth")["date"]).display() == "between 1842 and 1845"
    assert people["@I4@"].famc == [("@F1@", "adopted")]
    assert "adult (fictional)" in people["@I4@"].note


def test_not_a_gedcom_file():
    with pytest.raises(gi.ImportError_):
        gi.parse("hello, this is not a family tree")


def test_members_cannot_import(client, family, user):
    client.force_login(user("contributor@example.test"))
    assert client.get(reverse("genealogy:imports")).status_code == 403


def test_preview_suggests_existing_matches_and_adds_nothing(historian):
    before = Person.objects.count()
    response = upload(historian)
    imp = GedcomImport.objects.get()
    assert response.status_code == 302 and imp.people_count == 5
    page = historian.get(reverse("genealogy:import_detail", args=[imp.pk])).content.decode()
    assert "Ambrose Quillfeather" in page
    margaret = Person.objects.get(display_name="Margaret Brennan")
    assert f'value="{margaret.pk}" selected' in page  # same name, same birth year
    assert Person.objects.count() == before


def test_import_marks_everything_unverified_and_cites_the_file(historian):
    upload(historian)
    imp = GedcomImport.objects.get()
    margaret = Person.objects.get(display_name="Margaret Brennan")
    before = Person.objects.count()
    historian.post(
        reverse("genealogy:import_run", args=[imp.pk]),
        {
            "d:@I1@": "new",
            "d:@I2@": "new",
            "d:@I3@": "new",
            "d:@I4@": "new",
            "d:@I5@": str(margaret.pk),
        },
    )
    imp.refresh_from_db()
    assert imp.status == GedcomImport.Status.IMPORTED
    assert Person.objects.count() == before + 4  # Margaret was matched, not duplicated
    ambrose = Person.objects.get(display_name="Ambrose Quillfeather")
    birth = Fact.objects.get(person=ambrose, fact_type="birth")
    assert birth.confidence == Confidence.UNVERIFIED and birth.citations.exists()
    assert ambrose.privacy_tier == PrivacyTier.HISTORICAL
    barnaby = Person.objects.get(display_name="Barnaby Quillfeather")
    assert barnaby.privacy_tier != PrivacyTier.HISTORICAL  # born 1990: living privacy
    assert set(ParentChild.objects.filter(child=barnaby).values_list("kind", flat=True)) == {
        "adoptive"
    }
    assert AuditEvent.objects.filter(action="genealogy.gedcom_imported").exists()


def test_undo_retracts_and_hides(historian):
    upload(historian)
    imp = GedcomImport.objects.get()
    historian.post(reverse("genealogy:import_run", args=[imp.pk]), {"d:@I5@": "skip"})
    historian.post(reverse("genealogy:import_undo", args=[imp.pk]))
    imp.refresh_from_db()
    assert imp.status == GedcomImport.Status.UNDONE
    ambrose = Person.objects.get(display_name="Ambrose Quillfeather")
    assert ambrose.visibility == Visibility.RESTRICTED
    assert not Fact.objects.filter(person=ambrose, review_status=ReviewStatus.ACCEPTED).exists()


def test_round_trip_with_our_own_export(family, user):
    """A GEDCOM file we export can be read back in."""
    from everybranch.printing.exports import gedcom
    from everybranch.printing.models import PrintJob

    job = PrintJob.objects.create(
        kind="gedcom",
        privacy_mode="deceased",
        requested_by=user("admin@example.test"),
        title="x",
        params={},
    )
    people, families = gi.parse(gedcom(job))
    assert len(people) > 10 and families
