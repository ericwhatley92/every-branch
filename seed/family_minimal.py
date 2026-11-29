"""The "minimal" fictional family: about 45 people across Whitlow, Brennan, Hale and Okafor lines.

EVERY PERSON, PLACE AND RECORD HERE IS INVENTED. Places such as Millbrook, Cedar Hollow,
Ashford County, Kilcarra (County Wexmoor), Lake Harlow and Ebereke do not exist.

Deliberate edge cases (SPEC §40), with where to find them:
  * Pedigree collapse / multiple paths: George Whitlow married his second cousin Margaret Brennan;
    their descendants reach Owen Brennan & Mary Doyle by two routes.
  * Multiple marriages, half-siblings, step-parents: Samuel Whitlow
    (Clara Lindqvist, then Lydia Thorne).
  * Divorce, former spouse, blended family, adoption: Harold Whitlow (Betty Hale, then Ellen Marsh;
    adopted son Daniel, whose adoption record is restricted).
  * Conflicting birth dates: Margaret Brennan (1901 census vs 1903 headstone).
  * Unverified parent-child: Isaac Okafor → Joseph Okafor.
  * Unknown parents: Esther (surname unknown); Daniel's birth parents.
  * Identical names: two John Hales; the second is a disconnected research record.
  * Potential duplicate: "Maggie Brennan" (a separate, unlinked record).
  * Maiden, married, alternate names and nicknames: Hannah, Margaret, Dorothy, Grace.
  * Living adults, living children (Lily, Owen, Mia), unknown living status (Edward, Ida).
  * Approximate dates: about, before, after, between.
  * A spouse's own ancestral branch: Grace Okafor's family.
  * Large family: Josiah & Hannah's six children.
"""

from everybranch.genealogy.models import (
    Branch,
    Circle,
    CircleMembership,
    Confidence,
    FactType,
    LivingStatus,
    NameType,
    ParentKind,
    Sex,
    UnionStatus,
    Visibility,
)

from .builder import Builder

F, M = Sex.FEMALE, Sex.MALE
LIVING, DECEASED, UNKNOWN = LivingStatus.LIVING, LivingStatus.DECEASED, LivingStatus.UNKNOWN
V, P, U, D = Confidence.VERIFIED, Confidence.PROBABLE, Confidence.UNVERIFIED, Confidence.DISPUTED


