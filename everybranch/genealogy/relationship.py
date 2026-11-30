"""How are two people related? ("Harold is your great-grandfather", "second cousin once removed")

Finds the nearest common ancestor by walking up from both people, one generation (one query)
at a time, and names the relationship in plain English. Only relationships the viewer may see
are followed (the same RelationshipFilter as the tree), and only through people the viewer can
see at all, so the calculator can't reveal a hidden link.

When there's no blood relationship it looks one marriage away: spouse, in-laws, step-family,
and "your husband's second cousin".
"""

from __future__ import annotations

from dataclasses import dataclass, field

from everybranch.policy.people import Level, RelationshipFilter, Viewer, access_levels

from .graph import accepted_links, unions_of
from .models import ParentKind, Person, Sex

MAX_GENERATIONS = 14
ORDINALS = [
    "",
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
]
TIMES = ["", "once", "twice", "three times", "four times", "five times", "six times"]


@dataclass
class Relationship:
    word: str  # "great-grandfather" — what B is to A
    up: list[Person] = field(default_factory=list)  # A, A's parent, ... the common ancestor
    down: list[Person] = field(default_factory=list)  # B, B's parent, ... the common ancestor
    adoptive: bool = False  # the path includes adoption
    via: Person | None = None  # the spouse it goes through, for in-law relationships

    @property
    def ancestor(self) -> Person | None:
        return self.up[-1] if self.up else None


# --- words -----------------------------------------------------------------------------------
def _sexed(person: Person, male: str, female: str, neutral: str) -> str:
    return {Sex.MALE: male, Sex.FEMALE: female}.get(person.sex, neutral)


def _greats(n: int) -> str:
    """0 → "", 1 → "great-", 2 → "great-great-", 3 → "3× great-"."""
    if n <= 0:
        return ""
    return "great-" * n if n <= 2 else f"{n}× great-"


def ordinal(n: int) -> str:
    return ORDINALS[n] if n < len(ORDINALS) else f"{n}th"


def times(n: int) -> str:
    return TIMES[n] if n < len(TIMES) else f"{n} times"


def blood_word(b: Person, up: int, down: int, half: bool = False) -> str:
    """What B is to A, when A is ``up`` generations and B ``down`` generations below their
    nearest common ancestor."""
    if up == 0 and down == 0:
        return "the same person"
    if up == 0:  # B descends from A
        if down == 1:
            return _sexed(b, "son", "daughter", "child")
        return _greats(down - 2) + _sexed(b, "grandson", "granddaughter", "grandchild")
    if down == 0:  # B is A's ancestor
        if up == 1:
            return _sexed(b, "father", "mother", "parent")
        return _greats(up - 2) + _sexed(b, "grandfather", "grandmother", "grandparent")
    prefix = "half-" if half else ""
    if up == 1 and down == 1:
        return prefix + _sexed(b, "brother", "sister", "sibling")
    if up == 1:  # B descends from A's sibling
        return prefix + _greats(down - 2) + _sexed(b, "nephew", "niece", "niece or nephew")
    if down == 1:  # B is a sibling of A's ancestor
        return prefix + _greats(up - 2) + _sexed(b, "uncle", "aunt", "aunt or uncle")
    degree, removed = min(up, down) - 1, abs(up - down)
    words = f"{prefix}{ordinal(degree)} cousin"
    return f"{words} {times(removed)} removed" if removed else words


# --- search ----------------------------------------------------------------------------------
class _Walker:
    """Upward walks restricted to what the viewer may see."""

    def __init__(self, viewer: Viewer):
        self.viewer = viewer
        self.visible = RelationshipFilter(viewer)
        self._levels: dict = {}

    def _seeable(self, people) -> list:
        unknown = [p for p in people if p.pk not in self._levels]
        if unknown:
            self._levels.update(access_levels(self.viewer, unknown))
        # Like the tree, never walk *through* someone shown only as "Private": their family
        # (and so how two people connect through them) must stay hidden.
        return [p for p in people if self._levels[p.pk] >= Level.MINIMAL]

    def other_parents(self, child_id, exclude_id) -> set:
        """Visible blood/adoptive parents of ``child_id`` other than ``exclude_id``."""
        links = [
            lk
            for lk in accepted_links()
            .filter(child_id=child_id)
            .exclude(parent_id=exclude_id)
            .exclude(kind__in=[ParentKind.STEP, ParentKind.FOSTER, ParentKind.GUARDIAN])
            .select_related("parent")
            if self.visible.link(lk)
        ]
        return {p.pk for p in self._seeable([lk.parent for lk in links])}

    def ancestors(self, start: Person) -> tuple[dict, dict]:
        """{person_id: generations up}, {person_id: (child_id, link_kind)} for path-finding."""
        depth = {start.pk: 0}
        via: dict = {}
        frontier = [start.pk]
        for gen in range(1, MAX_GENERATIONS + 1):
            if not frontier:
                break
            links = [
                lk
                for lk in accepted_links()
                .filter(child_id__in=frontier)
                .exclude(kind__in=[ParentKind.STEP, ParentKind.FOSTER, ParentKind.GUARDIAN])
                .select_related("parent")
                if self.visible.link(lk)
            ]
            parents = {lk.parent.pk: lk.parent for lk in links}
            allowed = {p.pk for p in self._seeable(list(parents.values()))}
            nxt = []
            for lk in links:
                if lk.parent_id in allowed and lk.parent_id not in depth:
                    depth[lk.parent_id] = gen
                    via[lk.parent_id] = (lk.child_id, lk.kind)
                    nxt.append(lk.parent_id)
            frontier = nxt
        return depth, via

    def spouses(self, person: Person) -> list[tuple[Person, object]]:
        """(partner, union) for each visible partnership."""
        found = []
        for union in unions_of([person.pk]):
            if self.visible.union(union):
                other = union.partner_of(person.pk)
                if other is not None:
                    found.append((other, union))
        seeable = {p.pk for p in self._seeable([o for o, _ in found])}
        return [(o, u) for o, u in found if o.pk in seeable]


