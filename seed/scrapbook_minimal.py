"""Fictional scrapbook content for the minimal dataset.

All images are synthetic (seed/assets.py).
"""

from types import SimpleNamespace

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from everybranch.core.fuzzydate import FuzzyDate
from everybranch.core.models import set_fuzzy
from everybranch.genealogy.models import Circle, Person, Place
from everybranch.scrapbook import services
from everybranch.scrapbook.files import process_upload
from everybranch.scrapbook.models import (
    Comment,
    ItemVisibility,
    MediaItem,
    MediaKind,
    Memory,
    MemoryKind,
    Moderation,
    PersonTag,
    QuestionStatus,
    Recipe,
    Report,
    ResearchQuestion,
)

from . import assets


def _p(name: str, **extra) -> Person:
    return Person.objects.get(display_name=name, **extra)


def _media(
    user,
    data: bytes,
    *,
    title,
    kind=MediaKind.PHOTO,
    date="",
    place="",
    creator="",
    description="",
    tags="",
    people=(),
    labels=(),
    visibility=ItemVisibility.MEMBERS,
    circle=None,
) -> MediaItem:
    processed = process_upload(SimpleUploadedFile(f"{title[:40]}.jpg", data))
    item = MediaItem(
        added_by=user,
        kind=kind,
        title=title,
        description=description,
        creator=creator,
        tags=tags,
        visibility=visibility,
        circle=circle,
        place=Place.objects.filter(name=place).first() if place else None,
        original=processed.original,
        original_name=processed.original_name,
        content_type=processed.content_type,
        size=processed.size,
        sha256=processed.sha256,
        width=processed.width,
        height=processed.height,
        display=processed.display,
        thumbnail=processed.thumbnail,
    )
    set_fuzzy(item, FuzzyDate.parse(date))
    item.save()
    for person, position in people:
        PersonTag.objects.create(
            media=item,
            person=person,
            position=position,
            status=PersonTag.Status.CONFIRMED,
            suggested_by=user,
        )
    for label, position in labels:
        PersonTag.objects.create(media=item, label=label, position=position, suggested_by=user)
    return item


def _memory(
    user,
    title,
    body,
    *,
    kind=MemoryKind.MEMORY,
    period="",
    people=(),
    visibility=ItemVisibility.MEMBERS,
    circle=None,
    media=(),
) -> Memory:
    memory = Memory(
        added_by=user, kind=kind, title=title, body=body, visibility=visibility, circle=circle
    )
    set_fuzzy(memory, FuzzyDate.parse(period), "period")
    memory.save()
    memory.people.set(people)
    memory.media.set(media)
    return memory


