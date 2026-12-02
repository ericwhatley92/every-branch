"""Family scrapbook (SPEC §24–28, §32, §47 "Family Contributions" & file privacy)."""

import hashlib
import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from everybranch.scrapbook.files import UploadError, process_upload
from everybranch.scrapbook.models import (
    Comment,
    MediaItem,
    Memory,
    PersonTag,
    Recipe,
    Report,
    ResearchQuestion,
)


def jpeg_with_metadata(size=(320, 240)) -> bytes:
    img = Image.new("RGB", size, (120, 90, 60))
    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"  # Make
    exif[0x0131] = "LocationTaggingApp"  # Software
    out = io.BytesIO()
    img.save(out, "JPEG", exif=exif)
    return out.getvalue()


def upload(name, data):
    return SimpleUploadedFile(name, data)


def body(response) -> str:
    return response.content.decode()


@pytest.fixture
def login(client, user):
    def as_(email):
        client.force_login(user(email))
        return client

    return as_


def media(title) -> MediaItem:
    return MediaItem.objects.get(title=title)


def file_url(item, variant="display"):
    return reverse("scrapbook:file", args=[item.pk, variant])


# --- upload pipeline --------------------------------------------------------------------------
def test_original_kept_exactly_and_display_copy_has_no_metadata(db):
    data = jpeg_with_metadata()
    processed = process_upload(upload("photo.jpg", data))
    assert processed.sha256 == hashlib.sha256(data).hexdigest()
    assert processed.original.read() == data
    display = Image.open(io.BytesIO(processed.display.read()))
    assert dict(display.getexif()) == {}
    assert b"SecretCamera" not in processed.thumbnail.read()


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        (
            "drawing.svg",
            b"<svg xmlns='http://www.w3.org/2000/svg'><script>x</script></svg>",
            "isn't a photo or PDF",
        ),
        ("photo.jpg", b"this is not really an image", "isn't a photo or PDF"),
        ("empty.jpg", b"", "empty"),
    ],
)
def test_unsafe_or_fake_files_are_refused(db, name, data, message):
    with pytest.raises(UploadError, match=message):
        process_upload(upload(name, data))


def test_oversized_files_are_refused(db, settings):
    settings.MAX_UPLOAD_BYTES = 1000
    with pytest.raises(UploadError, match="too large"):
        process_upload(upload("big.jpg", jpeg_with_metadata((800, 800))))


def test_pdf_is_kept_without_derivatives(db):
    processed = process_upload(upload("doc.pdf", b"%PDF-1.4\n% fictional\n"))
    assert processed.content_type == "application/pdf"
    assert processed.display is None


def test_member_uploads_a_photo_and_family_can_see_it(login, family, person):
    client = login("contributor@example.test")
    response = client.post(
        reverse("scrapbook:album_add") + f"?person={person('Ada Whitlow').pk}",
        {
            "upload": upload("ada.jpg", jpeg_with_metadata()),
            "kind": "photo",
            "title": "Ada at the fair",
            "when": "about 1895",
            "visibility": "members",
            "about": person("Ada Whitlow").pk,
        },
    )
    assert response.status_code == 302
    item = media("Ada at the fair")
    assert item.date.display() == "about 1895"
    assert item.person_tags.get().person == person("Ada Whitlow")
    other = login("relative@example.test")
    assert "Ada at the fair" in body(other.get(reverse("scrapbook:album_list")))
    image = other.get(file_url(item))
    assert image.status_code == 200
    assert b"SecretCamera" not in b"".join(image.streaming_content)


def test_upload_form_reports_bad_files(login, family):
    client = login("contributor@example.test")
    response = client.post(
        reverse("scrapbook:album_add"),
        {
            "upload": upload("x.svg", b"<svg/>"),
            "kind": "photo",
            "title": "x",
            "visibility": "members",
        },
    )
    assert response.status_code == 200
    assert "isn&#x27;t a photo or PDF" in body(response)


# --- file access --------------------------------------------------------------------------
def test_files_require_sign_in(client, family):
    response = client.get(file_url(media("Josiah in his Sunday coat")))
    assert response.status_code == 302


def test_originals_only_for_uploader_and_archive_roles(login, family):
    item = media("Josiah in his Sunday coat")  # uploaded by admin
    assert login("relative@example.test").get(file_url(item, "original")).status_code == 404
    assert login("historian@example.test").get(file_url(item, "original")).status_code == 200
    assert login("admin@example.test").get(file_url(item, "original")).status_code == 200


