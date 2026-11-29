"""Seeded articles and publication states (SPEC §43). All fictional."""

from everybranch.genealogy.models import Person
from everybranch.publishing import services
from everybranch.publishing.models import Article, ArticleRevision, Kind
from everybranch.scrapbook.models import MediaItem, Recipe


def _p(name):
    return Person.objects.get(display_name=name)


def _article(
    author,
    title,
    summary,
    body,
    *,
    people=(),
    image=None,
    category="",
    status=Article.Status.SHARED,
):
    a = Article.objects.create(
        author=author,
        title=title,
        summary=summary,
        body=body,
        category=category,
        status=status,
        featured_image=image,
    )
    a.people.set(people)
    ArticleRevision.objects.create(
        article=a, title=title, summary=summary, body=body, edited_by=author
    )
    return a


def _publish(kind, target_id, asker, publisher, note=""):
    req = services.request_publication(kind, target_id, asker, note)
    return services.approve(req, publisher, acknowledge=True, note="Lovely — thank you.")


def build(users: dict) -> None:
    eleanor, priya, jordan, casey = (
        users["historian@example.test"],
        users["contributor@example.test"],
        users["adminonly@example.test"],
        users["relative@example.test"],
    )
    theo = users["editor@example.test"]  # publisher
    porch = MediaItem.objects.get(title="The Whitlows on the porch")

    house = _article(
        eleanor,
        "The Stone House on Ridge Road",
        "How Josiah and Hannah Whitlow built a home that held five generations.",
        "Josiah Whitlow laid the first stones of the house on Ridge Road in 1874, the year "
        "Samuel was born.\n\n## A house for a growing family\n\nBy 1895 six children had "
        "passed through its doors. The porch photograph shows most of them.\n\n"
        "The family kept the farm until 1958. *Every* reunion still drives past it.",
        people=[_p("Josiah Whitlow"), _p("Hannah Brennan"), _p("Robert Whitlow")],
        image=porch,
        category="Places",
    )
    _publish(Kind.ARTICLE, house.pk, eleanor, theo)
    house.body += "\n\nA neighbour's diary mentions the house warming in the spring of 1875."
    house.save()
    ArticleRevision.objects.create(
        article=house, title=house.title, summary=house.summary, body=house.body, edited_by=eleanor
    )
    _publish(Kind.ARTICLE, house.pk, eleanor, theo, "Small addition from the diary")

    eli = _article(
        priya,
        "Eli Whitlow and the Great War",
        "A farm boy from Millbrook who never came home.",
        "Eli enlisted in 1917 and served in France with the 83rd Infantry. He died in October "
        "1918, weeks before the Armistice.\n\nHis Purple Heart is still in the family.",
        people=[_p("Eli Whitlow")],
        category="Military service",
    )
    _publish(Kind.ARTICLE, eli.pk, priya, theo)

    lake = _article(
        jordan,
        "Summers at Lake Harlow",
        "Three generations of Okafors by the water.",
        "Joseph came to Lake Harlow in 1921. Every summer since, the family has gathered by the "
        "lake. Grace Okafor still makes the pepper soup.",
        people=[_p("Joseph Okafor")],
        category="Traditions",
    )
    services.request_publication(
        Kind.ARTICLE, lake.pk, jordan, "Can we share this for the reunion?"
    )

    _article(
        eleanor,
        "Notes on the Brennan crossing",
        "Work in progress.",
        "Draft notes about Patrick and Hannah's journey from Kilcarra.",
        status=Article.Status.DRAFT,
        category="Migration",
    )

    reunion = _article(
        casey,
        "A reunion to remember",
        "The 1958 reunion at Ridge Road.",
        "Everyone came. The photograph shows most of the family.",
        category="Reunions",
    )
    _publish(Kind.ARTICLE, reunion.pk, casey, theo)
    from everybranch.publishing.models import Publication

    services.unpublish(
        Publication.objects.get(kind=Kind.ARTICLE, target_id=reunion.pk),
        theo,
        "Asked to take it down until everyone in the photo agrees.",
    )

    # Recipes: one published, one waiting, one declined.
    _publish(Kind.RECIPE, Recipe.objects.get(title="Nan's Soda Bread").pk, eleanor, theo)
    services.request_publication(
        Kind.RECIPE, Recipe.objects.get(title="Rose's Sunday Gravy").pk, eleanor
    )
    chili = services.request_publication(
        Kind.RECIPE, Recipe.objects.get(title="Weeknight Chili").pk, casey
    )
    services.reject(chili, theo, "Let's keep the public kitchen to handed-down recipes.")

    # Photos and life pages.
    _publish(Kind.PHOTO, MediaItem.objects.get(title="Josiah in his Sunday coat").pk, eleanor, theo)
    _publish(Kind.PHOTO, porch.pk, eleanor, theo)
    _publish(Kind.PERSON, _p("Josiah Whitlow").pk, eleanor, theo)
    _publish(Kind.PERSON, _p("Hannah Brennan").pk, eleanor, theo)
    _publish(Kind.PERSON, _p("Eli Whitlow").pk, priya, theo)
    services.request_publication(
        Kind.PERSON,
        _p("Margaret Brennan").pk,
        eleanor,
        "Her birth year is disputed; the page says so.",
    )
