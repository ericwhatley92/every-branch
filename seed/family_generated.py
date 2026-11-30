"""Procedurally generated, entirely fictional relatives for the ``large`` and ``stress`` datasets.

They hang off Owen Brennan and Mary Doyle (from the minimal dataset), so they fall inside the
Whitlow & Brennan circle and exercise the same privacy rules as the hand-written family:
historical people, living adults, and minors. Names are drawn from small invented pools and the
output is deterministic for a given size, so performance numbers are comparable between runs.
"""

import random

from everybranch.genealogy.models import LivingStatus, Sex

from .builder import Builder

GIVEN = {
    Sex.FEMALE: [
        "Ada",
        "Bea",
        "Cora",
        "Della",
        "Edie",
        "Faye",
        "Greta",
        "Hazel",
        "Iris",
        "June",
        "Kit",
        "Lena",
        "Mae",
        "Nell",
        "Opal",
        "Pearl",
        "Ruby",
        "Sadie",
        "Tess",
        "Vera",
    ],
    Sex.MALE: [
        "Abel",
        "Bram",
        "Cyrus",
        "Dell",
        "Ezra",
        "Finn",
        "Gideon",
        "Hollis",
        "Ira",
        "Jonah",
        "Knox",
        "Linus",
        "Milo",
        "Nate",
        "Otis",
        "Reuben",
        "Silas",
        "Tobin",
        "Wade",
        "Zeke",
    ],
}
SURNAMES = [
    "Ashgrove",
    "Bramwell",
    "Corrister",
    "Dunmere",
    "Ellery",
    "Fennick",
    "Galloway",
    "Hartsell",
    "Ingram",
    "Juniper",
    "Kestrel",
    "Larkfield",
    "Merriweather",
    "Norcott",
    "Oakhurst",
    "Penhallow",
    "Quillon",
    "Rookwood",
    "Stillwater",
    "Thornbury",
]
LIVING_FROM = 1935  # born this year or later: treated as living (no death recorded)
THIS_YEAR = 2026


def generate(b: Builder, count: int, seed: int = 1847) -> int:
    """Add about ``count`` fictional people descending from Owen Brennan and Mary Doyle."""
    rng = random.Random(seed)
    made = 0
    n = 0

    def new_person(sex, surname, born):
        nonlocal made, n
        n += 1
        key = f"gen{n}"
        living = born >= LIVING_FROM
        died = None if living else min(born + rng.randint(45, 92), THIS_YEAR - 1)
        b.person(
            key,
            rng.choice(GIVEN[sex]),
            surname,
            sex,
            LivingStatus.LIVING if living else LivingStatus.DECEASED,
            born=f"{'about ' if born < 1880 else ''}{born}",
            died=str(died) if died else None,
            summary="Fictional generated relative (performance dataset).",
        )
        made += 1
        return key

    # Two extra (fictional) children of Owen and Mary start the generated lines.
    frontier = []
    for sex in (Sex.MALE, Sex.FEMALE):
        born = rng.randint(1852, 1866)
        key = new_person(sex, "Brennan", born)
        b.parents(key, "owen_b", "mary_d")
        frontier.append((key, sex, "Brennan", born))

    while frontier and made < count:
        next_frontier = []
        for key, sex, surname, born in frontier:
            if made >= count:
                break
            if born + 20 > THIS_YEAR:
                continue
            partner_sex = Sex.FEMALE if sex == Sex.MALE else Sex.MALE
            partner_surname = rng.choice(SURNAMES)
            partner = new_person(partner_sex, partner_surname, born + rng.randint(-4, 4))
            b.union(f"u_{key}", key, partner)
            family_name = surname if sex == Sex.MALE else partner_surname
            for _ in range(rng.choice((1, 2, 2, 3, 3, 4))):
                if made >= count:
                    break
                child_born = born + rng.randint(22, 38)
                if child_born > THIS_YEAR:
                    continue
                child_sex = rng.choice((Sex.MALE, Sex.FEMALE))
                child = new_person(child_sex, family_name, child_born)
                b.parents(child, key, partner)
                next_frontier.append((child, child_sex, family_name, child_born))
        rng.shuffle(next_frontier)
        frontier = next_frontier
    return made
