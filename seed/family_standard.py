"""The ``standard`` dataset's extra family: about 100 more fictional people (≈150 in all).

Everything here is invented. The minimal dataset's families stay exactly as they are; these
lines grow out of them, mostly through a spouse who "brings a whole branch":

* **Thorne** — Lydia Thorne's family of Cedar Hollow blacksmiths: thirteen children (two lost
  in infancy), and Hope, a foundling left at the Methodist church in 1912 and adopted.
* **Marchetti** — Rose's father Giovanni, a widower who remarried: half-siblings.
* **Lindqvist** — Clara's Swedish parents in Fairhaven. Priya Lindqvist turns out to descend
  from Clara's brother, so she and Rowan are distant cousins.
* **Delacroix-Ruiz** — Frank's parents from Agua Clara, New Mexico, and Anne's family.
* **Brennans of Kilcarra** — the brother who stayed in Ireland, and a sister who sailed to Boston.
* **Okafor and Adeyemi** — Joseph's brother in Ebereke; Ruth Adeyemi's parents.
* **Hale** — the *other* John Hale's descendants, down to Thomas Hale.
* **Whitlow** — Josiah's parents and siblings, a Civil War soldier, and a disconnected
  research cluster (an 1850 census household nobody has linked yet).

Sources (birth, baptism, marriage, death, obituary and census records) are generated for these
people with consistent, clearly fictional titles.
"""

from __future__ import annotations

from everybranch.evidence.models import SourceType
from everybranch.genealogy.models import (
    Confidence,
    FactType,
    LivingStatus,
    ParentKind,
    Sex,
    UnionStatus,
)

from .builder import Builder

F, M = Sex.FEMALE, Sex.MALE
LIVING, DECEASED, UNKNOWN = LivingStatus.LIVING, LivingStatus.DECEASED, LivingStatus.UNKNOWN

PLACES = [
    ("ostervik", "Östervik", "Östervik, Värmland, Sweden"),
    ("sanlorenzo", "San Lorenzo in Valle", "San Lorenzo in Valle, Liguria, Italy"),
    ("aguaclara", "Agua Clara", "Agua Clara, Rio Arriba County, New Mexico, USA"),
    ("boston", "Boston", "Boston, Massachusetts, USA"),
    ("cedar_church", "Cedar Hollow Methodist Church", "Cedar Hollow, Ashford County, Ohio, USA"),
]

