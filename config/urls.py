from django.conf import settings
from django.urls import include, path

urlpatterns = [
    path("", include("everybranch.home.urls")),
    path("", include("everybranch.accounts.urls")),
    path("", include("everybranch.genealogy.urls")),
    path("", include("everybranch.contributions.urls")),
    path("", include("everybranch.scrapbook.urls")),
    path("", include("everybranch.membership.urls")),
    path("", include("everybranch.publishing.urls")),
    path("", include("everybranch.publishing.public_urls")),
    path("", include("everybranch.printing.urls")),
    path("", include("everybranch.handbook.urls")),
    path("editorial/audit/", include("everybranch.audit.urls")),
    path("editorial/errors/", include("everybranch.errors.urls")),
]

if "everybranch.devtools" in settings.INSTALLED_APPS:
    urlpatterns.append(path("__dev__/", include("everybranch.devtools.urls")))

handler500 = "everybranch.errors.views.server_error"
