"""The ``standard`` dataset's scrapbook and contributions, for the families in family_standard.

Everything is fictional and every image is synthetic (seed/assets.py), watermarked as such.
Together with the minimal dataset this gives roughly 60 photos and documents, 25 recipes,
30 stories and articles, 10 family mysteries and 20 pending contributions (SPEC §39).
"""

from __future__ import annotations

from everybranch.contributions import services as contributions
from everybranch.contributions.models import Op
from everybranch.genealogy.models import Fact, FactType
from everybranch.scrapbook.models import MediaKind, MemoryKind, Recipe, ResearchQuestion

from . import assets
from .builder import Builder
from .scrapbook_minimal import _media, _memory

PORTRAITS = [
    ("elias_t", "Elias Thorne at the forge door", "about 1885", "cedar"),
    ("martha_g", "Martha Greaves Thorne", "about 1880", "cedar"),
    ("caleb_t", "Caleb Thorne, aged about 30", "about 1890", "cedar"),
    ("nora_t", "Miss Nora Thorne, schoolteacher", "1895", "cedar"),
    ("silas_t", "Silas Thorne", "about 1905", "cedar"),
    ("effie_l", "Effie Lambert Thorne", "about 1905", "cedar"),
    ("hope_t", "Hope Thorne in her nurse's uniform", "1934", "cedar"),
    ("giovanni_m", "Giovanni Marchetti, stonemason", "about 1890", "harlow"),
    ("teresa_b", "Teresa Bellini, wedding portrait", "1876", ""),
    ("pietro_m", "Pietro Marchetti", "about 1910", "harlow"),
    ("luca_m", "Luca Marchetti outside the bakery", "1925", "harlow"),
    ("anders_l", "Anders Lindqvist", "about 1890", "fairhaven"),
    ("karin_h", "Karin Holm Lindqvist", "about 1890", "fairhaven"),
    ("nils_l", "Nils Lindqvist with his plough horse", "1910", "fairhaven"),
    ("oskar_l", "Oskar Lindqvist", "1915", "fairhaven"),
    ("tomas_r", "Tomás Ruiz on horseback", "about 1895", ""),
    ("lucia_r", "Lucía Ruiz Delacroix", "1920", ""),
    ("henri_d", "Henri Delacroix, railroad clerk", "1925", "millbrook"),
    ("seamus_b", "Séamus Brennan", "about 1900", "kilcarra"),
    ("kathleen_b", "Kathleen Brennan before sailing", "1891", "kilcarra"),
    ("samuel_a", "Pastor Samuel Adeyemi", "1940", "harlow"),
    ("comfort_o", "Comfort Ojo Adeyemi", "1940", "harlow"),
    ("nathan_w", "Nathan Whitlow", "about 1880", "millbrook"),
    ("homer_w", "Homer Whitlow behind the drugstore counter", "1910", "millbrook"),
    ("abel_w", "Abel Whitlow in uniform (tintype)", "1862", "millbrook"),
]

GROUPS = [
    (
        "The Thorne forge, with Elias and four of his sons",
        "about 1890",
        "cedar",
        ["elias_t", "caleb_t", "amos_t", "wesley_t", "silas_t"],
    ),
    (
        "The eleven Thorne children who grew up, at June's wedding",
        "1905",
        "cedar",
        ["caleb_t", "amos_t", "delia_t", "wesley_t", "nora_t", "mercy_t", "silas_t"],
    ),
    ("Opening day at Marchetti's Bakery", "1922", "harlow", ["luca_m", "sofia_m", "anna_k"]),
    ("Harvest on the Lindqvist farm", "1910", "fairhaven", ["nils_l", "ingrid_b", "arvid_l"]),
    ("Wedding of Henri Delacroix and Lucía Ruiz", "1919", "", ["henri_d", "lucia_r", "mateo_r"]),
    ("The Brennans at Kilcarra", "about 1900", "kilcarra", ["seamus_b", "nora_k", "liam_b"]),
    ("Kathleen and Thomas Quinn, Boston", "1894", "", ["kathleen_b", "thomas_q"]),
    (
        "The Adeyemi family outside church",
        "1935",
        "harlow",
        ["samuel_a", "comfort_o", "ruth_a", "bola_a", "femi_a"],
    ),
    ("Hale family picnic at the lake", "1928", "fairhaven", ["clifford_h", "mabel_w", "raymond_h"]),
    ("Whitlow cousins at the 1950 reunion", "1950", "millbrook", ["homer_w", "cora_w", "edith"]),
]

