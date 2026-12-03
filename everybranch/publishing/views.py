"""Articles (members), the publisher's desk, and the public website."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from everybranch.core.ids import safe_next, uuid_or_404
from everybranch.genealogy.models import Person
from everybranch.genealogy.presenters import person_ref
from everybranch.genealogy.views import filtered_people
from everybranch.policy import Cap, has_cap, require_cap
from everybranch.policy.items import visible_items
from everybranch.policy.people import Level, access_level, viewer_for
from everybranch.scrapbook.models import MediaItem, Recipe

from . import services
from .forms import ArticleForm
from .models import Article, ArticleRevision, Kind, Publication, PublicationRequest


# --- articles in the family archive ------------------------------------------------------------
def visible_articles(user):
    qs = Article.objects.select_related("author")
    if has_cap(user, Cap.PUBLISH):
        return qs
    return qs.filter(Q(status=Article.Status.SHARED) | Q(author=user))


@require_cap(Cap.VIEW_ARCHIVE)
def article_list(request):
    qs = visible_articles(request.user)
    if q := (request.GET.get("q") or "").strip():
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
    return render(
        request,
        "publishing/article_list.html",
        {"page": Paginator(qs, 20).get_page(request.GET.get("page")), "q": q},
    )


@require_cap(Cap.VIEW_ARCHIVE)
def article_detail(request, pk):
    article = get_object_or_404(visible_articles(request.user), pk=pk)
    from everybranch.core import richtext

    viewer = viewer_for(request)
    people = [person_ref(p, access_level(viewer, p)) for p in article.people.all()]
    matches = []
    if q := request.GET.get("find"):
        rows = filtered_people(viewer, {"q": q})[:10]
        matches = [
            person_ref(p, Level(p.disclosure)) for p in rows if p.disclosure >= Level.MINIMAL
        ]
    images = (
        [m for m in visible_items(viewer, MediaItem).filter(kind="photo")[:60]]
        if article.author_id == request.user.pk and request.GET.get("choose_image")
        else []
    )
    return render(
        request,
        "publishing/article_detail.html",
        {
            "article": article,
            # The featured photo (and its title) only for readers allowed to see that photo.
            "featured": (
                article.featured_image
                if article.featured_image_id
                and visible_items(viewer, MediaItem).filter(pk=article.featured_image_id).exists()
                else None
            ),
            "body_html": richtext.render(article.body),
            "people": people,
            "matches": matches,
            "images": images,
            "can_edit": article.author_id == request.user.pk or has_cap(request.user, Cap.PUBLISH),
            "publication": services.current_publication(Kind.ARTICLE, article.pk),
            "revisions": article.revisions.all()[:10],
        },
    )


def _save_revision(article, user):
    ArticleRevision.objects.create(
        article=article,
        title=article.title,
        summary=article.summary,
        body=article.body,
        edited_by=user,
    )


@require_cap(Cap.CONTRIBUTE)
def article_edit(request, pk=None):
    article = get_object_or_404(visible_articles(request.user), pk=pk) if pk else None
    if article and not (article.author_id == request.user.pk or has_cap(request.user, Cap.PUBLISH)):
        raise PermissionDenied
    form = ArticleForm(request.POST or None, instance=article)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if not obj.pk:
            obj.author = request.user
        obj.save()
        _save_revision(obj, request.user)
        messages.success(request, "Saved.")
        return redirect("publishing:article", obj.pk)
    return render(request, "publishing/article_form.html", {"form": form, "article": article})


@require_POST
@require_cap(Cap.CONTRIBUTE)
def article_links(request, pk):
    article = get_object_or_404(visible_articles(request.user), pk=pk)
    if not (article.author_id == request.user.pk or has_cap(request.user, Cap.PUBLISH)):
        raise PermissionDenied
    viewer = viewer_for(request)
    if pid := request.POST.get("person"):
        person = get_object_or_404(Person, pk=uuid_or_404(pid))
        if access_level(viewer, person) < Level.MINIMAL:
            raise Http404
        if request.POST.get("remove"):
            article.people.remove(person)
        else:
            article.people.add(person)
    if mid := request.POST.get("image"):
        article.featured_image = get_object_or_404(
            visible_items(viewer, MediaItem), pk=uuid_or_404(mid)
        )
        article.save(update_fields=["featured_image"])
    return redirect("publishing:article", article.pk)


# --- asking to publish ---------------------------------------------------------------------------
def _can_see_target(request, kind, target_id) -> bool:
    viewer = viewer_for(request)
    if kind == Kind.ARTICLE:
        return visible_articles(request.user).filter(pk=target_id).exists()
    if kind == Kind.RECIPE:
        return visible_items(viewer, Recipe).filter(pk=target_id).exists()
    if kind == Kind.PHOTO:
        return visible_items(viewer, MediaItem).filter(pk=target_id).exists()
    person = Person.objects.filter(pk=target_id).first()
    return bool(person) and access_level(viewer, person) == Level.FULL


@require_POST
@require_cap(Cap.CONTRIBUTE)
def request_publish(request, kind, target_id):
    if kind not in Kind.values or not _can_see_target(request, kind, target_id):
        raise Http404
    try:
        services.request_publication(kind, target_id, request.user, request.POST.get("note", ""))
        messages.success(
            request,
            "Thank you! A publisher will review it before it appears on the public website.",
        )
    except services.PublishError as exc:
        messages.error(request, f"It can't be published: {exc}")
    return redirect(safe_next(request, reverse("home:dashboard")))


# --- publisher's desk ---------------------------------------------------------------------
@require_cap(Cap.PUBLISH)
def desk(request):
    return render(
        request,
        "publishing/desk.html",
        {
            "requests": PublicationRequest.objects.filter(
                status=PublicationRequest.Status.SUBMITTED
            ).select_related("requested_by"),
            "decided": PublicationRequest.objects.exclude(
                status=PublicationRequest.Status.SUBMITTED
            ).select_related("publisher")[:20],
            "publications": [
                (p, services.public_url(p)) for p in Publication.objects.select_related("current")
            ],
        },
    )


@require_cap(Cap.PUBLISH)
def request_detail(request, pk):
    req = get_object_or_404(PublicationRequest, pk=pk)
    if request.method == "POST":
        try:
            if request.POST.get("action") == "approve":
                services.approve(
                    req,
                    request.user,
                    acknowledge=bool(request.POST.get("ack")),
                    note=request.POST.get("note", ""),
                )
                messages.success(request, "Published.")
            else:
                services.reject(req, request.user, request.POST.get("note", ""))
                messages.success(request, "Marked as not published.")
            return redirect("publishing:desk")
        except services.PublishError as exc:
            messages.error(request, str(exc))
    preview_image = None
    if media_id := req.snapshot.get("image_media_id"):
        preview_image = reverse("scrapbook:file", args=[media_id, "display"])
    return render(
        request,
        "publishing/request_detail.html",
        {
            "req": req,
            "snap": req.snapshot,
            "content": req.snapshot["content"],
            "changes": services.changes_since_published(req),
            "preview_image": preview_image,
            "publication": services.current_publication(req.kind, req.target_id),
        },
    )


@require_POST
@require_cap(Cap.PUBLISH)
def unpublish(request, pk):
    publication = get_object_or_404(Publication, pk=pk)
    try:
        services.unpublish(publication, request.user, request.POST.get("reason", ""))
        messages.success(request, "Unpublished. The public page and its picture are gone.")
    except services.PublishError as exc:
        messages.error(request, str(exc))
    return redirect("publishing:desk")


# --- the public website -------------------------------------------------------------------------
def live(kind):
    return Publication.objects.filter(
        kind=kind, status=Publication.Status.PUBLISHED, current__isnull=False
    ).select_related("current")


def _public(kind, slug):
    return get_object_or_404(live(kind), slug=slug)


def _person_links():
    """person_id → public URL, so public pages can link published relatives."""
    return {str(p.target_id): reverse("public:person", args=[p.slug]) for p in live(Kind.PERSON)}


def public_article_list(request):
    return render(request, "publishing/site/article_list.html", {"items": live(Kind.ARTICLE)})


def public_article(request, slug):
    pub = _public(Kind.ARTICLE, slug)
    return render(
        request,
        "publishing/site/article.html",
        {"pub": pub, "rev": pub.current, "c": pub.current.content, "links": _person_links()},
    )


def public_recipe_list(request):
    return render(request, "publishing/site/recipe_list.html", {"items": live(Kind.RECIPE)})


def public_recipe(request, slug, printable=False):
    pub = _public(Kind.RECIPE, slug)
    template = "publishing/site/recipe_print.html" if printable else "publishing/site/recipe.html"
    return render(
        request,
        template,
        {"pub": pub, "rev": pub.current, "c": pub.current.content, "links": _person_links()},
    )


def public_history(request):
    people = sorted(live(Kind.PERSON), key=lambda p: p.current.content.get("life", ""))
    return render(
        request,
        "publishing/site/history.html",
        {"people": people, "articles": live(Kind.ARTICLE)[:6], "photos": live(Kind.PHOTO)[:12]},
    )


def public_person(request, slug):
    pub = _public(Kind.PERSON, slug)
    return render(
        request,
        "publishing/site/person.html",
        {"pub": pub, "rev": pub.current, "c": pub.current.content, "links": _person_links()},
    )


def public_photo(request, slug):
    pub = _public(Kind.PHOTO, slug)
    return render(
        request,
        "publishing/site/photo.html",
        {"pub": pub, "rev": pub.current, "c": pub.current.content, "links": _person_links()},
    )


def public_image(request, pk):
    pub = get_object_or_404(
        Publication.objects.filter(status=Publication.Status.PUBLISHED), current_id=pk
    )
    if not pub.current.image:
        raise Http404
    try:
        response = FileResponse(pub.current.image.open("rb"), content_type="image/jpeg")
    except FileNotFoundError as exc:
        raise Http404 from exc
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response


def public_search(request):
    q = (request.GET.get("q") or "").strip().lower()
    results = []
    if q:
        words = q.split()
        qs = Publication.objects.filter(
            status=Publication.Status.PUBLISHED, current__isnull=False
        ).select_related("current")
        for word in words:
            qs = qs.filter(current__search_text__contains=word)
        results = [(p, services.public_url(p)) for p in qs[:50]]
    return render(request, "publishing/site/search.html", {"q": q, "results": results})


def sitemap(request):
    base = request.build_absolute_uri("/").rstrip("/")
    urls = [
        reverse("home:index"),
        reverse("home:about"),
        reverse("public:history"),
        reverse("public:articles"),
        reverse("public:recipes"),
    ]
    urls += [
        services.public_url(p)
        for p in Publication.objects.filter(
            status=Publication.Status.PUBLISHED, current__isnull=False
        )
    ]
    body = "\n".join(f"  <url><loc>{base}{u}</loc></url>" for u in urls)
    return HttpResponse(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n</urlset>\n",
        content_type="application/xml",
    )


def robots(request):
    lines = [
        "User-agent: *",
        "Disallow: /family/",
        "Disallow: /editorial/",
        "Disallow: /join/",
        "Disallow: /__dev__/",
        "Disallow: /sign-in/",
        f"Sitemap: {request.build_absolute_uri(reverse('public:sitemap'))}",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")