def test_guessed_or_bogus_file_urls_are_not_found(login, family):
    client = login("relative@example.test")
    import uuid

    assert client.get(reverse("scrapbook:file", args=[uuid.uuid4(), "display"])).status_code == 404
    item = media("Josiah in his Sunday coat")
    assert client.get(reverse("scrapbook:file", args=[item.pk, "secret"])).status_code == 404
    for path in (
        f"/family/files/{item.pk}/..%2F..%2Fsettings.py/",
        f"/family/files/{item.pk}/../../etc/passwd",
    ):
        assert client.get(path).status_code == 404


# --- item privacy ------------------------------------------------------------------------------
def test_photo_of_a_child_follows_the_childs_privacy(login, family):
    mia_photo = media("Mia's school photo")
    cousin = login("cousin@example.test")
    assert "Mia&#x27;s school photo" not in body(cousin.get(reverse("scrapbook:album_list")))
    assert cousin.get(reverse("scrapbook:album_detail", args=[mia_photo.pk])).status_code == 404
    assert cousin.get(file_url(mia_photo, "thumbnail")).status_code == 404
    casey = login("relative@example.test")
    assert casey.get(file_url(mia_photo)).status_code == 200


def test_circle_only_items(login, family):
    lake = media("Lily and Owen at the lake")
    assert login("cousin@example.test").get(file_url(lake)).status_code == 404  # Okafor only
    assert login("editor@example.test").get(file_url(lake)).status_code == 200  # Whitlow circle


def test_restricted_document(login, family):
    decree = media("Daniel's adoption decree")
    assert (
        login("relative@example.test")
        .get(reverse("scrapbook:album_detail", args=[decree.pk]))
        .status_code
        == 404
    )
    assert (
        login("historian@example.test")
        .get(reverse("scrapbook:album_detail", args=[decree.pk]))
        .status_code
        == 200
    )


def test_hidden_content_visible_only_to_author_and_moderators(login, family):
    hidden = Memory.objects.get(title__startswith="What really happened")
    url = reverse("scrapbook:stories_detail", args=[hidden.pk])
    assert login("contributor@example.test").get(url).status_code == 404
    assert login("relative@example.test").get(url).status_code == 200  # author
    assert "Hidden by a moderator" in body(login("admin@example.test").get(url))


def test_lists_never_include_what_detail_pages_refuse(login, family, user):
    from everybranch.policy.items import visible_items
    from everybranch.policy.people import Viewer

    for email in ("cousin@example.test", "relative@example.test", "editor@example.test"):
        client = login(email)
        listed = set(
            visible_items(Viewer.for_user(user(email)), MediaItem).values_list("pk", flat=True)
        )
        for item in MediaItem.objects.all():
            status = client.get(reverse("scrapbook:album_detail", args=[item.pk])).status_code
            assert (status == 200) == (item.pk in listed), (email, item.title)


# --- memories, recipes, mysteries ---------------------------------------------------------------
def test_memory_is_shared_immediately_and_labelled_as_recollection(login, family, person):
    client = login("relative@example.test")
    client.post(
        reverse("scrapbook:stories_add"),
        {
            "kind": "memory",
            "title": "Dot's porch swing",
            "body": "It squeaked.",
            "when": "the 1980s",
            "visibility": "members",
            "about": person("Dorothy Whitlow").pk,
        },
    )
    memory = Memory.objects.get(title="Dot's porch swing")
    page = body(
        login("contributor@example.test").get(reverse("scrapbook:stories_detail", args=[memory.pk]))
    )
    assert "It squeaked." in page
    assert "not a checked historical record" in page
    # It doesn't change the genealogy record.
    assert not person("Dorothy Whitlow").facts.filter(description__contains="squeaked").exists()


def test_recipe_detail_and_print_layout(login, family):
    recipe = Recipe.objects.get(title="Nan's Soda Bread")
    client = login("relative@example.test")
    page = body(client.get(reverse("scrapbook:kitchen_detail", args=[recipe.pk])))
    assert "Hannah “Nan” Brennan" in page  # her nickname shows with her name
    assert "original card" in page
    printed = body(client.get(reverse("scrapbook:recipe_print", args=[recipe.pk])))
    assert "4 cups flour" in printed and "site-header" not in printed
    assert "Print" in printed


def test_private_recipe_visible_to_members_immediately(login, family):
    client = login("contributor@example.test")
    client.post(
        reverse("scrapbook:kitchen_add"),
        {
            "title": "Priya's Dal",
            "ingredients": "lentils\nspices",
            "instructions": "Simmer.",
            "visibility": "members",
        },
    )
    recipe = Recipe.objects.get(title="Priya's Dal")
    assert (
        login("cousin@example.test")
        .get(reverse("scrapbook:kitchen_detail", args=[recipe.pk]))
        .status_code
        == 200
    )


