from django.conf import settings

from .navigation import build_navigation


def site(request):
    return {
        "nav": build_navigation(request),
        "demo_notice": settings.DEMO_NOTICE,
        "everybranch_env": settings.EVERYBRANCH_ENV,
    }