DOCUMENTS = [
    (
        "Abel Whitlow's enlistment paper",
        "1862",
        ["abel_w"],
        (
            "Enlisted: Abel Whitlow, age 24",
            "Company C, 82nd Ohio Vol. Inf.",
            "Occupation: farmer",
            "Fictional demonstration record",
        ),
    ),
    (
        "Church minute recording a foundling",
        "1912",
        ["hope_t"],
        (
            "Cedar Hollow Methodist Church",
            "A female infant was found",
            "on the church steps, 3rd May",
            "Given into the care of S. & E. Thorne",
        ),
    ),
    (
        "Giovanni Marchetti's naturalization certificate",
        "1892",
        ["giovanni_m"],
        (
            "Certificate of Naturalization",
            "Giovanni Marchetti",
            "Lake Harlow, Illinois",
            "Fictional demonstration record",
        ),
    ),
    (
        "Lindqvist family emigration pass",
        "1872",
        ["anders_l", "karin_h", "nils_l"],
        (
            "Utflyttningsbetyg",
            "Anders Lindqvist, wife Karin,",
            "son Nils, 1 year",
            "Östervik parish (fictional)",
        ),
    ),
    (
        "Kathleen's letter home from Boston",
        "1893",
        ["kathleen_b", "seamus_b"],
        (
            "Dear Father,",
            "Thomas and I are well settled.",
            "Tell Mam the city is very loud",
            "and the bread is not like home.",
        ),
    ),
    (
        "Ruiz land deed",
        "1888",
        ["tomas_r"],
        (
            "Deed of sale",
            "160 acres near Agua Clara",
            "to Tomás Ruiz",
            "Fictional demonstration record",
        ),
    ),
    (
        "Page from the Thorne smithy ledger",
        "1879",
        ["elias_t"],
        (
            "Shoeing, 2 horses .... 40c",
            "Wagon tyre .... $1.10",
            "Hinges for church .... 30c",
            "Paid in eggs, see Mrs. Pruitt",
        ),
    ),
]