# key, given, surname, sex, born, died, born_at, died_at, extra
# extra: status override, occupation, names (other names), summary
PEOPLE = [
    # --- Thorne -----------------------------------------------------------------------------
    ("jonas_t", "Jonas", "Thorne", M, "1805", "1871", "cedar", "cedar", {"job": "Blacksmith"}),
    ("abigail_p", "Abigail", "Pruitt", F, "about 1810", "1880", None, "cedar", {}),
    ("elias_t", "Elias", "Thorne", M, "1838", "1910", "cedar", "cedar", {"job": "Blacksmith"}),
    ("martha_g", "Martha", "Greaves", F, "1842", "1915", None, "cedar", {}),
    ("caleb_t", "Caleb", "Thorne", M, "1860", "1931", "cedar", "cedar", {"job": "Blacksmith"}),
    ("hester_t", "Hester", "Thorne", F, "1861", "1863", "cedar", "cedar", {}),
    ("amos_t", "Amos", "Thorne", M, "1863", "1920", "cedar", "millbrook", {"job": "Wheelwright"}),
    ("delia_t", "Delia", "Thorne", F, "1865", "1944", "cedar", "fairhaven", {}),
    ("wesley_t", "Wesley", "Thorne", M, "1866", "1938", "cedar", "cedar", {"job": "Farmer"}),
    ("nora_t", "Nora", "Thorne", F, "1868", "1951", "cedar", "cedar", {"job": "Schoolteacher"}),
    ("jasper_t", "Jasper", "Thorne", M, "1869", "1872", "cedar", "cedar", {}),
    ("mercy_t", "Mercy", "Thorne", F, "1871", "1959", "cedar", "harlow", {}),
    ("silas_t", "Silas", "Thorne", M, "1873", "1946", "cedar", "cedar", {"job": "Blacksmith"}),
    ("harriet_t", "Harriet", "Thorne", F, "1875", "1962", "cedar", "millbrook", {}),
    ("ben_t", "Benjamin", "Thorne", M, "1877", "November 1918", "cedar", "cedar", {}),
    ("june_t", "June", "Thorne", F, "1884", "1970", "cedar", "cedar", {}),
    ("sarah_m", "Sarah", "Mott", F, "1862", "1940", None, "cedar", {}),
    ("earl_t", "Earl", "Thorne", M, "1886", "1950", "cedar", "cedar", {"job": "Mechanic"}),
    ("effie_l", "Effie", "Lambert", F, "1878", "1960", None, "cedar", {}),
    ("clyde_t", "Clyde", "Thorne", M, "1902", "1977", "cedar", "cedar", {"job": "Machinist"}),
    ("opal_t", "Opal", "Thorne", F, "1905", "1990", "cedar", "millbrook", {}),
    ("vera_k", "Vera", "Kline", F, "1906", "1994", None, "cedar", {}),
    (
        "hope_t",
        "Hope",
        "Thorne",
        F,
        "about 1912",
        "2001",
        "cedar_church",
        "cedar",
        {
            "summary": "Found as a baby on the steps of Cedar Hollow Methodist Church in 1912 "
            "and adopted by Silas and Effie Thorne. Her birth parents are unknown.",
            "job": "Nurse",
        },
    ),
    ("dale_t", "Dale", "Thorne", M, "1932", "2009", "cedar", "cedar", {}),
    ("marlene_t", "Marlene", "Thorne", F, "1934", None, "cedar", None, {"status": UNKNOWN}),
    # --- Marchetti --------------------------------------------------------------------------
    (
        "giovanni_m",
        "Giovanni",
        "Marchetti",
        M,
        "1850",
        "1921",
        "sanlorenzo",
        "harlow",
        {"job": "Stonemason"},
    ),
    ("teresa_b", "Teresa", "Bellini", F, "1855", "1890", "sanlorenzo", "harlow", {}),
    ("pietro_m", "Pietro", "Marchetti", M, "1880", "1951", "sanlorenzo", "harlow", {}),
    ("carla_m", "Carla", "Marchetti", F, "1883", "1960", "sanlorenzo", "harlow", {}),
    ("angelo_m", "Angelo", "Marchetti", M, "1890", "1890", "harlow", "harlow", {}),
    ("anna_k", "Anna", "Kowal", F, "1868", "1944", None, "harlow", {}),
    ("luca_m", "Luca", "Marchetti", M, "1895", "1968", "harlow", "harlow", {"job": "Baker"}),
    ("sofia_m", "Sofia", "Marchetti", F, "1897", "1985", "harlow", "harlow", {}),
    ("helen_d", "Helen", "Duffy", F, "1884", "1970", None, "harlow", {}),
    ("vincent_m", "Vincent", "Marchetti", M, "1910", "1977", "harlow", "harlow", {}),
    ("marie_m", "Marie", "Marchetti", F, "1913", "2004", "harlow", "harlow", {}),
    ("lucille_r", "Lucille", "Roy", F, "1915", "2000", None, "harlow", {}),
    ("paul_m", "Paul", "Marchetti", M, "1940", "2012", "harlow", "harlow", {}),
    ("diane_s", "Diane", "Sato", F, "1944", None, None, None, {}),
    ("tom_m", "Tom", "Marchetti", M, "1968", None, "harlow", None, {}),
    # --- Lindqvist --------------------------------------------------------------------------
    (
        "anders_l",
        "Anders",
        "Lindqvist",
        M,
        "1845",
        "1919",
        "ostervik",
        "fairhaven",
        {"job": "Farmer"},
    ),
    ("karin_h", "Karin", "Holm", F, "1849", "1925", "ostervik", "fairhaven", {}),
    ("nils_l", "Nils", "Lindqvist", M, "1871", "1950", "ostervik", "fairhaven", {"job": "Farmer"}),
    ("elsa_l", "Elsa", "Lindqvist", F, "1879", "1968", "fairhaven", "fairhaven", {}),
    ("oskar_l", "Oskar", "Lindqvist", M, "1882", "October 1918", "fairhaven", "fairhaven", {}),
    ("ingrid_b", "Ingrid", "Berg", F, "1878", "1961", None, "fairhaven", {}),
    ("arvid_l", "Arvid", "Lindqvist", M, "1903", "1979", "fairhaven", "fairhaven", {}),
    ("signe_l", "Signe", "Lindqvist", F, "1906", "1999", "fairhaven", "fairhaven", {}),
    ("maj_e", "Maj", "Ek", F, "1907", "1990", None, "fairhaven", {}),
    ("karl_l", "Karl", "Lindqvist", M, "1931", "2008", "fairhaven", "fairhaven", {}),
    ("ruth_n", "Ruth", "Nyberg", F, "1934", "2016", None, "fairhaven", {}),
    ("erik_l", "Erik", "Lindqvist", M, "1958", None, "fairhaven", None, {}),
    ("asha_r", "Asha", "Rao", F, "1960", None, None, None, {}),
    # --- Delacroix-Ruiz ---------------------------------------------------------------------
    ("tomas_r", "Tomás", "Ruiz", M, "1860", "1931", "aguaclara", "aguaclara", {"job": "Rancher"}),
    ("elena_mo", "Elena", "Montoya", F, "1866", "1940", "aguaclara", "aguaclara", {}),
    ("lucia_r", "Lucía", "Ruiz", F, "1895", "1978", "aguaclara", "millbrook", {}),
    ("mateo_r", "Mateo", "Ruiz", M, "1898", "1971", "aguaclara", "aguaclara", {}),
    (
        "henri_d",
        "Henri",
        "Delacroix",
        M,
        "1890",
        "1962",
        None,
        "millbrook",
        {"job": "Railroad clerk"},
    ),
    ("rafael_r", "Rafael", "Ruiz", M, "1948", None, None, None, {}),
    ("marcus_dr", "Marcus", "Delacroix-Ruiz", M, "1978", None, "millbrook", None, {}),
    ("elena_dr", "Elena", "Delacroix-Ruiz", F, "1982", None, "millbrook", None, {}),
    ("sofia_dr", "Sofia", "Delacroix-Ruiz", F, "2011", None, "millbrook", None, {}),
    ("leo_dr", "Leo", "Delacroix-Ruiz", M, "2014", None, "millbrook", None, {}),
    # --- Brennans of Kilcarra ---------------------------------------------------------------
    ("seamus_b", "Séamus", "Brennan", M, "1844", "1911", "kilcarra", "kilcarra", {"job": "Farmer"}),
    ("nora_k", "Nora", "Kelly", F, "1848", "1920", "kilcarra", "kilcarra", {}),
    ("liam_b", "Liam", "Brennan", M, "1870", "1941", "kilcarra", "kilcarra", {}),
    ("kathleen_b", "Kathleen", "Brennan", F, "1873", "1949", "kilcarra", "boston", {}),
    ("brigid_b", "Brigid", "Brennan", F, "1876", "1876", "kilcarra", "kilcarra", {}),
    ("aoife_m", "Aoife", "Moran", F, "1874", "1950", "kilcarra", "kilcarra", {}),
    ("declan_b", "Declan", "Brennan", M, "1899", "1972", "kilcarra", "kilcarra", {}),
    ("una_b", "Úna", "Brennan", F, "1902", "1988", "kilcarra", "kilcarra", {}),
    ("thomas_q", "Thomas", "Quinn", M, "1870", "1930", None, "boston", {"job": "Docker"}),
    ("mary_q", "Mary", "Quinn", F, "1896", "1980", "boston", "boston", {}),
    ("sean_b", "Seán", "Brennan", M, "1930", "2010", "kilcarra", "kilcarra", {}),
    ("niamh_b", "Niamh", "Brennan", F, "1965", None, "kilcarra", None, {}),
    # --- Okafor and Adeyemi -----------------------------------------------------------------
    (
        "chukwudi_o",
        "Chukwudi",
        "Okafor",
        M,
        "1893",
        "1960",
        "ebereke",
        "ebereke",
        {"job": "Trader"},
    ),
    ("adaeze_o", "Adaeze", "Okafor", F, "1925", "2005", "ebereke", "ebereke", {}),
    ("emeka_o", "Emeka", "Okafor", M, "1950", None, "ebereke", None, {}),
    ("chiamaka_o", "Chiamaka", "Okafor", F, "1953", None, "ebereke", None, {}),
    ("samuel_a", "Samuel", "Adeyemi", M, "1890", "1965", None, "harlow", {"job": "Pastor"}),
    ("comfort_o", "Comfort", "Ojo", F, "1895", "1980", None, "harlow", {}),
    ("bola_a", "Bola", "Adeyemi", F, "1921", "1999", None, "harlow", {}),
    ("femi_a", "Femi", "Adeyemi", M, "1928", "2004", None, "harlow", {}),
    # --- Hale -------------------------------------------------------------------------------
    ("albert_h", "Albert", "Hale", M, "1855", "1925", "harlow", "harlow", {}),
    ("clifford_h", "Clifford", "Hale", M, "1890", "1955", "harlow", "fairhaven", {}),
    ("mabel_w", "Mabel", "Ward", F, "1893", "1970", None, "fairhaven", {}),
    ("raymond_h", "Raymond", "Hale", M, "1920", "1990", "fairhaven", "fairhaven", {}),
    ("june_p", "June", "Pierce", F, "1924", "2011", None, "fairhaven", {}),
    # --- Whitlow ----------------------------------------------------------------------------
    (
        "ezekiel_w",
        "Ezekiel",
        "Whitlow",
        M,
        "about 1810",
        "1872",
        None,
        "millbrook",
        {"job": "Farmer"},
    ),
    ("sarah_c", "Sarah", "Coombs", F, "1814", "1879", None, "millbrook", {}),
    ("abel_w", "Abel", "Whitlow", M, "1838", "July 1863", "millbrook", None, {}),
    ("phebe_w", "Phebe", "Whitlow", F, "1841", "1902", "millbrook", "millbrook", {}),
    ("nathan_w", "Nathan", "Whitlow", M, "1845", "1920", "millbrook", "millbrook", {}),
    ("louisa_g", "Louisa", "Grant", F, "1850", "1925", None, "millbrook", {}),
    ("cora_w", "Cora", "Whitlow", F, "1872", "1950", "millbrook", "millbrook", {}),
    (
        "homer_w",
        "Homer",
        "Whitlow",
        M,
        "1875",
        "1949",
        "millbrook",
        "millbrook",
        {"job": "Druggist"},
    ),
    ("marion_k", "Marion", "Kerr", F, "1912", "1999", None, "millbrook", {}),
    ("judith_w", "Judith", "Whitlow", F, "1940", None, "millbrook", None, {}),
    ("kevin_p", "Kevin", "Pruett", M, "1968", None, "millbrook", None, {}),
    # A household in the 1850 census nobody has connected to the family yet.
    ("cl_amos", "Amos", "Whitlow", M, "about 1818", "1880", None, "cedar", {}),
    ("cl_hettie", "Hettie", "Whitlow", F, "about 1822", "1890", None, "cedar", {}),
    ("cl_william", "William", "Whitlow", M, "about 1846", "1910", "cedar", "cedar", {}),
]

