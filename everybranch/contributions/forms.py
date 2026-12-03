"""Contribution forms. Plain language first; the data model stays behind the scenes (SPEC §22)."""

from django import forms

from everybranch.core.fuzzydate import FuzzyDate, FuzzyDateError
from everybranch.evidence.models import Derivation, Source, SourceType
from everybranch.genealogy.models import (
    SENSITIVE_FACT_TYPES,
    Confidence,
    FactType,
    LivingStatus,
    NameType,
    ParentKind,
    Sex,
    UnionKind,
    UnionStatus,
    Visibility,
)

from .ops import ApplyMode

DATE_HELP = (
    "Write it the way you know it: “June 12, 1928”, “June 1928”, “about 1930”, "
    "“before 1900” or “between 1925 and 1930”. Leave blank if unknown."
)

DERIVATION_CHOICES = [
    (Derivation.ORIGINAL, "The original record (or a photo or scan of it)"),
    (Derivation.DERIVATIVE, "A copy, transcription or index of a record"),
    (Derivation.AUTHORED, "A book, article or website someone wrote"),
    (Derivation.TESTIMONY, "Something a relative remembers or told me"),
]


def clean_fuzzy(value: str) -> str:
    try:
        FuzzyDate.parse(value)
    except FuzzyDateError as exc:
        raise forms.ValidationError(str(exc)) from exc
    return value.strip()


class LineField(forms.CharField):
    """A one-line text field: line breaks become spaces (a name or place never spans lines,
    and a stray newline could forge lines in a GEDCOM export). Use with max_length matching
    the database column, so an over-long value is refused here, not when it's approved."""

    def to_python(self, value):
        value = super().to_python(value)
        return " ".join(value.split()) if value else value


class EvidenceFields(forms.Form):
    """“How do you know?” — reason is required; a source is encouraged but optional."""

    reason = forms.CharField(
        label="How do you know?",
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="A sentence is enough: “It's on her headstone”, “Grandma told me”, "
        "“I found the census page”.",
    )
    source = forms.ModelChoiceField(
        queryset=Source.objects.none(),
        required=False,
        label="Is it from a source already in the archive?",
        empty_label="No / not sure",
    )
    new_source_title = LineField(
        max_length=400,
        required=False,
        label="Or describe the source",
        help_text="e.g. “1910 census, Cedar Hollow” or “Aunt Dot's letter, 1952”",
    )
    new_source_type = forms.ChoiceField(
        required=False,
        label="What kind of source is it?",
        choices=[("", "—")] + list(SourceType.choices),
    )
    new_source_derivation = forms.ChoiceField(
        required=False,
        label="Is it…",
        choices=DERIVATION_CHOICES,
        initial=Derivation.ORIGINAL,
        widget=forms.RadioSelect,
    )
    source_detail = LineField(
        max_length=300,
        required=False,
        label="Where in the source?",
        help_text="Page, line, entry, or the words it uses",
    )

    def __init__(self, *args, user_is_privileged=False, **kwargs):
        super().__init__(*args, **kwargs)
        qs = (
            Source.objects.all()
            if user_is_privileged
            else Source.objects.exclude(visibility=Visibility.RESTRICTED)
        )
        self.fields["source"].queryset = qs.order_by("title")

    def evidence_payload(self) -> dict:
        data = self.cleaned_data
        if data.get("source"):
            return {"source_id": str(data["source"].pk), "detail": data.get("source_detail", "")}
        if data.get("new_source_title"):
            return {
                "new_source": {
                    "title": data["new_source_title"],
                    "source_type": data.get("new_source_type") or SourceType.OTHER,
                    "derivation": data.get("new_source_derivation") or Derivation.ORIGINAL,
                },
                "detail": data.get("source_detail", ""),
            }
        return {}


