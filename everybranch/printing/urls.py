from django.urls import path

from . import views

app_name = "printing"

urlpatterns = [
    path("family/print/", views.print_center, name="center"),
    path("family/print/<uuid:pk>/download/", views.download, name="download"),
    path("editorial/archive/", views.archive, name="archive"),
    path("editorial/archive/start/", views.archive_start, name="archive_start"),
]