# father, mother, children, married, married_at, union status (None: decide), kind
FAMILIES = [
    ("jonas_t", "abigail_p", ["elias_t"], "1832", "cedar", None),
    (
        "elias_t",
        "martha_g",
        [
            "caleb_t",
            "hester_t",
            "amos_t",
            "delia_t",
            "wesley_t",
            "nora_t",
            "jasper_t",
            "mercy_t",
            "silas_t",
            "harriet_t",
            "ben_t",
            "lydia",
            "june_t",
        ],
        "1859",
        "cedar",
        None,
    ),
    ("caleb_t", "sarah_m", ["earl_t"], "1884", "cedar", None),
    ("silas_t", "effie_l", ["clyde_t", "opal_t"], "1900", "cedar", None),
    ("clyde_t", "vera_k", ["dale_t", "marlene_t"], "1930", "cedar", None),
    (
        "giovanni_m",
        "teresa_b",
        ["rose", "pietro_m", "carla_m", "angelo_m"],
        "1876",
        "sanlorenzo",
        None,
    ),
    ("giovanni_m", "anna_k", ["luca_m", "sofia_m"], "1893", "harlow", None),
    ("pietro_m", "helen_d", ["vincent_m", "marie_m"], "1906", "harlow", None),
    ("vincent_m", "lucille_r", ["paul_m"], "1938", "harlow", None),
    ("paul_m", "diane_s", ["tom_m"], "1966", "harlow", None),
    ("anders_l", "karin_h", ["nils_l", "clara", "elsa_l", "oskar_l"], "1870", "ostervik", None),
    ("nils_l", "ingrid_b", ["arvid_l", "signe_l"], "1901", "fairhaven", None),
    ("arvid_l", "maj_e", ["karl_l"], "1929", "fairhaven", None),
    ("karl_l", "ruth_n", ["erik_l"], "1955", "fairhaven", None),
    ("erik_l", "asha_r", ["priya"], "1978", "fairhaven", None),
    ("tomas_r", "elena_mo", ["lucia_r", "mateo_r"], "1890", "aguaclara", None),
    ("henri_d", "lucia_r", ["frank"], "1919", "aguaclara", None),
    ("rafael_r", "anne", ["marcus_dr", "elena_dr"], "1976", "millbrook", UnionStatus.DIVORCED),
    ("seamus_b", "nora_k", ["liam_b", "kathleen_b", "brigid_b"], "1867", "kilcarra", None),
    ("liam_b", "aoife_m", ["declan_b", "una_b"], "1897", "kilcarra", None),
    ("thomas_q", "kathleen_b", ["mary_q"], "1894", "boston", None),
    ("samuel_a", "comfort_o", ["ruth_a", "bola_a", "femi_a"], "1919", None, None),
    ("albert_h", None, ["clifford_h"], None, None, None),
    ("clifford_h", "mabel_w", ["raymond_h"], "1916", "harlow", None),
    ("raymond_h", "june_p", ["thomas_h"], "1946", "fairhaven", None),
    (
        "ezekiel_w",
        "sarah_c",
        ["abel_w", "phebe_w", "nathan_w", "josiah"],
        "1835",
        "millbrook",
        None,
    ),
    ("nathan_w", "louisa_g", ["cora_w", "homer_w"], "1870", "millbrook", None),
    ("walter", "marion_k", ["judith_w"], "1937", "millbrook", None),
    ("cl_amos", "cl_hettie", ["cl_william"], None, None, None),
]