RECIPES = [
    (
        "Martha Thorne's Molasses Cookies",
        "martha_g",
        "Cookies",
        ["1 cup molasses", "1/2 cup lard", "1 tsp soda in hot water", "flour to roll"],
        "Warm the molasses and lard. Add the soda. Work in flour until it rolls. Cut thick. "
        "Bake in a moderate oven until they just crack.",
        "Made for every child's birthday — thirteen batches a year.",
    ),
    (
        "Forge-Day Beans",
        "elias_t",
        "Main dishes",
        ["2 lb dried beans, soaked", "1/2 lb salt pork", "1 onion", "molasses and mustard"],
        "Bury everything in the bean pot and leave it at the back of the forge all day.",
        "Elias swore beans cooked by the forge fire tasted better.",
    ),
    (
        "Nora's Schoolhouse Apple Cake",
        "nora_t",
        "Cakes",
        ["3 apples, chopped", "2 cups flour", "1 cup sugar", "2 eggs", "cinnamon"],
        "Mix, pour into a buttered pan, and bake about 40 minutes.",
        "Baked on the last day of every school year.",
    ),
    (
        "Hope's Chicken Broth for the Sick",
        "hope_t",
        "Soups",
        ["1 stewing hen", "carrots, celery, onion", "salt", "a handful of rice"],
        "Simmer the hen for three hours. Strain, add vegetables and rice, cook until soft.",
        "Hope brought this to half of Cedar Hollow during the 1950s flu winters.",
    ),
    (
        "Nonna Teresa's Focaccia",
        "teresa_b",
        "Breads",
        ["4 cups flour", "yeast", "warm water", "good olive oil", "coarse salt, rosemary"],
        "Mix a soft dough, let it rise twice, press into an oiled pan with your fingertips, "
        "salt and oil generously, bake hot.",
        "Giovanni wrote it down after Teresa died so the children would remember it.",
    ),
    (
        "Marchetti's Bakery Anise Biscotti",
        "luca_m",
        "Cookies",
        ["2 cups flour", "3/4 cup sugar", "3 eggs", "anise seed", "almonds"],
        "Shape into logs, bake, slice, bake again until dry.",
        "Sold in paper bags at the bakery counter for forty years.",
    ),
    (
        "Sofia's Sunday Gravy",
        "sofia_m",
        "Main dishes",
        ["tomatoes", "pork ribs", "garlic", "basil", "a glass of red wine"],
        "Brown the meat, add everything else, and simmer from church until dinner.",
        "The pot never really left the stove on Sundays.",
    ),
    (
        "Karin's Cardamom Buns",
        "karin_h",
        "Breads",
        ["milk, butter, sugar", "yeast", "flour", "crushed cardamom", "pearl sugar"],
        "Make an enriched dough, roll with cardamom butter, twist into knots, bake.",
        "Brought from Östervik in Karin's head, not on paper.",
    ),
    (
        "Ingrid's Pea Soup",
        "ingrid_b",
        "Soups",
        ["yellow split peas", "salt pork", "onion", "thyme"],
        "Soak the peas overnight and simmer with the pork until they fall apart. Thursdays only.",
        "Always served with pancakes afterwards.",
    ),
    (
        "Signe's Saffron Bread",
        "signe_l",
        "Breads",
        ["saffron", "milk", "butter", "sugar", "raisins"],
        "An enriched dough coloured with saffron, shaped into S-curls with a raisin in each end.",
        "Made for St. Lucia's Day every December.",
    ),
    (
        "Elena Montoya's Red Chile",
        "elena_mo",
        "Sauces",
        ["dried red chiles", "garlic", "oregano", "salt", "a little flour"],
        "Toast, soak and blend the chiles. Cook with garlic and oregano until thick.",
        "Every Ruiz kitchen still keeps a jar.",
    ),
    (
        "Lucía's Biscochitos",
        "lucia_r",
        "Cookies",
        ["lard", "sugar", "anise", "flour", "cinnamon sugar for dipping"],
        "Cream lard and sugar with anise, add flour, cut into stars, dip in cinnamon sugar.",
        "Lucía made them for every Delacroix Christmas in Millbrook.",
    ),
    (
        "Henri's Railroad Coffee",
        "henri_d",
        "Drinks",
        ["coarse coffee", "a pinch of salt", "an eggshell"],
        "Boil the grounds with salt and the eggshell, settle with cold water, pour carefully.",
        "Henri claimed it was how the night clerks kept awake.",
    ),
    (
        "Nora Kelly's Brown Bread",
        "nora_k",
        "Breads",
        ["wholemeal flour", "buttermilk", "soda", "salt"],
        "Mix quickly, shape a round, cut a cross, bake in a hot oven.",
        "A cousin of Nan's soda bread — the Kilcarra and Millbrook versions differ by one egg.",
    ),
    (
        "Kathleen's Boston Brown Bread",
        "kathleen_b",
        "Breads",
        ["rye and corn meal", "molasses", "buttermilk", "raisins"],
        "Steam in a tin can for three hours.",
        "Kathleen's letter calls it 'the strangest bread I ever made'.",
    ),
    (
        "Comfort's Jollof Rice",
        "comfort_o",
        "Main dishes",
        ["rice", "tomato and pepper base", "onion", "thyme, curry, bay", "stock"],
        "Cook the base down until sweet, add stock and rice, cover tightly, steam until done.",
        "Cooked for every church harvest supper.",
    ),
    (
        "Bola's Puff-Puff",
        "bola_a",
        "Snacks",
        ["flour", "yeast", "sugar", "nutmeg", "oil for frying"],
        "Make a loose batter, let it bubble, drop spoonfuls into hot oil.",
        "Bola fried them by the hundred for weddings.",
    ),
    (
        "Mabel Hale's Lake Picnic Potato Salad",
        "mabel_w",
        "Salads",
        ["potatoes", "boiled eggs", "celery", "mayonnaise and mustard"],
        "Cool the potatoes completely before dressing. Paprika on top.",
        "Packed in the big blue bowl for every picnic at the lake.",
    ),
    (
        "June Pierce Hale's Rhubarb Crisp",
        "june_p",
        "Desserts",
        ["rhubarb", "sugar", "oats", "brown sugar", "butter"],
        "Sugar the rhubarb, cover with crumble, bake until it bubbles at the edges.",
        "From the rhubarb patch behind the Fairhaven house.",
    ),
    (
        "Louisa Whitlow's Corn Relish",
        "louisa_g",
        "Preserves",
        ["corn cut from the cob", "peppers", "onion", "vinegar, sugar, mustard seed"],
        "Simmer twenty minutes and seal in hot jars.",
        "The jars lined the cellar shelves at Nathan's farm.",
    ),
    (
        "Homer's Drugstore Lemonade",
        "homer_w",
        "Drinks",
        ["lemons", "sugar", "water", "a few mint leaves"],
        "Make a syrup with the sugar and lemon peel, add juice and cold water.",
        "Five cents a glass at Whitlow's Pharmacy, 1910.",
    ),
]