ENDED = {"divorced", "separated", "annulled", "ended"}


def spouse_word(person: Person, union) -> str:
    """husband / wife / partner, "former …" once the partnership ended (not by death)."""
    if union.kind == "marriage":
        word = _sexed(person, "husband", "wife", "spouse")
    else:
        word = "partner"
    return f"former {word}" if union.status in ENDED else word


def _path(via: dict, start_id, ancestor_id) -> tuple[list, bool]:
    ids, adoptive, cur = [ancestor_id], False, ancestor_id
    while cur != start_id:
        child, kind = via[cur]
        adoptive |= kind == ParentKind.ADOPTIVE
        ids.append(child)
        cur = child
    ids.reverse()
    return ids, adoptive


def _blood(walker: _Walker, a: Person, b: Person) -> Relationship | None:
    if a.pk == b.pk:
        return Relationship("the same person", [a], [b])
    up_a, via_a = walker.ancestors(a)
    up_b, via_b = walker.ancestors(b)
    common = set(up_a) & set(up_b)
    if not common:
        return None
    best = min(common, key=lambda pid: (up_a[pid] + up_b[pid], up_a[pid]))
    up, down = up_a[best], up_b[best]
    nearest = [pid for pid in common if (up_a[pid], up_b[pid]) == (up, down)]
    path_a, adopt_a = _path(via_a, a.pk, best)
    path_b, adopt_b = _path(via_b, b.pk, best)
    # Half relations: only one shared ancestor at that level, though the two lines below it
    # each have another recorded parent (otherwise we just don't know the second parent).
    half = False
    if up and down and len(nearest) == 1:
        below_a, below_b = path_a[-2], path_b[-2]
        # Only parents the viewer may see count, so "half-" can't hint at a hidden parent.
        others = {child: walker.other_parents(child, best) for child in (below_a, below_b)}
        half = (
            bool(others[below_a])
            and bool(others[below_b])
            and not (others[below_a] & others[below_b])
        )
    people = {p.pk: p for p in Person.objects.filter(pk__in=set(path_a) | set(path_b))}
    return Relationship(
        blood_word(b, up, down, half),
        [people[pid] for pid in path_a],
        [people[pid] for pid in path_b],
        adoptive=adopt_a or adopt_b,
    )


def relationship(viewer: Viewer, a: Person, b: Person) -> Relationship | None:
    """What ``b`` is to ``a``, or None if they aren't connected (within MAX_GENERATIONS)."""
    walker = _Walker(viewer)
    found = _blood(walker, a, b)
    if found:
        return found
    # One marriage away.
    for spouse, union in walker.spouses(a):
        if spouse.pk == b.pk:
            return Relationship(spouse_word(b, union), [a], [b], via=spouse)
        through = _blood(walker, spouse, b)
        if through is None:
            continue
        up, down = len(through.up) - 1, len(through.down) - 1
        if up == 1 and down == 0:
            word = _sexed(b, "father-in-law", "mother-in-law", "parent-in-law")
        elif up == 1 and down == 1:
            word = _sexed(b, "brother-in-law", "sister-in-law", "sibling-in-law")
        elif up == 0 and down == 1:
            word = _sexed(b, "stepson", "stepdaughter", "stepchild")
        else:
            word = f"{spouse_word(spouse, union)}'s {through.word}"
        if union.status in ENDED and not word.startswith("former"):
            word = f"{word} (through a former marriage)"
        through.word, through.via = word, spouse
        return through
    for spouse, union in walker.spouses(b):
        through = _blood(walker, a, spouse)
        if through is None:
            continue
        up, down = len(through.up) - 1, len(through.down) - 1
        if up == 0 and down == 1:
            word = _sexed(b, "son-in-law", "daughter-in-law", "child-in-law")
        elif up == 1 and down == 1:
            word = _sexed(b, "brother-in-law", "sister-in-law", "sibling-in-law")
        elif up == 1 and down == 0:
            word = _sexed(b, "stepfather", "stepmother", "step-parent")
        else:  # "the husband of {owner} second cousin"
            word = f"the {spouse_word(b, union)} of {{owner}} {through.word}"
        if union.status in ENDED and "former" not in word:
            word = f"{word} (through a former marriage)"
        through.word, through.via = word, spouse
        return through
    return None


def sentence(rel: Relationship, a_name: str, b_name: str, *, a_is_viewer: bool) -> str:
    """ "Harold Whitlow is your great-grandfather." / "... is Rose Marchetti's second cousin." """
    if rel.word == "the same person":
        return f"{b_name} and {a_name} are the same person."
    owner = "your" if a_is_viewer else f"{a_name}'s"
    note = " (through adoption)" if rel.adoptive else ""
    if "{owner}" in rel.word:
        return f"{b_name} is {rel.word.format(owner=owner)}{note}."
    return f"{b_name} is {owner} {rel.word}{note}."