SINGLE_PARENT_LINKS = [
    ("seamus_b", "owen_b"),  # Séamus is Owen and Mary's eldest, who stayed in Kilcarra
    ("seamus_b", "mary_d"),
    ("chukwudi_o", "isaac"),  # Joseph's brother
    ("albert_h", "john_hale_b"),
    ("sean_b", "declan_b"),
    ("niamh_b", "sean_b"),
    ("adaeze_o", "chukwudi_o"),
    ("emeka_o", "adaeze_o"),
    ("chiamaka_o", "adaeze_o"),
    ("kevin_p", "judith_w"),
    ("sofia_dr", "marcus_dr"),
    ("leo_dr", "marcus_dr"),
]


def _name(b: Builder, key: str) -> str:
    """Display names are filled in by refresh_all() after seeding, so read the name record."""
    n = b.people[key].names.filter(is_preferred=True).first()
    return " ".join(x for x in (n.given, n.surname) if x) if n else key


def _year(text: str | None) -> int | None:
    digits = [w for w in (text or "").replace(",", " ").split() if w.isdigit() and len(w) == 4]
    return int(digits[-1]) if digits else None


def _status(born, died, extra):
    if "status" in extra:
        return extra["status"]
    if died:
        return DECEASED
    return LIVING if (_year(born) or 0) >= 1935 else UNKNOWN