STORIES = [
    (
        "Thirteen birthdays",
        "martha_g",
        "1870s-1880s",
        MemoryKind.STORY,
        ["martha_g", "elias_t"],
        "Martha Thorne kept a calendar on the kitchen wall with thirteen birthdays circled. "
        "Two of the circles were drawn in black after Hester and little Jasper died. She still "
        "baked molasses cookies on their days.",
    ),
    (
        "The baby on the church steps",
        "hope_t",
        "1912",
        MemoryKind.STORY,
        ["hope_t", "silas_t", "effie_l"],
        "In May 1912 the sexton found a baby wrapped in a grey shawl on the steps of the "
        "Methodist church. Silas and Effie Thorne took her home that night and named her Hope. "
        "Nobody ever came for her, and nobody in the family has found out who left her.",
    ),
    (
        "Hope the nurse",
        "hope_t",
        "1930s-1970s",
        MemoryKind.MEMORY,
        ["hope_t"],
        "Aunt Hope delivered half the babies in Cedar Hollow and could take out a splinter "
        "without you noticing. She said being found on a doorstep made her want to find people "
        "who needed her.",
    ),
    (
        "Abel's last letter",
        "abel_w",
        "1863",
        MemoryKind.STORY,
        ["abel_w", "sarah_c"],
        "Abel's last letter home, written in June 1863, asks his mother to save him a piece of "
        "pie. The family heard in August that he had been killed in July.",
    ),
    (
        "Homer's soda fountain",
        "homer_w",
        "1910s",
        MemoryKind.MEMORY,
        ["homer_w"],
        "Uncle Homer let children sit at the soda fountain even if they had no nickel, as long "
        "as they read him the newspaper headlines.",
    ),
    (
        "Giovanni's two families",
        "giovanni_m",
        "1890s",
        MemoryKind.STORY,
        ["giovanni_m", "teresa_b", "anna_k", "rose", "luca_m"],
        "When Teresa died in 1890 Giovanni was left with three children and a new baby who "
        "did not survive. He married Anna Kowal three years later; Luca and Sofia were born to "
        "her. Rose always called Anna 'Mamma Anna'.",
    ),
    (
        "Opening the bakery",
        "luca_m",
        "1922",
        MemoryKind.STORY,
        ["luca_m", "sofia_m", "anna_k"],
        "Luca opened Marchetti's Bakery the year after his father died, with money his mother "
        "had saved in a biscuit tin. Sofia did the books.",
    ),
    (
        "Ice on the lake",
        "nils_l",
        "1910s",
        MemoryKind.MEMORY,
        ["nils_l", "arvid_l"],
        "Nils cut ice from the lake every January and packed it in sawdust in the barn. Arvid "
        "remembered the sound of the saw.",
    ),
    (
        "The 1918 influenza",
        "oskar_l",
        "1918",
        MemoryKind.STORY,
        ["oskar_l", "ben_t", "elsa_l"],
        "Oskar Lindqvist in Fairhaven and Benjamin Thorne in Cedar Hollow both died in the "
        "autumn of 1918, within weeks of each other. The two families didn't know each other "
        "then; Samuel Whitlow had married into both.",
    ),
    (
        "St. Lucia's Day",
        "signe_l",
        "1920s-1990s",
        MemoryKind.MEMORY,
        ["signe_l"],
        "Aunt Signe woke the whole house before dawn on 13 December with saffron buns and "
        "candles. She kept it up until she was ninety.",
    ),
    (
        "From Agua Clara to Millbrook",
        "lucia_r",
        "1919-1925",
        MemoryKind.STORY,
        ["lucia_r", "henri_d", "frank"],
        "Lucía met Henri when his railroad survey crew stopped at her father's ranch. They "
        "married in Agua Clara and moved to Millbrook, where Frank was born in 1924.",
    ),
    (
        "The deed in the trunk",
        "tomas_r",
        "1888",
        MemoryKind.STORY,
        ["tomas_r"],
        "The deed to Tomás Ruiz's land was found in a trunk in 1975, wrapped in a "
        "handkerchief embroidered with an E.",
    ),
    (
        "Séamus stays",
        "seamus_b",
        "1860s",
        MemoryKind.STORY,
        ["seamus_b", "owen_b", "patrick"],
        "When Patrick and Hannah went to America, their eldest brother Séamus stayed to work the "
        "Kilcarra farm. The two halves of the family wrote to each other for eighty years.",
    ),
    (
        "Kathleen's crossing",
        "kathleen_b",
        "1891",
        MemoryKind.STORY,
        ["kathleen_b"],
        "Kathleen sailed alone at eighteen with a letter of introduction to a cousin who had "
        "already moved away. She found work in a laundry and married Thomas Quinn three years "
        "later.",
    ),
    (
        "Letters to Kilcarra",
        "una_b",
        "1950s",
        MemoryKind.MEMORY,
        ["una_b", "michael"],
        "Úna kept every letter from 'the American cousins' in a biscuit tin. They are now "
        "scanned in the archive.",
    ),
    (
        "Harvest supper",
        "samuel_a",
        "1930s",
        MemoryKind.STORY,
        ["samuel_a", "comfort_o", "ruth_a"],
        "Every October Pastor Adeyemi's church held a harvest supper. Comfort cooked jollof rice "
        "for two hundred, and Ruth and Bola served.",
    ),
    (
        "The other John Hale",
        "albert_h",
        "1870s",
        MemoryKind.STORY,
        ["albert_h", "john_hale_b", "john_hale_a"],
        "There were two John Hales in Lake Harlow, and it took the family thirty years to sort "
        "out which one was ours. Albert was the son of the *other* John Hale — which makes "
        "Thomas Hale's side no relation to Bridget at all.",
    ),
    (
        "Picnics at the lake",
        "raymond_h",
        "1930s",
        MemoryKind.MEMORY,
        ["raymond_h", "clifford_h", "mabel_w"],
        "Raymond remembered rowing his father across the lake every Fourth of July while his "
        "mother set out the potato salad.",
    ),
    (
        "The household nobody can place",
        "cl_amos",
        "1850",
        MemoryKind.STORY,
        ["cl_amos", "cl_hettie", "cl_william"],
        "The 1850 census shows an Amos and Hettie Whitlow in Cedar Hollow with a son William. "
        "They're surely related to Ezekiel's family in Millbrook — but how?",
    ),
    (
        "Cousins after all",
        "erik_l",
        "2010",
        MemoryKind.MEMORY,
        ["priya", "rowan", "clara"],
        "At Rowan and Priya's wedding, Great-aunt Signe's notes turned up showing that Priya's "
        "great-great-grandfather Nils was Clara Lindqvist's brother. Rowan descends from Clara. "
        "The cake was cut by two very distant cousins.",
    ),
]