def test_mystery_status_by_asker_or_historian_only(login, family):
    question = ResearchQuestion.objects.get(title="Who were Esther's parents?")  # asked by Jordan
    url = reverse("scrapbook:question_status", args=[question.pk])
    assert login("relative@example.test").post(url, {"status": "resolved"}).status_code == 403
    login("historian@example.test").post(url, {"status": "in_progress", "resolution": ""})
    question.refresh_from_db()
    assert question.status == "in_progress"


# --- tagging, comments, moderation ----------------------------------------------------
def test_identifying_people_in_a_photo(login, family, person):
    item = media("Picnic at Cedar Hollow")  # uploaded by Casey, no one identified
    priya = login("contributor@example.test")
    priya.post(
        reverse("scrapbook:album_people", args=[item.pk]),
        {"person": person("Edith Whitlow").pk, "position": "far left"},
    )
    tag = item.person_tags.get(person=person("Edith Whitlow"))
    assert tag.status == PersonTag.Status.SUGGESTED
    priya.post(
        reverse("scrapbook:describe_unknown", args=[item.pk]),
        {"label": "Tall man with a fiddle", "position": "centre"},
    )
    assert item.person_tags.filter(label="Tall man with a fiddle").exists()
    # Only the uploader (or a moderator) confirms.
    assert priya.post(reverse("scrapbook:tag_action", args=[tag.pk, "confirm"])).status_code == 403
    login("relative@example.test").post(reverse("scrapbook:tag_action", args=[tag.pk, "confirm"]))
    tag.refresh_from_db()
    assert tag.status == PersonTag.Status.CONFIRMED


def test_comments_reports_and_moderation(login, family):
    recipe = Recipe.objects.get(title="Dot's Apple Cake")
    priya = login("contributor@example.test")
    priya.post(reverse("scrapbook:kitchen_comment", args=[recipe.pk]), {"body": "Made it today!"})
    comment = Comment.objects.get(body="Made it today!")
    casey = login("relative@example.test")
    assert casey.get(reverse("scrapbook:comment_edit", args=[comment.pk])).status_code == 404
    casey.post(
        reverse("scrapbook:kitchen_report_comment", args=[recipe.pk, comment.pk]),
        {"reason": "Testing the report button."},
    )
    report = Report.objects.get(reason="Testing the report button.")
    assert casey.get(reverse("scrapbook:moderation")).status_code == 403
    admin = login("admin@example.test")
    assert "Testing the report button." in body(admin.get(reverse("scrapbook:moderation")))
    admin.post(
        reverse("scrapbook:moderation_report", args=[report.pk]),
        {"action": "hide", "resolution": "Test"},
    )
    comment.refresh_from_db()
    report.refresh_from_db()
    assert comment.hidden and report.status == Report.Status.RESOLVED
    page = body(
        login("cousin@example.test").get(reverse("scrapbook:kitchen_detail", args=[recipe.pk]))
    )
    assert "Made it today!" not in page


# --- dashboard & life pages -----------------------------------------------------------
def test_dashboard_shows_recent_items_without_private_ones(login, family):
    page = body(login("cousin@example.test").get(reverse("home:dashboard")))
    assert "Recently Added to Our Book" in page
    assert "How Joseph came to Lake Harlow" in page
    assert "Mia&#x27;s school photo" not in page
    assert "What really happened" not in page


def test_dashboard_flags_questions_for_the_contributor(login, family):
    page = body(login("relative@example.test").get(reverse("home:dashboard")))
    assert "has a question about" in page


def test_life_page_shows_scrapbook_items(login, family, person):
    page = body(
        login("relative@example.test").get(
            reverse("genealogy:person", args=[person("Hannah Brennan").pk])
        )
    )
    assert "From the family scrapbook" in page
    assert "Nan&#x27;s Soda Bread" in page and "Nan Whitlow" in page


def test_seed_scrapbook_contents(family):
    assert MediaItem.objects.filter(kind="photo").exclude(display="").count() >= 10
    assert MediaItem.objects.filter(person_tags__isnull=True).exists()  # unidentified
    assert PersonTag.objects.filter(person__isnull=True).exists()  # partially identified
    assert Report.objects.filter(status="open").exists()
    assert Report.objects.filter(status="resolved").exists()
