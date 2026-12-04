from django import forms
from django.contrib.auth import password_validation

from everybranch.genealogy.models import Circle
from everybranch.policy import Role

from .models import SiteSettings


class AccessRequestForm(forms.Form):
    name = forms.CharField(label="Your name", max_length=200)
    email = forms.EmailField(label="Your email address")
    connection = forms.CharField(
        label="How are you connected to the family?",
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="For example: “I'm Linda Hale's daughter” or “I married into the Okafor family”.",
    )
    known_relatives = forms.CharField(
        label="Relatives or branches you know of (optional)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    other = forms.CharField(
        label="Anything else? (optional)", required=False, widget=forms.Textarea(attrs={"rows": 2})
    )
    # Honeypot: real people never see or fill this.
    website = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"})
    )


class JoinForm(forms.Form):
    display_name = forms.CharField(label="Your name, as relatives will see it", max_length=150)
    email = forms.EmailField(
        label="Your email address", required=False, help_text="You'll use this to sign in."
    )
    password1 = forms.CharField(
        label="Choose a password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="At least 10 characters. A short phrase is easy to remember.",
    )
    password2 = forms.CharField(
        label="Type it again", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )

    def __init__(self, *args, email_known=False, **kwargs):
        super().__init__(*args, **kwargs)
        if email_known:
            del self.fields["email"]

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords don't match.")
        if p1:
            try:
                password_validation.validate_password(p1)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)
        return data


class SharedJoinForm(JoinForm):
    """Joining through a shared link: we don't know who they are, so they tell us."""

    relationship = forms.CharField(
        label="How are you related to the family?",
        max_length=300,
        help_text="For example: “Linda Hale's daughter” or “I married into the Okafor family”.",
    )
    # Honeypot: real people never see or fill this.
    website = forms.CharField(
        required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"})
    )

    field_order = ["display_name", "relationship", "email", "password1", "password2", "website"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.fields[
            "email"
        ].help_text = "You'll use this to sign in. We'll email you to confirm it."


class SharedLinkForm(forms.Form):
    duration = forms.ChoiceField(
        label="How long should it work?",
        choices=[
            ("1h", "1 hour"),
            ("24h", "24 hours (recommended)"),
            ("7d", "7 days"),
        ],
        initial="24h",
    )
    max_uses = forms.IntegerField(
        label="How many people can use it?",
        initial=10,
        min_value=1,
        max_value=50,
        help_text="Once this many people have used it, it stops working.",
    )


class MemberInviteForm(forms.Form):
    name = forms.CharField(label="Who are you inviting?", max_length=200)
    relationship = forms.CharField(
        label="How are they related to you?",
        required=False,
        help_text="e.g. “my cousin”, “Grandma Ruth's sister”",
    )
    email = forms.EmailField(
        label="Their email address (optional)",
        required=False,
        help_text="If you add it, we'll email the invitation too. Either way "
        "you'll get a message to copy and send yourself.",
    )
    circles = forms.ModelMultipleChoiceField(
        queryset=Circle.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Which family circles should they join?",
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["circles"].queryset = Circle.objects.filter(memberships__user=user)


class AdminInviteForm(forms.Form):
    name = forms.CharField(max_length=200)
    email = forms.EmailField()
    roles = forms.MultipleChoiceField(
        choices=Role.choices, initial=[Role.MEMBER], widget=forms.CheckboxSelectMultiple
    )
    circles = forms.ModelMultipleChoiceField(
        queryset=Circle.objects.all(), required=False, widget=forms.CheckboxSelectMultiple
    )


class SettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = [
            "family_name",
            "invitation_days",
            "member_invites_need_approval",
            "max_open_member_invites",
            "shared_links_enabled",
        ]


class CircleForm(forms.ModelForm):
    class Meta:
        model = Circle
        fields = ["name", "slug", "description", "include_partners", "covers_everyone"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}
