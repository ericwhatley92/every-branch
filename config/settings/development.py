"""Local development. Includes dev-only tools (toolbar, inbox, account switching, data reset)."""

import copy

from .base import *  # noqa: F403
from .base import INSTALLED_APPS, TEMPLATES, env

EVERYBRANCH_ENV = "development"
DEMO_NOTICE = True
DEBUG = True
SECRET_KEY = env("SECRET_KEY", "dev-only-insecure-secret-key")
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "0.0.0.0", "[::1]"]  # noqa: S104 (local Docker only)

INSTALLED_APPS = [*INSTALLED_APPS, "everybranch.devtools"]

TEMPLATES = copy.deepcopy(TEMPLATES)
TEMPLATES[0]["OPTIONS"]["context_processors"].append(
    "everybranch.devtools.context_processors.dev_toolbar"
)

# Static files change without their URLs changing in development, so browsers would keep old
# copies; add each file's modified time to its URL instead.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "everybranch.devtools.storage.VersionedStaticFilesStorage"},
}
