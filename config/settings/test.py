"""Automated tests. Dev tools are installed so they can be tested; fast hashing for speed."""

import copy

from .base import *  # noqa: F403
from .base import INSTALLED_APPS, TEMPLATES

EVERYBRANCH_ENV = "test"
DEMO_NOTICE = True
DEBUG = False
SECRET_KEY = "test-only-secret-key-not-for-real-use"  # noqa: S105
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]

INSTALLED_APPS = [*INSTALLED_APPS, "everybranch.devtools"]

TEMPLATES = copy.deepcopy(TEMPLATES)
TEMPLATES[0]["OPTIONS"]["context_processors"].append(
    "everybranch.devtools.context_processors.dev_toolbar"
)

# Speed: hashing cost is irrelevant to test behaviour. Production hashing is asserted separately.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