def build() -> Builder:
    b = Builder()

    # --- Places -------------------------------------------------------------------------
    b.place("millbrook", "Millbrook", "Millbrook, Ashford County, Ohio, USA")
    b.place("cedar", "Cedar Hollow", "Cedar Hollow, Ashford County, Ohio, USA")
    b.place("kilcarra", "Kilcarra", "Kilcarra, County Wexmoor, Ireland")
    b.place("harlow", "Lake Harlow", "Lake Harlow, Illinois, USA")
    b.place("ebereke", "Ebereke", "Ebereke, Nigeria")
    b.place("fairhaven", "Fairhaven", "Fairhaven, Michigan, USA")
    b.place(
        "ashford_hill",
        "Ashford Hill Cemetery",
        "Ashford Hill Cemetery, Millbrook, Ashford County, Ohio, USA",
    )
    b.place("france", "France", "Meuse, France")

    # --- Generation 1: the Brennans of Kilcarra -----------------------------------------
    b.person(
        "owen_b",
        "Owen",
        "Brennan",
        M,
        born="abt 1815",
        born_at="kilcarra",
        died="1870",
        died_at="kilcarra",
    )
    b.person(
        "mary_d",
        "Mary",
        "Doyle",
        F,
        born="abt 1820",
        born_at="kilcarra",
        died="1880",
        names=[(NameType.MARRIED, "Mary", "Brennan")],
    )
    b.union(
        "u_owen_mary",
        "owen_b",
        "mary_d",
        status=UnionStatus.WIDOWED,
        married="1843",
        married_at="kilcarra",
    )

    b.person(
        "josiah",
        "Josiah",
        "Whitlow",
        M,
        born="12 March 1848",
        born_at="millbrook",
        died="1911",
        died_at="millbrook",
        birth_confidence=V,
        summary="Farmer and lay preacher who built the stone house on Ridge Road.",
        biography="Josiah farmed eighty acres outside Millbrook for most of his life. "
        "Family stories remember his fiddle playing and his insistence that "
        "every child learn to read before planting season.",
    )
    b.fact(
        "josiah.burial",
        "josiah",
        FactType.BURIAL,
        "1911",
        "ashford_hill",
        details={"cemetery": "Ashford Hill Cemetery", "section": "B", "plot": "14"},
        preferred=True,
        confidence=V,
    )
    b.fact(
        "josiah.occ",
        "josiah",
        FactType.OCCUPATION,
        "1880",
        "millbrook",
        value="Farmer",
        confidence=V,
    )
    b.person(
        "hannah",
        "Hannah",
        "Brennan",
        F,
        born="abt 1852",
        born_at="kilcarra",
        died="January 1920",
        died_at="millbrook",
        names=[(NameType.MARRIED, "Hannah", "Whitlow"), (NameType.NICKNAME, "Nan", "")],
        summary="Came from Kilcarra as a girl; remembered for her soda bread.",
    )
    b.fact("hannah.immig", "hannah", FactType.IMMIGRATION, "1866", "millbrook")
    b.person(
        "patrick",
        "Patrick",
        "Brennan",
        M,
        born="1846",
        born_at="kilcarra",
        died="1902",
        died_at="cedar",
    )
    b.fact("patrick.immig", "patrick", FactType.IMMIGRATION, "1868", "cedar", confidence=V)
    b.parents("hannah", "owen_b", "mary_d")
    b.parents("patrick", "owen_b", "mary_d")
    b.union(
        "u_josiah_hannah",
        "josiah",
        "hannah",
        status=UnionStatus.WIDOWED,
        married="June 1873",
        married_at="millbrook",
        confidence=V,
    )

    # Two different men named John Hale. The first is Bridget's (probable) father.
    b.person("john_hale_a", "John", "Hale", M, born="bef 1825", died="1880", died_at="cedar")
    b.person(
        "john_hale_b",
        "John",
        "Hale",
        M,
        born="1824",
        born_at="harlow",
        died="1890",
        died_at="harlow",
        summary="A different John Hale, of Lake Harlow. Recorded while researching "
        "Bridget Hale's family; no known connection.",
    )
    b.person(
        "bridget",
        "Bridget",
        "Hale",
        F,
        born="bet 1849 and 1851",
        died="1899",
        died_at="cedar",
        names=[(NameType.MARRIED, "Bridget", "Brennan")],
    )
    b.parent("john_hale_a", "bridget", confidence=P)
    b.union(
        "u_patrick_bridget",
        "patrick",
        "bridget",
        status=UnionStatus.WIDOWED,
        married="1872",
        married_at="cedar",
    )

    # --- Generation 2 ---------------------------------------------------------------------
    kids = [
        ("samuel", "Samuel", M, "4 July 1874", "1944"),
        ("ada", "Ada", F, "1876", "1950"),
        ("thomas_w", "Thomas", M, "1878", "1879"),
        ("martha", "Martha", F, "1880", "1962"),
        ("eli", "Eli", M, "1883", "October 1918"),
        ("ruth_w", "Ruth", F, "1886", "1970"),
    ]
    for key, given, sex, born, died in kids:
        b.person(
            key,
            given,
            "Whitlow",
            sex,
            born=born,
            born_at="millbrook",
            died=died,
            died_at="france" if key == "eli" else "millbrook",
        )
        b.parents(key, "josiah", "hannah")
    b.fact(
        "eli.military",
        "eli",
        FactType.MILITARY,
        "bet 1917 and 1918",
        "france",
        value="U.S. Army, 83rd Infantry (fictional unit)",
        confidence=V,
    )
    b.fact(
        "samuel.occ",
        "samuel",
        FactType.OCCUPATION,
        "1910",
        "millbrook",
        value="Blacksmith and wheelwright",
        confidence=V,
    )

    b.person(
        "michael",
        "Michael",
        "Brennan",
        M,
        born="1875",
        born_at="cedar",
        died="1940",
        died_at="cedar",
    )
    b.parents("michael", "patrick", "bridget")

    # --- Generation 3 ---------------------------------------------------------------------
    b.person(
        "clara",
        "Clara",
        "Lindqvist",
        F,
        born="1876",
        died="March 1905",
        died_at="millbrook",
        names=[(NameType.MARRIED, "Clara", "Whitlow")],
    )
    b.person(
        "lydia",
        "Lydia",
        "Thorne",
        F,
        born="1880",
        died="1958",
        died_at="millbrook",
        names=[(NameType.MARRIED, "Lydia", "Whitlow")],
    )
    b.union("u_samuel_clara", "samuel", "clara", status=UnionStatus.WIDOWED, married="1898")
    b.union("u_samuel_lydia", "samuel", "lydia", status=UnionStatus.WIDOWED, married="1906")
    b.person(
        "george",
        "George",
        "Whitlow",
        M,
        born="2 Feb 1899",
        born_at="millbrook",
        died="1965",
        died_at="millbrook",
    )
    b.person("edith", "Edith", "Whitlow", F, born="1902", born_at="millbrook", died="1988")
    b.parents("george", "samuel", "clara")
    b.parents("edith", "samuel", "clara")
    b.person("walter", "Walter", "Whitlow", M, born="1908", born_at="millbrook", died="1990")
    b.person(
        "ida",
        "Ida",
        "Whitlow",
        F,
        UNKNOWN,
        born="abt 1910",
        born_at="millbrook",
        summary="Appears as a child in the 1910s; what became of her is a family mystery.",
    )
    b.parents("walter", "samuel", "lydia")
    b.parents("ida", "samuel", "lydia")

    b.person(
        "rose",
        "Rose",
        "Marchetti",
        F,
        born="1878",
        died="1955",
        died_at="cedar",
        names=[(NameType.MARRIED, "Rose", "Brennan")],
    )
    b.union("u_michael_rose", "michael", "rose", status=UnionStatus.WIDOWED, married="1899")
    # Margaret: two birth claims that disagree.
    b.person(
        "margaret",
        "Margaret",
        "Brennan",
        F,
        born_at=None,
        died="1979",
        died_at="millbrook",
        names=[(NameType.MARRIED, "Margaret", "Whitlow"), (NameType.NICKNAME, "Maggie", "")],
        summary="Ran the Millbrook post office for thirty years.",
    )
    b.fact(
        "margaret.birth_census",
        "margaret",
        FactType.BIRTH,
        "1901",
        "cedar",
        preferred=True,
        confidence=D,
    )
    b.fact("margaret.birth_stone", "margaret", FactType.BIRTH, "14 May 1903", "cedar", confidence=D)
    b.parents("margaret", "michael", "rose")
    # A possible duplicate created separately by another researcher.
    b.person(
        "maggie_dup",
        "Maggie",
        "Brennan",
        F,
        UNKNOWN,
        born="abt 1901",
        born_at="cedar",
        summary="Possibly the same person as Margaret (Brennan) Whitlow — needs review.",
    )

    # George married his second cousin Margaret: pedigree collapse below this point.
    b.union(
        "u_george_margaret",
        "george",
        "margaret",
        status=UnionStatus.WIDOWED,
        married="10 June 1922",
        married_at="cedar",
        confidence=V,
    )

    # --- Generation 4 ---------------------------------------------------------------------
    b.person(
        "harold",
        "Harold",
        "Whitlow",
        M,
        born="1923",
        born_at="millbrook",
        died="2001",
        died_at="fairhaven",
    )
    b.person(
        "dorothy",
        "Dorothy",
        "Whitlow",
        F,
        born="1926",
        born_at="millbrook",
        died="2019",
        died_at="fairhaven",
        names=[(NameType.MARRIED, "Dorothy", "Delacroix"), (NameType.NICKNAME, "Dot", "")],
        summary="The family's keeper of stories; her 1998 recollections fill many gaps.",
    )
    b.parents("harold", "george", "margaret")
    b.parents("dorothy", "george", "margaret")
    b.person(
        "edward",
        "Edward",
        "Whitlow",
        M,
        UNKNOWN,
        born="1942",
        summary="Walter's son. The family lost touch with him in the 1970s.",
    )
    b.parent("walter", "edward")

    # --- Generation 5: a divorce, a remarriage and an adoption ---------------------------
    b.person("betty", "Betty", "Hale", F, born="1925", died="2015", died_at="fairhaven")
    b.person(
        "ellen",
        "Ellen",
        "Marsh",
        F,
        born="1930",
        died="2010",
        died_at="fairhaven",
        names=[(NameType.MARRIED, "Ellen", "Whitlow")],
    )
    b.union(
        "u_harold_betty",
        "harold",
        "betty",
        status=UnionStatus.DIVORCED,
        married="1946",
        ended="1960",
    )
    b.union("u_harold_ellen", "harold", "ellen", status=UnionStatus.WIDOWED, married="1961")
    b.person("robert", "Robert", "Whitlow", M, LIVING, born="1948", born_at="fairhaven")
    b.person(
        "linda",
        "Linda",
        "Whitlow",
        F,
        LIVING,
        born="1951",
        born_at="fairhaven",
        names=[(NameType.MARRIED, "Linda", "Hale")],
    )
    b.parents("robert", "harold", "betty")
    b.parents("linda", "harold", "betty")
    b.person("daniel", "Daniel", "Whitlow", M, LIVING, born="1962")
    b.parents("daniel", "harold", "ellen", kind=ParentKind.ADOPTIVE, confidence=V)
    b.fact(
        "daniel.adoption",
        "daniel",
        FactType.ADOPTION,
        "1963",
        "fairhaven",
        preferred=True,
        confidence=V,
        visibility=Visibility.RESTRICTED,
        description="Adopted as an infant. Birth parents not recorded.",
    )
    b.person("frank", "Frank", "Delacroix", M, born="1924", died="1999")
    b.union("u_dorothy_frank", "dorothy", "frank", status=UnionStatus.WIDOWED, married="1949")
    b.person("anne", "Anne", "Delacroix", F, born="1950", died="2022", died_at="fairhaven")
    b.parents("anne", "dorothy", "frank")

    # --- The Okafor family (Grace's ancestral branch) ------------------------------------
    b.person(
        "isaac",
        "Isaac",
        "Okafor",
        M,
        born="abt 1860",
        born_at="ebereke",
        died="aft 1920",
        died_at="ebereke",
    )
    b.person(
        "joseph",
        "Joseph",
        "Okafor",
        M,
        born="1890",
        born_at="ebereke",
        died="1960",
        died_at="harlow",
    )
    b.fact("joseph.immig", "joseph", FactType.IMMIGRATION, "1921", "harlow", confidence=V)
    isaac_link = b.parent(
        "isaac",
        "joseph",
        confidence=U,
        notes="Named as father only in a 1922 letter and an online tree.",
    )
    b.person(
        "esther",
        "Esther",
        "",
        F,
        born="abt 1895",
        died="1970",
        died_at="harlow",
        names=[(NameType.MARRIED, "Esther", "Okafor")],
        summary="Her maiden name is not known.",
    )
    b.union("u_joseph_esther", "joseph", "esther", status=UnionStatus.WIDOWED, married="1919")
    b.person("samuel_o", "Samuel", "Okafor", M, born="1920", died="1995", died_at="harlow")
    b.parents("samuel_o", "joseph", "esther")
    b.person(
        "ruth_a",
        "Ruth",
        "Adeyemi",
        F,
        born="bet 1923 and 1925",
        died="2011",
        died_at="harlow",
        names=[(NameType.MARRIED, "Ruth", "Okafor")],
    )
    b.union("u_samuel_ruth", "samuel_o", "ruth_a", status=UnionStatus.WIDOWED, married="1949")
    b.person(
        "grace",
        "Grace",
        "Okafor",
        F,
        LIVING,
        born="1952",
        born_at="harlow",
        names=[(NameType.MARRIED, "Grace", "Whitlow")],
    )
    b.person("jordan", "Jordan", "Okafor", F, LIVING, born="1955", born_at="harlow")
    b.parents("grace", "samuel_o", "ruth_a")
    b.parents("jordan", "samuel_o", "ruth_a")
    b.person("ngozi", "Ngozi", "Okafor", F, LIVING, born="1983", born_at="harlow")
    b.parent("jordan", "ngozi")

    # --- Generation 6 & 7: living relatives ----------------------------------------------
    b.union("u_robert_grace", "robert", "grace", married="1976", married_at="harlow")
    b.person("thomas_h", "Thomas", "Hale", M, LIVING, born="1949")
    b.union(
        "u_linda_thomas",
        "linda",
        "thomas_h",
        status=UnionStatus.DIVORCED,
        married="1972",
        ended="1980",
    )
    b.person("casey", "Casey", "Hale", F, LIVING, born="1975", born_at="fairhaven")
    b.parents("casey", "linda", "thomas_h")
    b.person("rowan", "Rowan", "Whitlow", M, LIVING, born="1978", born_at="harlow")
    b.parents("rowan", "robert", "grace")
    b.person("priya", "Priya", "Lindqvist", F, LIVING, born="1980")
    b.union("u_rowan_priya", "rowan", "priya", married="2010")
    b.person("lily", "Lily", "Whitlow", F, LIVING, born="2015")
    b.person("owen_w", "Owen", "Whitlow", M, LIVING, born="2018")
    b.parents("lily", "rowan", "priya")
    b.parents("owen_w", "rowan", "priya")
    b.person("mia", "Mia", "Hale", F, LIVING, born="2012")
    b.parent("casey", "mia")

    # --- Sources & evidence (all fictional) ----------------------------------------------
    b.repository("courthouse", "Ashford County Courthouse (fictional)", "Millbrook, Ohio")
    b.repository("society", "Ashford County Historical Society (fictional)", "Millbrook, Ohio")
    b.source(
        "bible",
        "Whitlow Family Bible",
        "family_bible",
        date="the 1870s",
        notes="Kept by Dorothy (Whitlow) Delacroix's family. Entries in several hands.",
        transcription="Josiah Whitlow born March 12th 1848. Married Hannah Brennan June 1873. "
        "Samuel born July 4th 1874 ...",
    )
    b.source(
        "census1880",
        "1880 U.S. Census, Millbrook, Ashford County (fictional)",
        "census",
        date="1880",
        identifier="ED 14, sheet 3, line 22",
        repo="society",
        transcription="Whitlow, Josiah, 32, farmer; Hannah, wife, 28, b. Ireland; "
        "Samuel, son, 5; Ada, dau, 4; Thomas, son, 2.",
    )
    b.source(
        "census1910",
        "1910 U.S. Census, Cedar Hollow, Ashford County (fictional)",
        "census",
        date="1910",
        identifier="ED 22, sheet 7",
        repo="society",
        transcription="Brennan, Michael, 35; Rose, wife, 31; Margaret, dau, 9.",
    )
    b.source(
        "headstone",
        "Headstone of Margaret Whitlow, Ashford Hill Cemetery",
        "headstone",
        date="1979",
        transcription="MARGARET B. WHITLOW / MAY 14 1903 – 1979 / BELOVED MOTHER",
    )
    b.source(
        "marriage1922",
        "Marriage register entry: George Whitlow & Margaret Brennan",
        "marriage_record",
        date="10 June 1922",
        repo="courthouse",
        identifier="Vol. 9, p. 112",
    )
    b.source(
        "obit_samuel",
        "Obituary of Samuel Whitlow, Ashford County Gazette",
        "obituary",
        derivation="authored",
        date="1944",
        author="Ashford County Gazette (fictional)",
    )
    b.source(
        "eli_card",
        "War Department casualty card for Eli Whitlow",
        "military",
        date="1918",
        identifier="Card 44-1187",
    )
    b.source(
        "adoption",
        "Adoption decree for Daniel Whitlow",
        "court",
        date="1963",
        repo="courthouse",
        visibility=Visibility.RESTRICTED,
        notes="Sealed record. Copy held by the family; not for general viewing.",
    )
    b.source(
        "dorothy_1998",
        "Recollections of Dorothy Delacroix, recorded 1998",
        "oral_history",
        derivation="testimony",
        date="1998",
        author="Dorothy (Whitlow) Delacroix",
        notes="Recorded by her granddaughter on a cassette tape; transcribed 2024.",
    )
    b.source(
        "joseph_letter",
        "Letter from Joseph Okafor to his brother",
        "letter",
        date="1922",
        transcription="... our father Isaac would be proud to see the lake ...",
    )
    b.source(
        "online_tree",
        "Online family tree compiled by a distant cousin",
        "online_tree",
        derivation="authored",
        date="2019",
    )
    b.source(
        "caledonia",
        "Passenger list, SS Caledonia, arriving 1868 (fictional)",
        "other",
        derivation="derivative",
        date="1868",
    )
    b.source(
        "interments",
        "Ashford Hill Cemetery interment register",
        "cemetery",
        repo="society",
        identifier="Section B",
    )

    b.cite("bible", fact="josiah.birth", detail="Births page, first entry")
    b.cite("bible", union="u_josiah_hannah", detail="Marriages page")
    b.cite("bible", fact="samuel.birth", detail="Births page")
    b.cite("census1880", fact="hannah.birth", detail="Age 28 in 1880 → born about 1852")
    b.cite("census1880", fact="josiah.occ")
    b.cite(
        "census1910", fact="margaret.birth_census", detail="Age 9 in April 1910 → born 1900–1901"
    )
    b.cite("headstone", fact="margaret.birth_stone", detail="Carved date: May 14 1903")
    b.cite(
        "headstone",
        fact="margaret.birth_census",
        stance="contradicts",
        note="The headstone gives 1903. Headstones were often carved years later.",
    )
    b.cite("marriage1922", fact="u_george_margaret.marriage")
    b.cite("obit_samuel", fact="samuel.death")
    b.cite("obit_samuel", fact="samuel.occ")
    b.cite("eli_card", fact="eli.death")
    b.cite("eli_card", fact="eli.military")
    b.cite("adoption", fact="daniel.adoption")
    b.cite(
        "dorothy_1998",
        fact="hannah.immig",
        note="“Nan came over from Kilcarra with her brother Patrick's money.”",
    )
    b.cite(
        "dorothy_1998",
        union="u_george_margaret",
        stance="mentions",
        note="Says her parents were “cousins twice removed, or some such”.",
    )
    b.cite("joseph_letter", link=isaac_link, stance="mentions")
    b.cite("online_tree", link=isaac_link, note="No sources given in the online tree.")
    b.cite("caledonia", fact="patrick.immig")
    b.cite("interments", fact="josiah.burial")
    return b


