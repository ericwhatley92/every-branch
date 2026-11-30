import os

import pytest
from django.core.management import call_command

# Playwright's sync API runs an event loop in the test thread; Django's ORM calls from that
# thread are safe here because nothing else is running concurrently in it.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


@pytest.fixture
def seeded_site(live_server, transactional_db, settings):
    settings.EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"
    settings.SITE_URL = live_server.url  # links in emails point at the test server
    from everybranch.accounts.models import User

    if not User.objects.filter(email="admin@example.test").exists():
        call_command("seed", dataset="minimal", verbosity=0)
    return live_server.url
