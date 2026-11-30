from django.urls import path

from . import views

app_name = "handbook"

urlpatterns = [
    path("family/help/", views.index, name="index"),
    path("family/help/who-can-do-what/", views.roles, name="roles"),
    path("family/help/wiki/new/", views.wiki_edit, name="wiki_new"),
    path("family/help/wiki/<slug:slug>/", views.wiki_page, name="wiki_page"),
    path("family/help/wiki/<slug:slug>/edit/", views.wiki_edit, name="wiki_edit"),
    path("family/help/wiki/<slug:slug>/history/", views.wiki_history, name="wiki_history"),
    path("family/help/<slug:slug>/", views.guide, name="guide"),
]