MYSTERIES = [
    (
        "Who left Hope at the church?",
        "hope_t",
        "A baby girl was left on the Methodist church steps in Cedar Hollow in May 1912, wrapped "
        "in a grey shawl. Were her parents local?",
        ["hope_t"],
    ),
    (
        "Where was Abel Whitlow buried?",
        "abel_w",
        "Abel died in July 1863. Was he buried in the field, or brought home?",
        ["abel_w"],
    ),
    (
        "How are Amos and Hettie Whitlow connected?",
        "cl_amos",
        "The 1850 Cedar Hollow household of Amos and Hettie Whitlow isn't linked to the rest of "
        "the family yet.",
        ["cl_amos", "cl_hettie", "ezekiel_w"],
    ),
    (
        "What happened to Marlene Thorne?",
        "marlene_t",
        "Dale's sister Marlene left Cedar Hollow around 1955. Nobody knows whether she's living.",
        ["marlene_t", "dale_t"],
    ),
    (
        "Whose initial is on the handkerchief?",
        "tomas_r",
        "The Ruiz deed was wrapped in a handkerchief embroidered with an E. Elena Montoya's — or "
        "someone earlier?",
        ["tomas_r", "elena_mo"],
    ),
    (
        "Did Kathleen have a cousin in Boston?",
        "kathleen_b",
        "Kathleen's letter of introduction names 'cousin Bridie'. Who was she?",
        ["kathleen_b"],
    ),
]