class FactForm(EvidenceFields):
    fact_type = forms.ChoiceField(label="What happened?", choices=FactType.choices)
    date = LineField(max_length=100, required=False, label="When?", help_text=DATE_HELP)
    place = LineField(
        max_length=400,
        required=False,
        label="Where?",
        help_text="Town, county, state or country, as much as you know",
    )
    value = LineField(
        max_length=300,
        required=False,
        label="Detail",
        help_text="e.g. job title, school, regiment (if it applies)",
    )
    description = forms.CharField(
        required=False, label="Anything else to add?", widget=forms.Textarea(attrs={"rows": 2})
    )
    field_order = ["fact_type", "date", "place", "value", "description", "reason"]

    def __init__(self, *args, fixed_type=None, **kwargs):
        super().__init__(*args, **kwargs)
        if not kwargs.get("user_is_privileged"):
            # Contact details are only for people close to the person (and reviewers).
            self.fields["fact_type"].choices = [
                c for c in FactType.choices if c[0] not in SENSITIVE_FACT_TYPES
            ]
        if fixed_type:
            self.fields["fact_type"].initial = fixed_type
            self.fields["fact_type"].widget = forms.HiddenInput()

    def clean_date(self):
        return clean_fuzzy(self.cleaned_data.get("date", ""))

    def clean(self):
        data = super().clean()
        if not any(data.get(k) for k in ("date", "place", "value", "description")):
            raise forms.ValidationError("Add at least a date, a place or a detail.")
        return data

    def payload(self) -> dict:
        d = self.cleaned_data
        return {
            "fact_type": d["fact_type"],
            "date": d.get("date", ""),
            "place": d.get("place", ""),
            "value": d.get("value", ""),
            "description": d.get("description", ""),
            "evidence": self.evidence_payload(),
        }


NEW_PERSON = "existing_parent="
NEW_PERSON_RULES = {
    "given": NEW_PERSON,
    "middle": NEW_PERSON,
    "surname": NEW_PERSON,
    "married_surname": f"{NEW_PERSON};sex!=male",
    "nickname": NEW_PERSON,
    "sex": NEW_PERSON,
    "living_status": NEW_PERSON,
    "born": NEW_PERSON,
    "born_place": NEW_PERSON,
    "died": f"{NEW_PERSON};living_status!=living",
    "died_place": f"{NEW_PERSON};living_status!=living",
}


class RelativeForm(EvidenceFields):
    relationship = forms.ChoiceField(
        label="This person is…",
        widget=forms.RadioSelect,
        choices=[
            ("parent", "a parent"),
            ("child", "a child"),
            ("partner", "a husband, wife or partner"),
        ],
    )
    parent_kind = forms.ChoiceField(
        label="What kind of parent and child?",
        choices=ParentKind.choices,
        initial=ParentKind.BIOLOGICAL,
        required=False,
        widget=forms.Select(attrs={"data-show-for": "relationship=parent,child"}),
    )
    other_parent = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={"data-show-for": "relationship=child"}),
        label="Other parent (for a child)",
        help_text="If the child's other parent is already in the tree, choose them here",
    )
    existing_parent = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={"data-show-for": "relationship=parent"}),
        label="Already in the tree?",
        help_text="A partner of their other parent, say. Choose them to connect them as this "
        "parent instead of adding someone new.",
    )
    given = LineField(max_length=150, required=False, label="First name")
    middle = LineField(max_length=150, required=False, label="Middle name(s)")
    surname = LineField(
        max_length=150,
        required=False,
        label="Surname at birth",
        help_text="Their maiden name, if they later changed it",
    )
    married_surname = LineField(
        max_length=150, required=False, label="Married surname (if different)"
    )
    nickname = LineField(
        max_length=150,
        required=False,
        label="Goes by",
        help_text="A nickname or the name family use, if different, e.g. “Nan” or “Bud”",
    )
    sex = forms.ChoiceField(choices=Sex.choices, initial=Sex.UNKNOWN, label="Sex")
    living_status = forms.ChoiceField(
        label="Are they living?",
        widget=forms.RadioSelect,
        initial=LivingStatus.UNKNOWN,
        choices=[
            (LivingStatus.LIVING, "Yes"),
            (LivingStatus.DECEASED, "No, they've died"),
            (LivingStatus.UNKNOWN, "I don't know"),
        ],
    )
    born = LineField(max_length=100, required=False, label="Born (when)", help_text=DATE_HELP)
    born_place = LineField(max_length=400, required=False, label="Born (where)")
    died = LineField(max_length=100, required=False, label="Died (when)")
    died_place = LineField(max_length=400, required=False, label="Died (where)")
    confirm_new = forms.BooleanField(required=False, widget=forms.HiddenInput)
    field_order = [
        "relationship",
        "parent_kind",
        "other_parent",
        "existing_parent",
        "given",
        "middle",
        "surname",
        "married_surname",
        "nickname",
        "sex",
        "living_status",
        "born",
        "born_place",
        "died",
        "died_place",
        "reason",
    ]

    def __init__(self, *args, partners=(), parent_candidates=(), **kwargs):
        """``partners``: (id, name) of the person's partners, offered as a child's other
        parent. With exactly one, it's chosen to start with (it can be changed).
        ``parent_candidates``: (id, label) of people already in the tree who may be this
        person's missing parent (partners of their recorded parents)."""
        super().__init__(*args, **kwargs)
        # Only the fields that apply are shown (static/js/show-for.js): nothing about a new
        # person once someone already in the tree is chosen; no death when they're living.
        for name, rule in NEW_PERSON_RULES.items():
            if name in self.fields:
                self.fields[name].widget.attrs["data-show-for"] = rule
        candidates = list(parent_candidates)
        if candidates:
            self.fields["existing_parent"].choices = [("", "No, someone new"), *candidates]
        else:
            del self.fields["existing_parent"]
        partners = list(partners)
        if not partners:
            del self.fields["other_parent"]
            return
        field = self.fields["other_parent"]
        field.choices = [("", "Not recorded, or someone else"), *partners]
        if len(partners) == 1:
            field.initial = partners[0][0]

    def clean_born(self):
        return clean_fuzzy(self.cleaned_data.get("born", ""))

    def clean_died(self):
        return clean_fuzzy(self.cleaned_data.get("died", ""))

    def clean(self):
        data = super().clean()
        if data.get("relationship") != "parent":
            data["existing_parent"] = ""
        if data.get("relationship") != "child":
            data["other_parent"] = ""  # only a child has another parent to record
        if data.get("existing_parent"):
            return data  # connecting someone already here: no new name needed
        if not (data.get("given") or data.get("surname")):
            raise forms.ValidationError("Add at least a first name or a surname.")
        return data

    def payload(self) -> dict:
        d = self.cleaned_data
        keys = (
            "relationship",
            "given",
            "middle",
            "surname",
            "married_surname",
            "nickname",
            "sex",
            "living_status",
            "born",
            "born_place",
            "died",
            "died_place",
        )
        payload = {k: d.get(k, "") for k in keys}
        payload["parent_kind"] = d.get("parent_kind") or ParentKind.BIOLOGICAL
        if d.get("other_parent"):
            payload["other_parent"] = d["other_parent"]
        payload["evidence"] = self.evidence_payload()
        return payload


