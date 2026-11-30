"""Family historians manage branches from the Editor's Desk."""

import pytest
from django.urls import reverse

from everybranch.audit.models import AuditEvent
from everybranch.genealogy.models import Branch

MANAGE = reverse("genealogy:branch_manage")
NEW = reverse("genealogy:branch_new")


@pytest.fixture
def historian(client, family, user):
    client.force_login(user("historian@example.test"))
    return client


def test_members_cannot_manage_branches(client, family, user):
    client.force_login(user("contributor@example.test"))
    assert client.get(MANAGE).status_code == 403
    assert client.post(NEW, {"action": "save", "name": "X"}).status_code == 403
    page = client.get(reverse("genealogy:branches")).content.decode()
    assert "Family historians create and look after branches" in page


def test_historian_creates_a_descendant_branch(historian, family, person):
    owen = person("Owen Brennan")
    data = {
        "name": "The Kilcarra line",
        "slug": "",
        "definition": "descendants",
        "include_partners": "on",
        "description": "Fictional test branch",
        "anchor": str(owen.pk),
        "action": "save",
    }
    response = historian.post(NEW, data)
    assert response.status_code == 302
    branch = Branch.objects.get(slug="the-kilcarra-line")
    assert branch.anchor == owen
    assert AuditEvent.objects.filter(action="genealogy.branch_created").exists()
    assert "The Kilcarra line" in historian.get(MANAGE).content.decode()


def test_finding_people_keeps_what_was_typed(historian, family):
    response = historian.post(
        NEW, {"name": "Half-typed", "definition": "curated", "find": "brennan", "action": "find"}
    )
    content = response.content.decode()
    assert response.status_code == 200
    assert 'value="Half-typed"' in content and "Start from them" in content
    assert "This field is required" not in content


def test_curated_branch_add_and_remove(historian, family, person):
    a, b = person("Owen Brennan"), person("Mary Doyle")
    base = {"name": "Hand picked", "definition": "curated"}
    page = historian.post(NEW, {**base, "add_person": str(a.pk)}).content.decode()
    assert f'name="people" value="{a.pk}"' in page
    historian.post(NEW, {**base, "people": [str(a.pk), str(b.pk)], "action": "save"})
    branch = Branch.objects.get(slug="hand-picked")
    assert set(branch.curated_people.all()) == {a, b}
    assert branch.anchor is None


def test_branch_needs_a_starting_person(historian, family):
    response = historian.post(
        NEW, {"name": "No anchor", "definition": "descendants", "action": "save"}
    )
    assert "Choose the person this branch starts from" in response.content.decode()
    assert not Branch.objects.filter(name="No anchor").exists()


def test_edit_and_delete(historian, family):
    branch = Branch.objects.get(slug="brennans-of-kilcarra")
    url = reverse("genealogy:branch_edit", args=[branch.pk])
    data = {
        "name": "The Brennans",
        "slug": branch.slug,
        "definition": branch.definition,
        "anchor": str(branch.anchor_id),
        "action": "save",
    }
    assert historian.post(url, data).status_code == 302
    branch.refresh_from_db()
    assert branch.name == "The Brennans"
    historian.post(reverse("genealogy:branch_delete", args=[branch.pk]))
    assert not Branch.objects.filter(pk=branch.pk).exists()
    assert AuditEvent.objects.filter(action="genealogy.branch_deleted").exists()
