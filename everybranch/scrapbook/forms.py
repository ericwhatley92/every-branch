from django import forms

from everybranch.contributions.forms import DATE_HELP, clean_fuzzy
from everybranch.contributions.ops import resolve_place
from everybranch.core.fuzzydate import FuzzyDate
from everybranch.core.models import get_fuzzy, set_fuzzy
from everybranch.genealogy.models import Circle

from .files import ACCEPT_ATTR
from .models import ItemVisibility, MediaItem, MediaKind, Memory, Recipe, ResearchQuestion


class VisibilityMixin(forms.ModelForm):
    """Visibility with the circle choice limited to the member's own circles."""

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        circles = Circle.objects.filter(memberships__user=user) if user else Circle.objects.none()
        self.fields["circle"].queryset = circles
        self.fields["circle"].required = False
        self.fields["circle"].label = "Which circle?"
        self.fields["visibility"].label = "Who can see this?"
        self.fields["visibility"].widget = forms.RadioSelect(choices=ItemVisibility.choices)
        if not circles.exists():
            self.fields["visibility"].choices = [
                c for c in ItemVisibility.choices if c[0] != ItemVisibility.CIRCLE
            ]

    def clean(self):
        data = super().clean()
        if data.get("visibility") == ItemVisibility.CIRCLE and not data.get("circle"):
            self.add_error("circle", "Choose which circle can see it.")
        if data.get("visibility") != ItemVisibility.CIRCLE:
            data["circle"] = None
        return data


class FuzzyFieldMixin:
    """Adds a plain-text approximate date field stored as FuzzyDate columns."""

    fuzzy_prefix = "date"
    fuzzy_field = "when"

    def _init_fuzzy(self):
        if self.instance and self.instance.pk:
            fd = get_fuzzy(self.instance, self.fuzzy_prefix)
            self.fields[self.fuzzy_field].initial = fd.display() if fd.is_known else ""

    def _save_fuzzy(self, obj):
        set_fuzzy(
            obj, FuzzyDate.parse(self.cleaned_data.get(self.fuzzy_field, "")), self.fuzzy_prefix
        )


class MediaForm(FuzzyFieldMixin, VisibilityMixin):
    upload = forms.FileField(
        label="Choose a photo or scan",
        widget=forms.ClearableFileInput(attrs={"accept": ACCEPT_ATTR}),
        help_text="JPEG, PNG, GIF, WebP, TIFF or PDF, up to 25 MB. The original is kept exactly "
        "as you upload it; family members see a copy with hidden location data removed.",
    )
    when = forms.CharField(
        max_length=100, required=False, label="When was it taken or made?", help_text=DATE_HELP
    )
    where = forms.CharField(max_length=400, required=False, label="Where?")

    class Meta:
        model = MediaItem
        fields = ["kind", "title", "description", "creator", "tags", "visibility", "circle"]
        labels = {
            "kind": "What is it?",
            "title": "Caption",
            "description": "What's the story behind it?",
            "creator": "Who took it or made it?",
            "tags": "Tags",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, editing=False, **kwargs):
        super().__init__(*args, **kwargs)
        self._init_fuzzy()
        self.fields["kind"].choices = MediaKind.choices
        if editing:
            del self.fields["upload"]
        if self.instance.pk and self.instance.place:
            self.fields["where"].initial = str(self.instance.place)

    def clean_when(self):
        return clean_fuzzy(self.cleaned_data.get("when", ""))

    def apply_extras(self, obj):
        self._save_fuzzy(obj)
        obj.place = resolve_place(self.cleaned_data.get("where", ""))


class MemoryForm(FuzzyFieldMixin, VisibilityMixin):
    fuzzy_prefix = "period"
    when = forms.CharField(
        required=False,
        label="When was this?",
        help_text="A year, a decade (“the 1960s”) or “about 1955” is fine.",
    )

    class Meta:
        model = Memory
        fields = ["kind", "title", "body", "visibility", "circle"]
        labels = {
            "kind": "Is this…",
            "title": "Give it a title",
            "body": "Tell it in your own words",
        }
        widgets = {"body": forms.Textarea(attrs={"rows": 12}), "kind": forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._init_fuzzy()

    def clean_when(self):
        return clean_fuzzy(self.cleaned_data.get("when", ""))

    def apply_extras(self, obj):
        self._save_fuzzy(obj)


class RecipeForm(VisibilityMixin):
    class Meta:
        model = Recipe
        fields = [
            "title",
            "description",
            "credited_text",
            "ingredients",
            "instructions",
            "prep_time",
            "cook_time",
            "servings",
            "category",
            "story",
            "notes",
            "tags",
            "visibility",
            "circle",
        ]
        labels = {
            "title": "Recipe name",
            "description": "A sentence about it",
            "credited_text": "Whose recipe is it?",
            "ingredients": "Ingredients",
            "instructions": "How to make it",
            "prep_time": "Preparation time",
            "cook_time": "Cooking time",
            "servings": "Serves / makes",
            "category": "Kind of dish",
            "story": "The story behind it",
            "notes": "Notes and variations",
        }
        help_texts = {
            "credited_text": "e.g. “Grandma Rose”. You can link them to their life "
            "page after saving.",
            "ingredients": "One per line, written however the original says it.",
            "instructions": "Leave a blank line between steps.",
        }
        widgets = {
            "ingredients": forms.Textarea(attrs={"rows": 8}),
            "instructions": forms.Textarea(attrs={"rows": 10}),
            "story": forms.Textarea(attrs={"rows": 4}),
            "notes": forms.Textarea(attrs={"rows": 3}),
            "description": forms.Textarea(attrs={"rows": 2}),
        }

    def apply_extras(self, obj):
        pass


class QuestionForm(VisibilityMixin):
    class Meta:
        model = ResearchQuestion
        fields = ["title", "description", "visibility", "circle"]
        labels = {"title": "What's the mystery?", "description": "What do we know so far?"}
        widgets = {"description": forms.Textarea(attrs={"rows": 6})}

    def apply_extras(self, obj):
        pass


class QuestionStatusForm(forms.ModelForm):
    class Meta:
        model = ResearchQuestion
        fields = ["status", "resolution"]
        labels = {"resolution": "What did we find out?"}
        widgets = {"resolution": forms.Textarea(attrs={"rows": 3})}


class CommentForm(forms.Form):
    body = forms.CharField(
        label="Add a comment", widget=forms.Textarea(attrs={"rows": 3}), max_length=5000
    )


class ReportForm(forms.Form):
    reason = forms.CharField(
        label="What's wrong?",
        widget=forms.Textarea(attrs={"rows": 3}),
        max_length=2000,
        help_text="For example: it's wrong, it's unkind, or it shares something private about "
        "a living person. Only moderators see reports.",
    )


class TagForm(forms.Form):
    person = forms.UUIDField(required=False, widget=forms.HiddenInput)
    label = forms.CharField(
        max_length=200,
        required=False,
        label="Or describe them",
        help_text="If you don't know who it is: “man in uniform, left”",
    )
    position = forms.CharField(
        max_length=100, required=False, label="Where are they in the picture?"
    )

    def clean(self):
        data = super().clean()
        if not data.get("person") and not data.get("label"):
            raise forms.ValidationError("Choose a person or describe them.")
        return data
