"""``{% help_link "adding-relatives" %}`` — a small "Help: <guide title>" link to a guide.

An unknown guide name raises an error, so a renamed guide can't leave dead help links."""

from django import template
from django.urls import reverse
from django.utils.html import format_html

from everybranch.handbook import guides

register = template.Library()


@register.simple_tag
def help_link(slug: str):
    guide = guides.get(slug)
    if guide is None:
        raise template.TemplateSyntaxError(f"No help guide named {slug!r}")
    return format_html(
        '<p class="help-link"><a href="{}">Help: {}</a></p>',
        reverse("handbook:guide", args=[slug]),
        guide.title,
    )