def build_people(b: Builder) -> list[str]:
    for key, name, full in PLACES:
        b.place(key, name, full)
    added = []
    for key, given, surname, sex, born, died, born_at, died_at, extra in PEOPLE:
        b.person(
            key,
            given,
            surname,
            sex,
            _status(born, died, extra),
            born=born,
            born_at=born_at,
            died=died,
            died_at=died_at,
            summary=extra.get("summary", ""),
        )
        if job := extra.get("job"):
            b.fact(f"{key}.job", key, FactType.OCCUPATION, value=job, preferred=True)
        added.append(key)
    return added


def build_families(b: Builder) -> list[str]:
    unions = []
    for father, mother, children, married, married_at, status in FAMILIES:
        if father and mother:
            ukey = f"u_{father}_{mother}"
            if status is None:
                both_gone = all(b.people[k].living_status == DECEASED for k in (father, mother))
                status = UnionStatus.WIDOWED if both_gone else UnionStatus.ONGOING
            b.union(
                ukey,
                father,
                mother,
                status=status,
                married=married,
                married_at=married_at,
                ended="1983" if status == UnionStatus.DIVORCED else None,
            )
            unions.append(ukey)
        for child in children:
            for parent in (father, mother):
                if parent:
                    b.parent(parent, child)
    for child, parent in SINGLE_PARENT_LINKS:
        if parent:
            b.parent(parent, child)
    # The foundling: adopted by Silas and Effie; birth parents unknown.
    for parent in ("silas_t", "effie_l"):
        b.parent(parent, "hope_t", kind=ParentKind.ADOPTIVE, confidence=Confidence.VERIFIED)
    b.fact(
        "hope_t.adoption",
        "hope_t",
        FactType.ADOPTION,
        "1913",
        "cedar",
        description="Adopted by Silas and Effie Thorne after being left at the church.",
        preferred=True,
        confidence=Confidence.VERIFIED,
    )
    b.fact(
        "abel_w.military",
        "abel_w",
        FactType.MILITARY,
        "1862",
        value="Private, 82nd Ohio Volunteer Infantry (fictional regiment record)",
        description="Killed in July 1863; buried in the field.",
    )
    for key, date, place in (
        ("anders_l", "1872", "fairhaven"),
        ("giovanni_m", "1886", "harlow"),
        ("kathleen_b", "1891", "boston"),
    ):
        b.fact(f"{key}.immigration", key, FactType.IMMIGRATION, date, place, preferred=True)
    return unions


