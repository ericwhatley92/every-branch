"""Regression tests for the final bug-hunt sweep."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from everybranch.genealogy import merge as merging
from everybranch.genealogy.models import (
    Fact,
    GedcomImport,
    ParentChild,
    Person,
    PersonName,
    Union,
    Visibility,
)
from everybranch.genealogy.relationship import relationship


@pytest.fixture
def historian(client, family, user):
    client.force_login(user("historian@example.test"))
    return client


def test_calculator_does_not_walk_through_private_people(family, person, viewer):
    # Robert is restricted: shown only as "Private" — so Rowan's link to Harold through him
    # must not be found by an ordinary member.
    robert = person("Robert Whitlow")
    Person.objects.filter(pk=robert.pk).update(visibility=Visibility.RESTRICTED)
    from everybranch.genealogy.services import refresh_person

    refresh_person(Person.objects.get(pk=robert.pk))
    rel = relationship(
        viewer("cousin@example.test"), person("Rowan Whitlow"), person("Harold Whitlow")
    )
    assert rel is None or "grand" not in rel.word


def test_former_spouses_are_called_former(family, person, viewer):
    rowan, priya = person("Rowan Whitlow"), person("Priya Lindqvist")
    Union.objects.filter(partner_a__in=[rowan, priya], partner_b__in=[rowan, priya]).update(
        status="divorced"
    )
    rel = relationship(viewer("admin@example.test"), rowan, priya)
    assert rel.word == "former wife"


GEDCOM_TWO_JOBS = """0 HEAD
0 @I1@ INDI
1 NAME Orrin /Fictionalson/
1 SEX M
1 BIRT
2 DATE 1850
1 OCCU Cooper
1 OCCU Farmer
1 RESI
2 PLAC Wrenford
1 RESI
2 PLAC Millbrook
0 TRLR
"""


def test_gedcom_with_repeated_events_imports(historian):
    historian.post(
        reverse("genealogy:imports"),
        {"file": SimpleUploadedFile("orrin.ged", GEDCOM_TWO_JOBS.encode())},
    )
    imp = GedcomImport.objects.get()
    response = historian.post(reverse("genealogy:import_run", args=[imp.pk]), {"d:@I1@": "new"})
    assert response.status_code == 302
    orrin = Person.objects.get(display_name="Orrin Fictionalson")
    jobs = Fact.objects.filter(person=orrin, fact_type="occupation")
    assert jobs.count() == 2 and jobs.filter(is_preferred=True).count() == 1


def test_gedcom_import_runs_only_once(historian):
    historian.post(
        reverse("genealogy:imports"),
        {"file": SimpleUploadedFile("orrin.ged", GEDCOM_TWO_JOBS.encode())},
    )
    imp = GedcomImport.objects.get()
    url = reverse("genealogy:import_run", args=[imp.pk])
    historian.post(url, {"d:@I1@": "new"})
    assert historian.post(url, {"d:@I1@": "new"}).status_code == 404
    assert Person.objects.filter(display_name="Orrin Fictionalson").count() == 1


def _twin(given, surname, sex="male"):
    p = Person.objects.create(living_status="deceased", sex=sex)
    PersonName.objects.create(person=p, given=given, surname=surname, is_preferred=True)
    return p


def test_merge_does_not_double_a_shared_partnership_and_undo_restores_it(family, person, user):
    harold, betty = person("Harold Whitlow"), person("Betty Hale")
    twin = _twin("Harold", "Whitlow")
    Union.objects.create(partner_a=twin, partner_b=betty)
    record = merging.merge(harold, twin, user("historian@example.test"))
    accepted = Union.objects.filter(
        partner_a__in=[harold, betty], partner_b__in=[harold, betty], review_status="accepted"
    )
    assert accepted.count() == 1
    merging.undo(record, user("historian@example.test"))
    assert Union.objects.filter(partner_a=twin, review_status="accepted").exists()


def test_undo_does_not_promote_a_retracted_partnership(family, person, user):
    harold = person("Harold Whitlow")
    twin = _twin("Harold", "Whitlow")
    retracted = Union.objects.create(partner_a=twin, partner_b=harold, review_status="retracted")
    record = merging.merge(harold, twin, user("historian@example.test"))
    merging.undo(record, user("historian@example.test"))
    retracted.refresh_from_db()
    assert retracted.review_status == "retracted"


def test_merge_chains_are_followed(family, person, user):
    harold = person("Harold Whitlow")
    first, second = _twin("Harold", "Whitlow"), _twin("Harold", "Whitlow")
    merging.merge(second, first, user("historian@example.test"))
    merging.merge(harold, second, user("historian@example.test"))
    first.refresh_from_db()
    assert first.merged_into_id == harold.pk
    assert merging.resolve(first) == harold


def test_a_photo_tagged_with_both_keeps_one_tag(family, person, user):
    from everybranch.scrapbook.models import MediaItem, PersonTag

    harold = person("Harold Whitlow")
    twin = _twin("Harold", "Whitlow")
    photo = MediaItem.objects.first()
    PersonTag.objects.create(media=photo, person=harold, status="confirmed")
    PersonTag.objects.create(media=photo, person=twin, status="confirmed")
    record = merging.merge(harold, twin, user("historian@example.test"))
    assert PersonTag.objects.filter(media=photo, person=harold).count() == 1
    assert not PersonTag.objects.filter(person=twin).exists()
    merging.undo(record, user("historian@example.test"))
    assert PersonTag.objects.filter(media=photo, person=twin).exists()


def test_gedcom_links_pass_integrity_checks(historian, person):
    # Matching the file's parent to Harold and child to Harold's own father would make a loop.
    harold, george = person("Harold Whitlow"), person("George Whitlow")
    text = """0 HEAD
0 @I1@ INDI
1 NAME Harold /Whitlow/
1 FAMS @F1@
0 @I2@ INDI
1 NAME George /Whitlow/
1 FAMC @F1@
0 @F1@ FAM
1 HUSB @I1@
1 CHIL @I2@
0 TRLR
"""
    historian.post(
        reverse("genealogy:imports"), {"file": SimpleUploadedFile("x.ged", text.encode())}
    )
    imp = GedcomImport.objects.get()
    historian.post(
        reverse("genealogy:import_run", args=[imp.pk]),
        {"d:@I1@": str(harold.pk), "d:@I2@": str(george.pk)},
    )
    assert not ParentChild.objects.filter(parent=harold, child=george).exists()
    imp.refresh_from_db()
    assert imp.created.get("skipped_links") == 1