# Pending suggestions: (submitter email, person key, title, op, payload, target fact key)
PENDING = [
    (
        "contributor@example.test",
        "nils_l",
        "Nils on the 1910 census",
        FactType.RESIDENCE,
        {"date": "1910", "place": "Fairhaven", "description": "Listed as farmer, owns farm"},
    ),
    (
        "contributor@example.test",
        "karin_h",
        "Karin's confirmation",
        FactType.RELIGIOUS,
        {"date": "1864", "place": "Östervik", "description": "Confirmed in Östervik church"},
    ),
    (
        "contributor@example.test",
        "arvid_l",
        "Arvid's schooling",
        FactType.EDUCATION,
        {"date": "1921", "place": "Fairhaven", "value": "Fairhaven High School"},
    ),
    (
        "relative@example.test",
        "raymond_h",
        "Raymond in the Navy",
        FactType.MILITARY,
        {"date": "1942", "value": "US Navy, Pacific"},
    ),
    (
        "relative@example.test",
        "clifford_h",
        "Clifford's hardware store",
        FactType.BUSINESS,
        {"date": "1925", "place": "Fairhaven", "value": "Hale Hardware"},
    ),
    (
        "relative@example.test",
        "mabel_w",
        "Mabel's teaching",
        FactType.OCCUPATION,
        {"date": "1912", "value": "Schoolteacher"},
    ),
    (
        "cousin@example.test",
        "samuel_a",
        "Pastor Adeyemi's arrival",
        FactType.IMMIGRATION,
        {"date": "1918", "place": "Lake Harlow"},
    ),
    (
        "cousin@example.test",
        "comfort_o",
        "Comfort's nursing certificate",
        FactType.EDUCATION,
        {"date": "1919", "value": "Nursing certificate"},
    ),
    (
        "cousin@example.test",
        "chukwudi_o",
        "Chukwudi's trading post",
        FactType.BUSINESS,
        {"date": "1925", "place": "Ebereke", "value": "Palm oil trader"},
    ),
    (
        "contributor@example.test",
        "elias_t",
        "Elias on the 1870 census",
        FactType.RESIDENCE,
        {"date": "1870", "place": "Cedar Hollow", "description": "Blacksmith, with 8 children"},
    ),
    (
        "contributor@example.test",
        "silas_t",
        "Silas took over the forge",
        FactType.BUSINESS,
        {"date": "1910", "place": "Cedar Hollow", "value": "Thorne & Son, smiths"},
    ),
    (
        "relative@example.test",
        "giovanni_m",
        "Giovanni worked on the courthouse",
        FactType.OCCUPATION,
        {"date": "1898", "value": "Stonemason, Lake Harlow courthouse"},
    ),
    (
        "relative@example.test",
        "luca_m",
        "Luca's retirement",
        FactType.RETIREMENT,
        {"date": "1962", "place": "Lake Harlow"},
    ),
    (
        "cousin@example.test",
        "kathleen_b",
        "Kathleen's arrival in Boston",
        FactType.IMMIGRATION,
        {"date": "June 1891", "place": "Boston"},
    ),
    (
        "contributor@example.test",
        "homer_w",
        "Homer's pharmacy licence",
        FactType.ACHIEVEMENT,
        {"date": "1902", "value": "Licensed pharmacist"},
    ),
]


def _evidence(text: str) -> dict:
    return {
        "new_source": {"title": text, "source_type": "oral_history", "derivation": "original"},
        "detail": "",
    }


