"""``{% help_link "adding-relatives" %}`` — a small "Help: <guide title>" link to a guide.

An unknown guide name raises an error, so a renamed guide can't leave dead help links. Editor's
Desk guides are only linked for people who can read them (e.g. a steward who isn't an editor
sees no link to the administrators' guide on the circles page)."""

from django import template
from django.urls import reverse
from django.utils.html import format_html

from everybranch.handbook import guides
from everybranch.policy import has_any_cap
from everybranch.policy.capabilities import EDITORIAL_CAPS

register = template.Library()


@register.simple_tag(takes_context=True)
def help_link(context, slug: str):
    guide = guides.get(slug)
    if guide is None:
        raise template.TemplateSyntaxError(f"No help guide named {slug!r}")
    request = context.get("request")
    user = getattr(request, "user", None) if request else context.get("user")
    if guide.audience == "editors" and not has_any_cap(user, EDITORIAL_CAPS):
        return ""
    return format_html(
        '<p class="help-link"><a href="{}">Help: {}</a></p>',
        reverse("handbook:guide", args=[slug]),
        guide.title,
    )
