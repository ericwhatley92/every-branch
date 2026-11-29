"""Public website and publishing (SPEC §7–8, §31, §47 "Public Browsing", privacy 2/6/9)."""

import io
import json

import pytest
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from PIL import Image

from everybranch.audit.models import AuditEvent
from everybranch.core import richtext
from everybranch.genealogy.models import Fact, LivingStatus, Person, Visibility
from everybranch.genealogy.services import refresh_person
from everybranch.publishing import services, snapshots
from everybranch.publishing.models import Article, Kind, Publication, PublicationRequest
from everybranch.scrapbook.models import MediaItem, Recipe


def pub(slug) -> Publication:
    return Publication.objects.get(slug=slug)


def text(r) -> str:
    return r.content.decode()


# --- anonymous visitors -----------------------------------------------------------------------
def test_public_home_lists_only_published_items(client, family):
    page = text(client.get("/"))
    assert "The Stone House on Ridge Road" in page
    assert "Nan&#x27;s Soda Bread" in page
    assert "Summers at Lake Harlow" not in page  # still waiting for a publisher
    assert "A reunion to remember" not in page  # unpublished
    assert "Notes on the Brennan crossing" not in page  # draft


def test_visitor_reads_an_article_with_sharing_metadata(client, family):
    page = text(client.get(reverse("public:article", args=["the-stone-house-on-ridge-road"])))
    assert "A house for a growing family" in page  # rendered heading
    assert 'property="og:title"' in page and 'property="og:image"' in page
    assert "Robert Whitlow" not in page and "a living relative" in page


def test_visitor_opens_and_prints_a_recipe(client, family):
    url = reverse("public:recipe", args=["nans-soda-bread"])
    assert "4 cups flour" in text(client.get(url))
    printed = text(client.get(reverse("public:recipe_print", args=["nans-soda-bread"])))
    assert "4 cups flour" in printed and "site-header" not in printed


def test_visitor_sees_public_life_page_but_no_private_records(client, family, person):
    page = text(client.get(reverse("public:person", args=["josiah-whitlow"])))
    assert "March 12, 1848" in page and "Ashford Hill Cemetery" in page
    # Private areas, profiles and files stay closed.
    assert (
        client.get(reverse("genealogy:person", args=[person("Josiah Whitlow").pk])).status_code
        == 302
    )
    media = MediaItem.objects.get(title="Josiah in his Sunday coat")
    assert client.get(reverse("scrapbook:file", args=[media.pk, "display"])).status_code == 302


def test_public_images_are_separate_metadata_free_copies(client, family):
    rev = pub("the-whitlows-on-the-porch").current
    response = client.get(reverse("public:image", args=[rev.pk]))
    assert response.status_code == 200
    img = Image.open(io.BytesIO(b"".join(response.streaming_content)))
    assert dict(img.getexif()) == {}
    assert rev.image.name.startswith("public/")


def test_unpublished_pages_and_images_disappear(client, family, user):
    p = pub("eli-whitlow-and-the-great-war")
    url = reverse("public:article", args=[p.slug])
    assert client.get(url).status_code == 200
    services.unpublish(p, user("editor@example.test"), "Testing")
    assert client.get(url).status_code == 404
    assert AuditEvent.objects.filter(action="publishing.unpublished").count() >= 2
    porch = pub("the-whitlows-on-the-porch")
    image_url = reverse("public:image", args=[porch.current.pk])
    services.unpublish(porch, user("editor@example.test"), "Testing")
    assert client.get(image_url).status_code == 404


def test_public_search_finds_only_published_content(client, family):
    page = text(client.get(reverse("public:search"), {"q": "soda bread"}))
    assert "Nan&#x27;s Soda Bread" in page
    assert "Hannah Brennan" in page  # her public life page mentions the bread too
    # Private memories, unpublished pages and drafts aren't searchable.
    assert "0 results" in text(client.get(reverse("public:search"), {"q": "sunfish"}))
    assert "0 results" in text(client.get(reverse("public:search"), {"q": "brennan crossing"}))
    assert "0 results" in text(client.get(reverse("public:search"), {"q": "reunion to remember"}))


def test_sitemap_and_robots(client, family):
    sitemap = text(client.get(reverse("public:sitemap")))
    assert "/stories/the-stone-house-on-ridge-road/" in sitemap
    assert "a-reunion-to-remember" not in sitemap
    robots = text(client.get(reverse("public:robots")))
    assert "Disallow: /family/" in robots


# --- what may never become public ---------------------------------------------------------------
def test_snapshots_never_name_living_relatives(family):
    for p in Publication.objects.all():
        content = dict(p.current.content)
        # A byline appears only when the author asked to publish (their consent).
        if content.get("author") not in (None, "a family member"):
            assert p.current.request.requested_by.display_name == content.pop("author")
        dump = json.dumps(content) + p.current.title
        for living in Person.objects.exclude(privacy_tier="historical"):
            assert living.display_name not in dump, (p.slug, living.display_name)