# --- sources -------------------------------------------------------------------------------
REPOSITORIES = [
    ("ashford_court", "Ashford County Courthouse (fictional)", "Millbrook, Ohio"),
    ("kilcarra_parish", "St. Brigid's Parish, Kilcarra (fictional)", "County Wexmoor, Ireland"),
    ("harlow_library", "Lake Harlow Public Library (fictional)", "Lake Harlow, Illinois"),
    ("fairhaven_hs", "Fairhaven Historical Society (fictional)", "Fairhaven, Michigan"),
    ("ostervik_parish", "Östervik parish archive (fictional)", "Värmland, Sweden"),
    ("family_papers", "Family papers held by relatives", ""),
]

NEWSPAPERS = {
    "millbrook": "Ashford County Gazette",
    "cedar": "Ashford County Gazette",
    "harlow": "Lake Harlow Herald",
    "fairhaven": "Fairhaven Courier",
    "boston": "Boston Evening Ledger",
    "aguaclara": "Rio Arriba Sentinel",
}


def _birth_source(b: Builder, key: str, place: str | None, year: int):
    if place in ("kilcarra",):
        return ("Baptismal register, St. Brigid's, Kilcarra", SourceType.OTHER, "kilcarra_parish")
    if place == "ostervik":
        return ("Östervik parish book of births", SourceType.BIRTH_RECORD, "ostervik_parish")
    if place == "sanlorenzo":
        return ("Atti di nascita, San Lorenzo in Valle", SourceType.BIRTH_RECORD, None)
    if place == "cedar_church":
        return ("Cedar Hollow Methodist Church minutes", SourceType.OTHER, None)
    if year < 1867:
        return (
            "Whitlow and Thorne Family Bible, birth page",
            SourceType.FAMILY_BIBLE,
            "family_papers",
        )
    county = {
        "harlow": "Lake Harlow",
        "fairhaven": "Fairhaven",
        "boston": "Suffolk County",
        "aguaclara": "Rio Arriba County",
    }.get(place or "", "Ashford County")
    return (f"{county} birth register", SourceType.BIRTH_RECORD, "ashford_court")