class NewPersonForm(RelativeForm):
    """Someone new who isn't connected to anyone yet, such as the first person in the tree."""

    this_is_me = forms.BooleanField(
        required=False,
        label="This is me",
        help_text="Link this person to your account, so the tree starts from you.",
    )
    approve_now = forms.BooleanField(
        required=False,
        label="Approve now",
        help_text="You're a family historian, so you can add them straight away.",
    )

    def __init__(self, *args, can_link: bool = False, can_approve: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        del self.fields["relationship"]
        del self.fields["parent_kind"]
        if not can_link:
            del self.fields["this_is_me"]
        if not can_approve:
            del self.fields["approve_now"]
        order = ["this_is_me", *self.field_order[2:], "approve_now"]
        self.order_fields([name for name in order if name in self.fields])

    def payload(self) -> dict:
        payload = super().payload()
        payload["relationship"] = ""
        payload.pop("parent_kind", None)
        return payload


PARTNER_ONLY = "relation=partner_of"


class ConnectForm(EvidenceFields):
    relation = forms.ChoiceField(
        label="How are they connected?",
        widget=forms.RadioSelect,
        choices=[
            ("parent_of", "is a parent of"),
            ("child_of", "is a child of"),
            ("partner_of", "is the husband, wife or partner of"),
        ],
    )
    other = forms.UUIDField(widget=forms.HiddenInput)
    # Only the fields for the chosen kind of connection are shown (static/js/show-for.js).
    kind = forms.ChoiceField(
        label="Kind of parent and child",
        choices=ParentKind.choices,
        initial=ParentKind.BIOLOGICAL,
        required=False,
        widget=forms.Select(attrs={"data-show-for": "relation=parent_of,child_of"}),
    )
    union_kind = forms.ChoiceField(
        label="Kind of partnership",
        choices=UnionKind.choices,
        initial=UnionKind.MARRIAGE,
        required=False,
        widget=forms.Select(attrs={"data-show-for": PARTNER_ONLY}),
    )
    union_status = forms.ChoiceField(
        label="Status",
        choices=UnionStatus.choices,
        initial=UnionStatus.UNKNOWN,
        required=False,
        widget=forms.Select(attrs={"data-show-for": PARTNER_ONLY}),
    )
    married = LineField(
        max_length=100,
        required=False,
        label="Married (when)",
        help_text=DATE_HELP,
        widget=forms.TextInput(attrs={"data-show-for": PARTNER_ONLY}),
    )
    field_order = ["relation", "other", "kind", "union_kind", "union_status", "married", "reason"]

    def clean_married(self):
        return clean_fuzzy(self.cleaned_data.get("married", ""))


class NameForm(EvidenceFields):
    name_type = forms.ChoiceField(
        label="Kind of name", choices=[c for c in NameType.choices if c[0] != NameType.BIRTH]
    )
    given = LineField(max_length=150, required=False, label="First name(s)")
    middle = LineField(max_length=150, required=False, label="Middle name(s)")
    surname = LineField(max_length=150, required=False, label="Surname")
    field_order = ["name_type", "given", "middle", "surname", "reason"]

    def clean(self):
        data = super().clean()
        if not (data.get("given") or data.get("surname")):
            raise forms.ValidationError("Add the name.")
        return data


class NameCorrectionForm(EvidenceFields):
    """Fix a name that's already recorded: a spelling, a missing middle name, a title."""

    prefix = LineField(max_length=50, required=False, label="Title", help_text="e.g. Dr., Rev.")
    given = LineField(max_length=150, required=False, label="First name(s)")
    middle = LineField(max_length=150, required=False, label="Middle name(s)")
    surname = LineField(max_length=150, required=False, label="Surname")
    suffix = LineField(max_length=50, required=False, label="Suffix", help_text="e.g. Jr., III")
    field_order = ["prefix", "given", "middle", "surname", "suffix", "reason"]

    def __init__(self, *args, name=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = name
        if name is not None and not self.is_bound:
            for key in ("prefix", "given", "middle", "surname", "suffix"):
                self.initial[key] = getattr(name, key)

    def clean(self):
        data = super().clean()
        if not (data.get("given") or data.get("surname")):
            raise forms.ValidationError("Keep at least a first name or a surname.")
        if self.name is not None and all(
            (data.get(k) or "").strip() == getattr(self.name, k)
            for k in ("prefix", "given", "middle", "surname", "suffix")
        ):
            raise forms.ValidationError("Nothing has changed in the name yet.")
        return data

    def payload(self, name_id) -> dict:
        d = self.cleaned_data
        parts = {k: (d.get(k) or "").strip() for k in ("prefix", "given", "middle", "surname")}
        parts["suffix"] = (d.get("suffix") or "").strip()
        return {"name_id": name_id, **parts, "evidence": self.evidence_payload()}


class SourceForm(forms.Form):
    fact = forms.ChoiceField(label="What does it tell us about?", required=False)
    title = LineField(
        max_length=400,
        label="Name of the source",
        help_text="e.g. “Obituary, Ashford County Gazette, 1944”",
    )
    source_type = forms.ChoiceField(label="Kind of source", choices=SourceType.choices)
    derivation = forms.ChoiceField(
        label="Is it…",
        choices=DERIVATION_CHOICES,
        widget=forms.RadioSelect,
        initial=Derivation.ORIGINAL,
    )
    date = LineField(
        max_length=100, required=False, label="Date of the source", help_text=DATE_HELP
    )
    author = LineField(max_length=300, required=False, label="Who wrote or issued it?")
    transcription = forms.CharField(
        required=False,
        label="What does it say?",
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Type out the relevant words, if you can",
    )
    detail = LineField(max_length=300, required=False, label="Where in the source?")
    reason = forms.CharField(
        label="Anything the reviewers should know?",
        widget=forms.Textarea(attrs={"rows": 2}),
        required=False,
    )

    def __init__(self, *args, fact_choices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fact"].choices = [("", "The person in general")] + list(fact_choices)

    def clean_date(self):
        return clean_fuzzy(self.cleaned_data.get("date", ""))


class ReviewForm(forms.Form):
    mode = forms.ChoiceField(
        choices=ApplyMode.CHOICES,
        initial=ApplyMode.PREFER_NEW,
        widget=forms.RadioSelect,
        required=False,
        label="How to record it",
    )
    confidence = forms.ChoiceField(
        choices=Confidence.choices, initial=Confidence.PROBABLE, label="How sure are we?"
    )
    mark_disputed = forms.BooleanField(
        required=False, label="Mark both the old and new values as disputed"
    )
    acknowledge_stale = forms.BooleanField(
        required=False, label="I've checked the current record; apply anyway"
    )
    note = forms.CharField(
        required=False, label="Note for the contributor", widget=forms.Textarea(attrs={"rows": 2})
    )