def test_byline_only_with_the_authors_consent(family, user):
    article = Article.objects.get(title="Summers at Lake Harlow")  # written by Jordan
    _, by_other = snapshots.build(Kind.ARTICLE, article.pk, user("editor@example.test"))
    assert by_other.content["author"] == "a family member"
    _, by_author = snapshots.build(Kind.ARTICLE, article.pk, user("adminonly@example.test"))
    assert by_author.content["author"] == "Jordan Okafor"


@pytest.mark.parametrize(
    "title", ["Mia's school photo", "Lily and Owen at the lake", "Daniel's adoption decree"]
)
def test_photos_of_children_or_restricted_items_cannot_be_published(family, user, title):
    media = MediaItem.objects.get(title=title)
    with pytest.raises(services.PublishError):
        services.request_publication(Kind.PHOTO, media.pk, user("historian@example.test"))


def test_only_deceased_people_get_public_life_pages(family, user, person):
    with pytest.raises(services.PublishError, match="died"):
        services.request_publication(
            Kind.PERSON, person("Casey Hale").pk, user("relative@example.test")
        )


def test_restricted_facts_are_left_out(family, person):
    josiah = person("Josiah Whitlow")
    Fact.objects.filter(person=josiah, fact_type="occupation").update(
        visibility=Visibility.RESTRICTED
    )
    _, draft = snapshots.build(Kind.PERSON, josiah.pk)
    assert all(t["label"] != "Occupation" for t in draft.content["timeline"])


def test_privacy_is_rechecked_when_approving(family, user, person):
    ada = person("Ada Whitlow")
    req = services.request_publication(Kind.PERSON, ada.pk, user("historian@example.test"))
    # Suppose we learn the record was wrong and she's still living.
    Fact.objects.filter(person=ada, fact_type="death").delete()
    Person.objects.filter(pk=ada.pk).update(living_status=LivingStatus.LIVING)
    ada.refresh_from_db()
    refresh_person(ada)
    with pytest.raises(services.PublishError, match="can't be published now"):
        services.approve(req, user("editor@example.test"), acknowledge=True)


def test_editing_private_content_does_not_change_the_public_page(client, family):
    recipe = Recipe.objects.get(title="Nan's Soda Bread")
    recipe.ingredients = "SECRET NEW INGREDIENT"
    recipe.save()
    page = text(client.get(reverse("public:recipe", args=["nans-soda-bread"])))
    assert "SECRET NEW INGREDIENT" not in page and "4 cups flour" in page


def test_rich_text_is_sanitized():
    html = richtext.render("Hi <script>alert(1)</script> [x](javascript:alert(1)) **bold**")
    assert "<script" not in html and "javascript:" not in html and "<strong>bold</strong>" in html


# --- roles and workflow ------------------------------------------------------------------------
def test_reviewer_cannot_publish(client, family, user):
    req = PublicationRequest.objects.filter(status="submitted").first()
    with pytest.raises(PermissionDenied):
        services.approve(req, user("historian@example.test"), acknowledge=True)
    client.force_login(user("historian@example.test"))
    assert client.get(reverse("publishing:desk")).status_code == 403


def test_privacy_notes_must_be_acknowledged(family, user):
    req = PublicationRequest.objects.get(snapshot__title="Summers at Lake Harlow")
    assert any("Grace Okafor" in w for w in req.checklist["warnings"])
    with pytest.raises(services.PublishError, match="privacy notes"):
        services.approve(req, user("editor@example.test"))
    services.approve(req, user("editor@example.test"), acknowledge=True)


def test_member_asks_to_publish_and_publisher_sees_the_diff(client, family, user):
    article = Article.objects.get(title="The Stone House on Ridge Road")
    article.summary = "An updated summary."
    article.save()
    client.force_login(user("historian@example.test"))
    client.post(
        reverse("publishing:request_publish", args=["article", article.pk]),
        {"note": "Updated summary"},
    )
    req = PublicationRequest.objects.filter(target_id=article.pk, status="submitted").get()
    changes = services.changes_since_published(req)
    assert any(op == "+" and "An updated summary." in line for op, line in changes)
    client.force_login(user("editor@example.test"))
    assert "Changes since the published version" in text(
        client.get(reverse("publishing:request", args=[req.pk]))
    )


def test_members_cannot_request_items_they_cannot_see(client, family, user):
    mia_photo = MediaItem.objects.get(title="Mia's school photo")
    client.force_login(user("cousin@example.test"))
    r = client.post(reverse("publishing:request_publish", args=["photo", mia_photo.pk]))
    assert r.status_code == 404


def test_revisions_keep_permanent_urls(family):
    p = pub("the-stone-house-on-ridge-road")
    assert p.revisions.count() == 2 and p.current.number == 2
    assert "neighbour" in p.current.content["body_html"]


def test_draft_articles_are_private_to_author_and_publishers(client, family, user):
    draft = Article.objects.get(title="Notes on the Brennan crossing")
    url = reverse("publishing:article", args=[draft.pk])
    client.force_login(user("relative@example.test"))
    assert client.get(url).status_code == 404
    client.force_login(user("editor@example.test"))
    assert client.get(url).status_code == 200
