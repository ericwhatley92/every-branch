"""Privacy and accessibility pages are public and linked from every page."""

import pytest
from django.urls import reverse


@pytest.mark.parametrize(
    ("name", "heading"),
    [("home:privacy", "<h1>Privacy</h1>"), ("home:accessibility", "<h1>Accessibility</h1>")],
)
def test_policy_pages_are_public(client, db, name, heading):
    content = client.get(reverse(name)).content.decode()
    assert heading in content
    assert "Last updated" in content


def test_footer_links_to_both_policies(client, db):
    content = client.get(reverse("home:about")).content.decode()
    assert f'href="{reverse("home:privacy")}"' in content
    assert f'href="{reverse("home:accessibility")}"' in content