def build_sources(b: Builder, people: list[str], unions: list[str]) -> int:
    for key, name, location in REPOSITORIES:
        b.repository(key, name, location)
    count = 0
    entry = 100
    for key in people:
        birth = b.facts.get(f"{key}.birth")
        if birth is not None and birth.date_sort_lo:
            year = birth.date_sort_lo.year
            place_key = next((k for k, p in b.places.items() if p == birth.place), None)
            title, kind, repo = _birth_source(b, key, place_key, year)
            entry += 7
            skey = f"src.{key}.birth"
            b.source(
                skey,
                f"{title}, {year}, entry {entry} — {_name(b, key)} (fictional)",
                kind,
                date=str(year),
                repo=repo,
                identifier=f"{year}-{entry}",
            )
            b.cite(skey, fact=f"{key}.birth", detail=f"Entry {entry}")
            count += 1
        death = b.facts.get(f"{key}.death")
        if death is not None and death.date_sort_hi:
            year = death.date_sort_hi.year
            place_key = next((k for k, p in b.places.items() if p == death.place), None)
            paper = NEWSPAPERS.get(place_key or "")
            if paper and year >= 1890:
                skey = f"src.{key}.obit"
                b.source(
                    skey,
                    f"Obituary of {_name(b, key)}, {paper}, {year} (fictional)",
                    SourceType.OBITUARY,
                    date=str(year),
                    repo="harlow_library" if place_key == "harlow" else None,
                    transcription=f"{_name(b, key)} died at home in {death.place.name}. "
                    "Services were held at the family's church. (Fictional demonstration text.)",
                )
            else:
                skey = f"src.{key}.burial"
                b.source(
                    skey,
                    f"Cemetery record for {_name(b, key)}, {year} (fictional)",
                    SourceType.CEMETERY,
                    date=str(year),
                )
            b.cite(skey, fact=f"{key}.death")
            count += 1
    for ukey in unions:
        if f"{ukey}.marriage" in b.facts:
            fact = b.facts[f"{ukey}.marriage"]
            year = fact.date_sort_lo.year if fact.date_sort_lo else ""
            union = b.unions[ukey]
            a = next(k for k, v in b.people.items() if v.pk == union.partner_a_id)
            c = next(k for k, v in b.people.items() if v.pk == union.partner_b_id)
            skey = f"src.{ukey}"
            b.source(
                skey,
                f"Marriage record of {_name(b, a)} and {_name(b, c)}, {year} (fictional)",
                SourceType.MARRIAGE_RECORD,
                date=str(year),
                repo="ashford_court",
            )
            b.cite(skey, union=ukey)
            count += 1
    # Census households (one record supports every child's birth year in it).
    for skey, title, year, _head, members in (
        (
            "census.1850.amos",
            "1850 U.S. Census, Cedar Hollow — household of Amos Whitlow",
            "1850",
            "cl_amos",
            ["cl_amos", "cl_hettie", "cl_william"],
        ),
        (
            "census.1880.elias",
            "1880 U.S. Census, Cedar Hollow — household of Elias Thorne",
            "1880",
            "elias_t",
            [
                "caleb_t",
                "amos_t",
                "delia_t",
                "wesley_t",
                "nora_t",
                "mercy_t",
                "silas_t",
                "harriet_t",
                "ben_t",
                "lydia",
            ],
        ),
        (
            "census.1900.giovanni",
            "1900 U.S. Census, Lake Harlow — household of Giovanni Marchetti",
            "1900",
            "giovanni_m",
            ["pietro_m", "carla_m", "luca_m", "sofia_m"],
        ),
        (
            "census.1880.anders",
            "1880 U.S. Census, Fairhaven — household of Anders Lindqvist",
            "1880",
            "anders_l",
            ["nils_l", "clara", "elsa_l"],
        ),
    ):
        b.source(f"{skey}", f"{title} (fictional)", SourceType.CENSUS, date=year)
        for member in members:
            if f"{member}.birth" in b.facts:
                b.cite(skey, fact=f"{member}.birth", detail="Age given; birth year approximate")
        count += 1
    return count


def build(b: Builder) -> None:
    people = build_people(b)
    unions = build_families(b)
    build_sources(b, people, unions)