def build(b: Builder, users: dict) -> None:
    eleanor = users["historian@example.test"]
    priya = users["contributor@example.test"]
    casey = users["relative@example.test"]
    ngozi = users["cousin@example.test"]
    adders = [eleanor, priya, casey, ngozi]

    def place_name(key):
        return b.places[key].name if key and key in b.places else ""

    for i, (key, caption, date, place) in enumerate(PORTRAITS):
        _media(
            adders[i % len(adders)],
            assets.portrait(caption, seed=300 + i),
            title=caption,
            date=date,
            place=place_name(place),
            people=[(b.people[key], "")],
            description="Synthetic demonstration image.",
        )
    for i, (caption, date, place, keys) in enumerate(GROUPS):
        _media(
            adders[(i + 1) % len(adders)],
            assets.group_photo(caption, len(keys), seed=400 + i),
            title=caption,
            date=date,
            place=place_name(place),
            people=[
                (b.people[k], f"{'left' if n == 0 else 'standing'}") for n, k in enumerate(keys)
            ],
            description="Synthetic demonstration image.",
        )
    for i, (title, date, keys, lines) in enumerate(DOCUMENTS):
        _media(
            eleanor,
            assets.document(title, lines, seed=500 + i),
            title=title,
            kind=MediaKind.DOCUMENT,
            date=date,
            people=[(b.people[k], "") for k in keys],
            description="Fictional demonstration document.",
        )

    for i, (title, key, category, ingredients, method, story) in enumerate(RECIPES):
        person = b.people[key]
        card = _media(
            adders[i % len(adders)],
            assets.recipe_card(title, tuple(ingredients[:4]), "the family", seed=600 + i),
            title=f"{title} — original card",
            kind=MediaKind.RECIPE_CARD,
            people=[(person, "")],
        )
        recipe = Recipe.objects.create(
            added_by=adders[i % len(adders)],
            title=title,
            credited_person=person,
            card=card,
            category=category,
            ingredients="\n".join(ingredients),
            instructions=method,
            story=story,
        )
        recipe.people.add(person)

    for i, (title, _owner, period, kind, keys, body) in enumerate(STORIES):
        _memory(
            adders[i % len(adders)],
            title,
            body,
            kind=kind,
            period=period if period[:4].isdigit() and "-" not in period else "",
            people=[b.people[k] for k in keys],
        )

    for title, _key, description, keys in MYSTERIES:
        q = ResearchQuestion.objects.create(added_by=eleanor, title=title, description=description)
        q.people.set([b.people[k] for k in keys])

    # Branches for the new family lines (eight in all with the minimal dataset's four).
    from everybranch.genealogy.models import Branch

    for name, slug, anchor, description in (
        (
            "The Thornes of Cedar Hollow",
            "thornes-of-cedar-hollow",
            "jonas_t",
            "Three generations of blacksmiths, and Elias and Martha's thirteen children.",
        ),
        (
            "The Marchettis of Lake Harlow",
            "marchettis-of-lake-harlow",
            "giovanni_m",
            "Giovanni the stonemason, his two families, and the bakery.",
        ),
        (
            "The Lindqvists of Fairhaven",
            "lindqvists-of-fairhaven",
            "anders_l",
            "Swedish farmers who came to Fairhaven in 1872.",
        ),
        (
            "The Ruiz family of Agua Clara",
            "ruiz-of-agua-clara",
            "tomas_r",
            "Ranchers in New Mexico, and the Delacroix-Ruiz family in Millbrook.",
        ),
    ):
        Branch.objects.create(
            name=name,
            slug=slug,
            definition=Branch.Definition.DESCENDANTS,
            anchor=b.people[anchor],
            description=description,
            created_by=eleanor,
        )

    by_email = {u.email: u for u in users.values()}
    for email, key, title, fact_type, payload in PENDING:
        person = b.people[key]
        contributions.create_changeset(
            submitter=by_email[email],
            title=title,
            reason="Family papers and memory",
            subject=person,
            changes=[
                {
                    "op": Op.ADD_FACT,
                    "target_person": person,
                    "payload": {
                        "fact_type": fact_type,
                        "date": payload.get("date", ""),
                        "place": payload.get("place", ""),
                        "value": payload.get("value", ""),
                        "description": payload.get("description", ""),
                        "evidence": _evidence(f"{title} — family papers (fictional)"),
                    },
                }
            ],
        )
    # A correction to a disputed date, waiting for review.
    birth = Fact.objects.filter(person=b.people["june_t"], fact_type=FactType.BIRTH).first()
    if birth:
        contributions.create_changeset(
            submitter=priya,
            title="June Thorne was born in 1883, not 1884",
            reason="The family Bible says 1883",
            subject=b.people["june_t"],
            changes=[
                {
                    "op": Op.CORRECT_FACT,
                    "target_fact": birth,
                    "payload": {
                        "fact_type": FactType.BIRTH,
                        "date": "1883",
                        "place": "",
                        "value": "",
                        "description": "",
                        "evidence": _evidence("Thorne Family Bible, birth page (fictional)"),
                    },
                }
            ],
        )