def build_circles_and_branches(b: Builder, users: dict) -> None:
    whitlow = Circle.objects.create(
        name="Whitlow & Brennan family",
        slug="whitlow-brennan",
        description="Descendants of Owen Brennan and Mary Doyle, and their partners.",
    )
    whitlow.anchors.set([b.people["owen_b"], b.people["mary_d"]])
    okafor = Circle.objects.create(
        name="Okafor family",
        slug="okafor",
        description="Descendants of Joseph and Esther Okafor, and their partners.",
    )
    okafor.anchors.set([b.people["joseph"], b.people["esther"]])

    memberships = [
        (whitlow, "admin@example.test", True),
        (whitlow, "historian@example.test", False),
        (whitlow, "editor@example.test", False),
        (whitlow, "contributor@example.test", False),
        (whitlow, "relative@example.test", False),
        (okafor, "adminonly@example.test", True),
        (okafor, "cousin@example.test", False),
    ]
    for circle, email, steward in memberships:
        if email in users:
            CircleMembership.objects.create(circle=circle, user=users[email], is_steward=steward)

    Branch.objects.create(
        name="The Whitlows of Ashford County",
        slug="whitlows-of-ashford",
        definition=Branch.Definition.DESCENDANTS,
        anchor=b.people["josiah"],
        description="Josiah Whitlow, Hannah Brennan and everyone who came after them.",
        history="Josiah's farm on Ridge Road stayed in the family until 1958.",
    )
    Branch.objects.create(
        name="The Brennans of Kilcarra",
        slug="brennans-of-kilcarra",
        definition=Branch.Definition.DESCENDANTS,
        anchor=b.people["owen_b"],
        description="Owen and Mary Brennan's descendants, on both sides of the Atlantic.",
    )
    Branch.objects.create(
        name="The Okafor family",
        slug="okafor-family",
        definition=Branch.Definition.DESCENDANTS,
        anchor=b.people["joseph"],
        description="Joseph Okafor came to Lake Harlow in 1921; Grace (Okafor) Whitlow is his "
        "granddaughter.",
    )
    curated = Branch.objects.create(
        name="Resting at Ashford Hill",
        slug="ashford-hill",
        definition=Branch.Definition.CURATED,
        description="Relatives buried at Ashford Hill Cemetery.",
    )
    curated.curated_people.set([b.people[k] for k in ("josiah", "hannah", "samuel", "margaret")])