def build(users: dict) -> None:
    admin, priya, casey = (
        users["admin@example.test"],
        users["contributor@example.test"],
        users["relative@example.test"],
    )
    jordan, ngozi, eleanor = (
        users["adminonly@example.test"],
        users["cousin@example.test"],
        users["historian@example.test"],
    )
    whitlow = Circle.objects.get(slug="whitlow-brennan")
    P = SimpleNamespace(
        **{
            k: _p(v)
            for k, v in {
                "josiah": "Josiah Whitlow",
                "hannah": "Hannah Brennan",
                "samuel": "Samuel Whitlow",
                "ada": "Ada Whitlow",
                "martha": "Martha Whitlow",
                "eli": "Eli Whitlow",
                "george": "George Whitlow",
                "margaret": "Margaret Brennan",
                "harold": "Harold Whitlow",
                "dorothy": "Dorothy Whitlow",
                "michael": "Michael Brennan",
                "rose": "Rose Marchetti",
                "joseph": "Joseph Okafor",
                "esther": "Esther",
                "grace": "Grace Okafor",
                "robert": "Robert Whitlow",
                "lily": "Lily Whitlow",
                "owen": "Owen Whitlow",
                "mia": "Mia Hale",
                "casey": "Casey Hale",
                "daniel": "Daniel Whitlow",
                "isaac": "Isaac Okafor",
                "patrick": "Patrick Brennan",
            }.items()
        }
    )

    # --- Photographs ---------------------------------------------------------------------
    _media(
        admin,
        assets.portrait("Josiah Whitlow, about 1890", 11),
        title="Josiah in his Sunday coat",
        date="abt 1890",
        place="Millbrook",
        creator="A travelling photographer",
        people=[(P.josiah, "")],
        tags="portrait",
    )
    _media(
        admin,
        assets.portrait("Hannah (Nan) Whitlow", 12),
        title="Nan Whitlow",
        date="abt 1880",
        people=[(P.hannah, "")],
        tags="portrait",
    )
    porch = _media(
        eleanor,
        assets.group_photo("The Whitlows on the Ridge Road porch, 1895", 6, 13),
        title="The Whitlows on the porch",
        date="1895",
        place="Millbrook",
        description="The stone house on Ridge Road. Ruth isn't born yet; the girl in "
        "front is a mystery.",
        people=[
            (P.josiah, "standing, left"),
            (P.hannah, "seated, centre"),
            (P.samuel, "standing, right"),
            (P.ada, "seated beside Hannah"),
            (P.martha, "on Hannah's lap"),
        ],
        labels=[("Girl seated in front", "front row")],
        tags="family, house",
    )
    _media(
        priya,
        assets.portrait("Eli Whitlow, 1917", 14),
        title="Eli in uniform",
        date="1917",
        people=[(P.eli, "")],
        tags="military",
    )
    _media(
        eleanor,
        assets.group_photo("George & Margaret, June 1922", 2, 15),
        title="George and Margaret's wedding",
        date="10 June 1922",
        place="Cedar Hollow",
        people=[(P.george, "left"), (P.margaret, "right")],
        tags="wedding",
    )
    _media(
        casey,
        assets.group_photo("Picnic, Cedar Hollow", 5, 16),
        title="Picnic at Cedar Hollow",
        date="abt 1930",
        place="Cedar Hollow",
        description="Found in a shoebox. No one is sure who these people are.",
        tags="unidentified, picnic",
    )
    _media(
        casey,
        assets.group_photo("Reunion 1958", 7, 17),
        title="The 1958 reunion",
        date="1958",
        people=[(P.dorothy, "front row, second from left"), (P.harold, "back row, centre")],
        labels=[("Man with a hat", "back row, far right")],
        tags="reunion",
    )
    _media(
        jordan,
        assets.group_photo("Joseph & Esther, Lake Harlow", 2, 18),
        title="Joseph and Esther at Lake Harlow",
        date="abt 1925",
        place="Lake Harlow",
        people=[(P.joseph, "left"), (P.esther, "right")],
    )
    _media(
        jordan,
        assets.group_photo("Grace & Robert, 1976", 2, 19),
        title="Grace and Robert's wedding day",
        date="1976",
        place="Lake Harlow",
        people=[(P.grace, "left"), (P.robert, "right")],
        tags="wedding",
    )
    lake = _media(
        priya,
        assets.group_photo("At the lake, summer 2023", 2, 20),
        title="Lily and Owen at the lake",
        date="2023",
        people=[(P.lily, "left"), (P.owen, "right")],
        visibility=ItemVisibility.CIRCLE,
        circle=whitlow,
    )
    _media(
        casey,
        assets.portrait("School photo, 2022", 21),
        title="Mia's school photo",
        date="2022",
        people=[(P.mia, "")],
    )

    # --- Documents -------------------------------------------------------------------------
    census = _media(
        eleanor,
        assets.document(
            "1910 Census, Cedar Hollow (fictional)",
            (
                "Line 14  BRENNAN, Michael   Head   M  35  Ohio   Farmer",
                "Line 15  BRENNAN, Rose      Wife   F  31  Ohio",
                "Line 16  BRENNAN, Margaret  Dau    F   9  Ohio",
            ),
            22,
        ),
        title="1910 census page, Cedar Hollow",
        kind=MediaKind.DOCUMENT,
        date="1910",
        people=[(P.michael, "line 14"), (P.rose, "line 15"), (P.margaret, "line 16")],
    )
    _media(
        priya,
        assets.document(
            "Ashford County Gazette, 1944",
            (
                "SAMUEL WHITLOW, BLACKSMITH, DIES AT 69",
                "Mr. Whitlow kept the forge on Main Street for forty years.",
                "He leaves his wife Lydia, sons George and Walter,",
                "and daughter Edith. Services at Ashford Hill.",
            ),
            23,
        ),
        title="Samuel's obituary clipping",
        kind=MediaKind.DOCUMENT,
        date="1944",
        people=[(P.samuel, "")],
    )
    _media(
        admin,
        assets.document(
            "Decree of Adoption (sealed copy)",
            (
                "In the matter of the adoption of a male infant,",
                "renamed DANIEL WHITLOW, by Harold and Ellen Whitlow.",
                "Granted this day, 1963.",
            ),
            24,
        ),
        title="Daniel's adoption decree",
        kind=MediaKind.DOCUMENT,
        date="1963",
        people=[(P.daniel, "")],
        visibility=ItemVisibility.RESTRICTED,
        description="Kept private at Daniel's request.",
    )

    # --- Recipes (with original cards) -----------------------------------------------------
    def recipe(user, title, credited, card_lines, hand, seed, **fields):
        card = _media(
            user,
            assets.recipe_card(title, card_lines, hand, seed),
            title=f"{title} — original card",
            kind=MediaKind.RECIPE_CARD,
            people=[(credited, "")] if credited else [],
        )
        r = Recipe.objects.create(
            added_by=user, title=title, credited_person=credited, card=card, **fields
        )
        if credited:
            r.people.add(credited)
        return r

    recipe(
        admin,
        "Nan's Soda Bread",
        P.hannah,
        (
            "4 cups flour",
            "1 tsp soda, 1 tsp salt",
            "buttermilk till it's right",
            "hot oven, cross on top",
        ),
        "Nan",
        31,
        description="The bread that came over from Kilcarra.",
        category="Bread",
        ingredients="4 cups flour\n1 teaspoon baking soda\n1 teaspoon salt\n"
        'About 1¾ cups buttermilk ("till it\'s right")',
        instructions="Heat the oven hot (about 425°F).\n\nMix the dry things, make a well, "
        "and pour in most of the buttermilk. Stir quickly — don't knead much.\n\n"
        "Shape a round, cut a deep cross, and bake about 40 minutes until it "
        "sounds hollow underneath.",
        prep_time="10 minutes",
        cook_time="40 minutes",
        servings="One loaf",
        story='Nan made this every Saturday. Dorothy said the cross was "to let the fairies out".',
        notes="Some cousins add a handful of raisins.",
    )
    recipe(
        eleanor,
        "Rose's Sunday Gravy",
        P.rose,
        ("pork bones + 2 lb beef", "4 cans tomatoes", "garlic — lots", "cook ALL morning"),
        "Rose",
        32,
        category="Main dish",
        ingredients="2 lb beef chuck\nA few pork neck bones\n4 cans crushed tomatoes\n"
        "1 whole head of garlic\nOlive oil, basil, salt",
        instructions="Brown the meat in oil.\n\nAdd garlic, then tomatoes and a can of "
        "water.\n\nSimmer on the lowest heat all morning, stirring when you "
        "pass by.",
        cook_time="4 hours",
        servings="A crowd",
        story="Served after church at the Brennan farm every week from the 1910s on.",
    )
    recipe(
        jordan,
        "Esther's Jollof Rice",
        P.esther,
        ("rice, 3 cups", "tomato + pepper paste", "thyme, bay", "let it catch at the bottom"),
        "Esther",
        33,
        category="Main dish",
        ingredients="3 cups long-grain rice\n4 tomatoes and 2 red peppers, blended\n"
        "1 onion\nThyme, bay leaf, stock",
        instructions="Fry the onion, add the blended tomato and pepper and cook down.\n\n"
        "Add stock and seasoning, then the rice.\n\nCover tightly and let it "
        "catch a little at the bottom — that's the best part.",
        story="Esther cooked this for every Okafor wedding until 1969.",
    )
    recipe(
        casey,
        "Dot's Apple Cake",
        P.dorothy,
        ("3 apples", "1 c sugar, 2 eggs", "flour — 'enough'", "cinnamon!!"),
        "Aunt Dot",
        34,
        category="Dessert",
        ingredients="3 tart apples\n1 cup sugar\n2 eggs\n"
        'About 1½ cups flour ("enough")\n2 tsp cinnamon',
        instructions="Slice the apples and toss with cinnamon and half the sugar.\n\n"
        "Beat the eggs with the rest of the sugar, fold in flour.\n\n"
        "Layer in a pan and bake at 350°F about 50 minutes.",
    )
    Recipe.objects.create(
        added_by=jordan,
        title="Grace's Pepper Soup",
        credited_person=P.grace,
        category="Soup",
        ingredients="Goat meat or chicken\nPepper soup spice\n"
        "Scotch bonnet (careful!)\nUtazi leaves",
        instructions="Simmer the meat with spice and pepper until tender.",
        servings="Serves 6",
    )
    Recipe.objects.create(
        added_by=casey,
        title="Weeknight Chili",
        credited_text="My own",
        category="Main dish",
        ingredients="1 lb ground beef\n2 cans beans\n1 jar salsa",
        instructions="Brown, dump, simmer 30 minutes.",
    )

    # --- Memories and stories ------------------------------------------------------------------
    _memory(
        casey,
        "Summers on Ridge Road",
        "Grandpa Harold let us steer the tractor down the lane, as long as Grandma Betty "
        "wasn't watching. Aunt Dot always had cake on the porch.",
        period="the 1980s",
        people=[P.harold, P.dorothy],
    )
    _memory(
        admin,
        "Why Nan cut a cross in the bread",
        kind=MemoryKind.STORY,
        body="The family story is that Nan learned the bread from her mother Mary in "
        "Kilcarra, and that the cross was to let the fairies out.",
        period="the 1910s",
        people=[P.hannah],
    )
    _memory(
        jordan,
        "How Joseph came to Lake Harlow",
        kind=MemoryKind.STORY,
        body="Joseph arrived in 1921 with a letter of introduction and one good suit. "
        "Within a year he'd written to his brother that he would stay for good.",
        period="1921",
        people=[P.joseph],
        media=[],
    )
    _memory(
        eleanor,
        "What Aunt Dot told me about Margaret",
        body='Dot said her mother ran the post office "like a ship" and knew every family '
        "in the county by their handwriting.",
        period="the 1950s",
        people=[P.margaret, P.dorothy],
        media=[census],
    )
    _memory(
        priya,
        "Lily's first fish",
        "Lily caught a sunfish the size of her hand and insisted we put it back so it "
        'could "tell its family".',
        period="2023",
        people=[P.lily],
        visibility=ItemVisibility.CIRCLE,
        circle=whitlow,
        media=[lake],
    )
    hidden = _memory(
        casey,
        "What really happened with the Thornes",
        "(Gossip about living relatives.)",
        period="the 1990s",
    )
    Memory.objects.filter(pk=hidden.pk).update(
        moderation=Moderation.HIDDEN, moderation_note="Unkind about living relatives."
    )

    # --- Family mysteries ----------------------------------------------------------------------
    def question(
        user, title, description, status=QuestionStatus.OPEN, people=(), media=(), resolution=""
    ):
        q = ResearchQuestion.objects.create(
            added_by=user,
            title=title,
            description=description,
            status=status,
            resolution=resolution,
        )
        q.people.set(people)
        q.media.set(media)
        return q

    esther_q = question(
        jordan,
        "Who were Esther's parents?",
        "We don't know Esther's maiden name. Her 1919 marriage record is missing.",
        people=[P.esther],
    )
    question(
        eleanor,
        "Where is Eli buried?",
        "Eli died in France in October 1918. Was he brought home to Ashford Hill?",
        QuestionStatus.IN_PROGRESS,
        people=[P.eli],
    )
    porch_q = question(
        casey,
        "Who is the girl on the porch?",
        "The 1895 porch photo shows a girl in front who isn't one of Josiah's children.",
        QuestionStatus.AWAITING,
        media=[porch],
    )
    question(
        priya,
        "Which birth year is right for Margaret?",
        "The 1910 census suggests 1901; her headstone says 1903.",
        people=[P.margaret],
    )
    question(
        ngozi,
        "Was Isaac really Joseph's father?",
        "Only a letter and an online tree name him.",
        QuestionStatus.INCONCLUSIVE,
        people=[P.isaac, P.joseph],
        resolution="No record has turned up either way; keeping the link unverified.",
    )
    question(
        eleanor,
        "When did the Brennans leave Kilcarra?",
        "Patrick arrived in 1868 — did Hannah travel with him?",
        QuestionStatus.RESOLVED,
        people=[P.patrick, P.hannah],
        resolution="Hannah arrived in 1866, two years before Patrick (Dorothy's 1998 "
        "recollection; passenger list).",
    )

    # --- Comments and reports --------------------------------------------------------------
    Comment.objects.create(
        question=porch_q,
        author=priya,
        body="Could it be a Lindqvist cousin? Clara's family lived nearby.",
    )
    Comment.objects.create(
        question=esther_q,
        author=ngozi,
        body="Grandma Ruth once said Esther came from a family of traders.",
    )
    first_photo = MediaItem.objects.get(title="The Whitlows on the porch")
    Comment.objects.create(
        media=first_photo,
        author=casey,
        body="That's definitely Nan in the middle — same as her portrait.",
    )
    rude = Comment.objects.create(
        media=first_photo,
        author=casey,
        body="(an off-topic rant)",
        hidden=True,
        hidden_reason="Off-topic",
    )
    flagged = Comment.objects.create(
        recipe=Recipe.objects.get(title="Weeknight Chili"),
        author=priya,
        body="Is this really a family recipe? 😄",
    )
    services.report(
        reporter=casey,
        target_field="comment",
        target=flagged,
        reason="Feels a bit snarky about my recipe.",
    )
    Report.objects.create(
        reporter=priya,
        memory=hidden,
        reason="This is unkind about living relatives.",
        status=Report.Status.RESOLVED,
        resolution="Hidden; talked with Casey.",
        resolved_by=admin,
        resolved_at=timezone.now(),
    )
    Report.objects.create(
        reporter=eleanor,
        comment=rude,
        reason="Off-topic.",
        status=Report.Status.RESOLVED,
        resolution="Hidden.",
        resolved_by=admin,
        resolved_at=timezone.now(),
    )
