"""Development-only static file storage."""

import os

from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import StaticFilesStorage


class VersionedStaticFilesStorage(StaticFilesStorage):
    """Add the file's modified time to static URLs during development.

    The dev server doesn't hash file names, so after a logo, stylesheet or script changes
    the browser would keep showing its cached copy. A changed file gets a new URL instead.
    Production uses whitenoise's hashed names.
    """

    def url(self, name):
        url = super().url(name)
        path = finders.find(name)
        if isinstance(path, str) and os.path.exists(path):
            url += f"?v={int(os.path.getmtime(path))}"
        return url
