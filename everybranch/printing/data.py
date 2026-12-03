"""What a print job may contain, person by person (SPEC §30, §36 print privacy modes).

Every chart, sheet and book asks a ``PrintScope`` how to show each person:

* ``public``    — only people with a published life page, using that published text;
* ``deceased``  — relatives who have died, excluding restricted records;
* ``permitted`` — everything the requesting member may see on screen, at the same disclosure
  level (living relatives outside their circle: name and birth year; children: first name).

Restricted facts and contact details are never printed. Uncertain claims keep their labels and
uncertain relationships are marked, so a printed tree never silently presents a guess as fact.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from everybranch.genealogy.graph import accepted_links, unions_of
from everybranch.genealogy.models import ParentKind, Person, PrivacyTier, Sex, Visibility
from everybranch.policy.people import Level, Viewer, access_levels
from everybranch.publishing import snapshots
from everybranch.publishing.models import Kind, Publication

from .models import PrivacyMode

PRIVATE = {"id": None, "name": "Private", "life": "", "private": True, "level": 1}


@dataclass
class PrintScope:
    mode: str
    viewer: Viewer
    _levels: dict = field(default_factory=dict)
    _public: dict | None = None

    @classmethod
    def for_job(cls, job) -> PrintScope:
        return cls(mode=job.privacy_mode, viewer=Viewer.for_user(job.requested_by))

    def public_pages(self) -> dict:
        if self._public is None:
            self._public = {
                str(p.target_id): p.current
                for p in Publication.objects.filter(
                    kind=Kind.PERSON, status=Publication.Status.PUBLISHED, current__isnull=False
                ).select_related("current")
            }
        return self._public

    def levels(self, people) -> dict:
        missing = [p for p in people if p.pk not in self._levels]
        if missing:
            self._levels.update(access_levels(self.viewer, missing))
        return self._levels

    def level(self, person: Person) -> Level:
        """Disclosure level for printing (NONE/PLACEHOLDER = not shown)."""
        screen = self.levels([person])[person.pk]
        if self.mode == PrivacyMode.PUBLIC:
            # Published pages only, and never more than the requester may see on screen (a
            # page published before the person was restricted mustn't widen access).
            if str(person.pk) not in self.public_pages():
                return Level.PLACEHOLDER
            return min(screen, Level.FULL)
        if self.mode == PrivacyMode.DECEASED:
            ok = (
                person.privacy_tier == PrivacyTier.HISTORICAL
                and person.visibility != Visibility.RESTRICTED
                and screen == Level.FULL
            )
            return Level.FULL if ok else Level.PLACEHOLDER
        return screen

    def shows(self, person: Person | None) -> bool:
        return person is not None and self.level(person) >= Level.MINIMAL

    def card(self, person: Person | None) -> dict:
        """Short form for charts and family lists."""
        if person is None:
            return {**PRIVATE, "name": "Not recorded", "private": False, "unknown": True}
        level = self.level(person)
        if level <= Level.PLACEHOLDER:
            return dict(PRIVATE)
        if level == Level.MINIMAL:
            return {
                "id": str(person.pk),
                "name": person.given_name or "Living child",
                "life": "Living",
                "private": False,
                "level": int(level),
            }
        if level == Level.BASIC:
            year = person.birth.display_year_only()
            return {
                "id": str(person.pk),
                "name": person.display_name,
                "life": f"Born {year}" if year else "Living",
                "private": False,
                "level": int(level),
                "sex": person.sex,
            }
        b, d = person.birth.display_year_only(), person.death.display_year_only()
        living = person.privacy_tier != PrivacyTier.HISTORICAL
        life = (
            (f"Born {b}" if b else "Living")
            if living
            else (f"{b or '?'} – {d or '?'}" if (b or d) else "")
        )
        return {
            "id": str(person.pk),
            "name": person.display_name,
            "life": life,
            "private": False,
            "level": int(level),
            "sex": person.sex,
            "surname": _surname(person),
            "given": person.given_name,
        }

    def detail(self, person: Person) -> dict | None:
        """Full entry for biographies and group sheets (FULL level only)."""
        if self.level(person) < Level.FULL:
            return None
        if self.mode == PrivacyMode.PUBLIC:
            rev = self.public_pages()[str(person.pk)]
            return {**rev.content, "name": rev.title, "summary": rev.summary, "id": str(person.pk)}
        content = snapshots.person(person).content  # restricted & contact facts excluded
        return {
            **content,
            "name": person.display_name,
            "summary": person.summary,
            "id": str(person.pk),
            "alternate_names": [
                (n.get_name_type_display(), n.full(), n.surname, n.given)
                for n in person.names.all()
                if not n.is_preferred
            ],
        }


def _surname(person: Person) -> str:
    preferred = next((n for n in person.names.all() if n.is_preferred), None)
    return preferred.surname if preferred else ""


# --- relationships, filtered by scope ---------------------------------------------------------
PARENT_ORDER = {Sex.MALE: 0, Sex.FEMALE: 1}


# Like restricted facts, restricted relationships are never printed, in any mode.
def _printable_links():
    return accepted_links().exclude(visibility=Visibility.RESTRICTED)


def _printable_unions(person_ids):
    return unions_of(person_ids).exclude(visibility=Visibility.RESTRICTED)


def parent_links(person: Person) -> list:
    links = list(_printable_links().filter(child=person).select_related("parent"))
    links.sort(
        key=lambda lk: (
            lk.kind not in (ParentKind.BIOLOGICAL, ParentKind.UNKNOWN),
            PARENT_ORDER.get(lk.parent.sex, 2),
        )
    )
    return links


def two_parents(person: Person) -> list:
    """Pedigree slots: [father-ish, mother-ish], each (Person|None, link|None)."""
    links = parent_links(person)
    slots: list = [None, None]
    for link in links:
        idx = PARENT_ORDER.get(link.parent.sex)
        if idx is None:
            idx = 0 if slots[0] is None else 1
        if slots[idx] is None:
            slots[idx] = link
        elif slots[1 - idx] is None:
            slots[1 - idx] = link
    return [(lk.parent if lk else None, lk) for lk in slots]


def children_by_partner(person: Person) -> list[tuple]:
    """[(union or None, partner or None, [child links sorted by birth])]."""
    child_links = list(_printable_links().filter(parent=person).select_related("child"))
    others: dict = {}
    for link in (
        _printable_links()
        .filter(child_id__in=[c.child_id for c in child_links])
        .exclude(parent=person)
    ):
        others.setdefault(link.child_id, set()).add(link.parent_id)
    groups, placed = [], set()
    for union in _printable_unions([person.pk]):
        partner = union.partner_of(person.pk)
        kids = [
            lk
            for lk in child_links
            if partner is not None and partner.pk in others.get(lk.child_id, set())
        ]
        placed |= {lk.child_id for lk in kids}
        groups.append((union, partner, kids))
    rest = [lk for lk in child_links if lk.child_id not in placed]
    if rest:
        groups.append((None, None, rest))
    for _, _, kids in groups:
        kids.sort(key=lambda lk: (lk.child.birth_sort_lo is None, lk.child.birth_sort_lo or 0))
    return groups


def link_note(link) -> str:
    if link is None:
        return ""
    notes = []
    if link.kind not in (ParentKind.BIOLOGICAL, ParentKind.UNKNOWN):
        notes.append(link.get_kind_display().lower())
    if link.is_uncertain:
        notes.append(link.get_confidence_display().lower())
    return ", ".join(notes)
