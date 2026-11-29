"""Small helpers for writing fictional genealogy datasets readably."""

from everybranch.core.fuzzydate import FuzzyDate
from everybranch.core.models import set_fuzzy
from everybranch.evidence.models import Citation, Repository, Source
from everybranch.genealogy import integrity
from everybranch.genealogy.models import (
    Confidence,
    Fact,
    FactType,
    LivingStatus,
    NameType,
    ParentChild,
    ParentKind,
    Person,
    PersonName,
    Place,
    Union,
    UnionKind,
    UnionStatus,
    Visibility,
)


class InvalidSeed(Exception):
    pass


class Builder:
    def __init__(self):
        self.people: dict[str, Person] = {}
        self.places: dict[str, Place] = {}
        self.sources: dict[str, Source] = {}
        self.repos: dict[str, Repository] = {}
        self.unions: dict[str, Union] = {}
        self.facts: dict[str, Fact] = {}

    # --- places & people ------------------------------------------------------------------
    def place(self, key, name, full):
        self.places[key] = Place.objects.create(name=name, full_name=full)
        return self.places[key]

    def person(
        self,
        key,
        given,
        surname,
        sex,
        status=LivingStatus.DECEASED,
        *,
        middle="",
        born=None,
        born_at=None,
        died=None,
        died_at=None,
        birth_confidence=Confidence.PROBABLE,
        death_confidence=Confidence.PROBABLE,
        names=(),
        summary="",
        biography="",
        visibility=Visibility.MEMBERS,
    ):
        person = Person.objects.create(
            living_status=status,
            sex=sex,
            summary=summary,
            biography=biography,
            visibility=visibility,
        )
        PersonName.objects.create(
            person=person,
            given=given,
            middle=middle,
            surname=surname,
            name_type=NameType.BIRTH,
            is_preferred=True,
            confidence=Confidence.VERIFIED,
        )
        for i, (name_type, n_given, n_surname) in enumerate(names, start=1):
            PersonName.objects.create(
                person=person, given=n_given, surname=n_surname, name_type=name_type, sort_order=i
            )
        self.people[key] = person
        if born:
            self.fact(
                f"{key}.birth",
                key,
                FactType.BIRTH,
                born,
                born_at,
                preferred=True,
                confidence=birth_confidence,
            )
        if died:
            self.fact(
                f"{key}.death",
                key,
                FactType.DEATH,
                died,
                died_at,
                preferred=True,
                confidence=death_confidence,
            )
        return person

    def fact(
        self,
        fkey,
        subject,
        fact_type,
        date=None,
        place=None,
        *,
        value="",
        description="",
        confidence=Confidence.PROBABLE,
        preferred=False,
        visibility=Visibility.MEMBERS,
        details=None,
        union=False,
    ):
        fact = Fact(
            fact_type=fact_type,
            value=value,
            description=description,
            confidence=confidence,
            is_preferred=preferred,
            visibility=visibility,
            details=details or {},
            place=self.places.get(place) if place else None,
        )
        if union:
            fact.union = self.unions[subject]
        else:
            fact.person = self.people[subject]
        set_fuzzy(fact, FuzzyDate.parse(date))
        fact.save()
        self.facts[fkey] = fact
        return fact

    # --- relationships -------------------------------------------------------------------
    def parent(
        self,
        parent_key,
        child_key,
        kind=ParentKind.BIOLOGICAL,
        confidence=Confidence.PROBABLE,
        visibility=Visibility.MEMBERS,
        notes="",
    ):
        parent, child = self.people[parent_key], self.people[child_key]
        problems = integrity.errors(integrity.check_parent_child(parent, child, kind))
        if problems:
            raise InvalidSeed(f"{parent_key} → {child_key}: {problems}")
        return ParentChild.objects.create(
            parent=parent,
            child=child,
            kind=kind,
            confidence=confidence,
            visibility=visibility,
            notes=notes,
        )

    def parents(self, child_key, *parent_keys, **kwargs):
        return [self.parent(p, child_key, **kwargs) for p in parent_keys]

    def union(
        self,
        ukey,
        a,
        b,
        *,
        kind=UnionKind.MARRIAGE,
        status=UnionStatus.ONGOING,
        married=None,
        married_at=None,
        ended=None,
        confidence=Confidence.PROBABLE,
    ):
        union = Union.objects.create(
            partner_a=self.people.get(a),
            partner_b=self.people.get(b),
            kind=kind,
            status=status,
            confidence=confidence,
        )
        self.unions[ukey] = union
        if married:
            self.fact(
                f"{ukey}.marriage",
                ukey,
                FactType.MARRIAGE,
                married,
                married_at,
                preferred=True,
                union=True,
                confidence=confidence,
            )
        if ended and status == UnionStatus.DIVORCED:
            self.fact(f"{ukey}.divorce", ukey, FactType.DIVORCE, ended, preferred=True, union=True)
        return union

    # --- evidence ------------------------------------------------------------------------
    def repository(self, key, name, location=""):
        self.repos[key] = Repository.objects.create(name=name, location=location)
        return self.repos[key]

    def source(
        self,
        key,
        title,
        source_type,
        *,
        derivation="original",
        date=None,
        author="",
        repo=None,
        identifier="",
        transcription="",
        notes="",
        visibility=Visibility.MEMBERS,
    ):
        source = Source(
            title=title,
            source_type=source_type,
            derivation=derivation,
            author=author,
            repository=self.repos.get(repo) if repo else None,
            record_identifier=identifier,
            transcription=transcription,
            notes=notes,
            visibility=visibility,
        )
        set_fuzzy(source, FuzzyDate.parse(date))
        source.save()
        self.sources[key] = source
        return source

    def cite(
        self, source_key, *, fact=None, union=None, link=None, detail="", stance="supports", note=""
    ):
        target = {}
        if fact:
            target["fact"] = self.facts[fact]
        elif union:
            target["union"] = self.unions[union]
        elif link is not None:
            target["parent_child"] = link
        return Citation.objects.create(
            source=self.sources[source_key], detail=detail, stance=stance, note=note, **target
        )
