from django.apps import AppConfig
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

ALLOWED_ENVIRONMENTS = frozenset({"development", "test"})


class DevtoolsConfig(AppConfig):
    name = "everybranch.devtools"
    label = "devtools"
    verbose_name = "Development tools"

    def ready(self):
        if settings.EVERYBRANCH_ENV not in ALLOWED_ENVIRONMENTS:
            raise ImproperlyConfigured(
                "everybranch.devtools may only be installed in development or test."
            )
