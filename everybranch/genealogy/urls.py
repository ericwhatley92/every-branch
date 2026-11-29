from django.urls import path

from . import views

app_name = "genealogy"

urlpatterns = [
    path("people/", views.directory, name="directory"),
    path("people/<uuid:pk>/", views.person_detail, name="person"),
    path("tree/", views.tree, name="tree"),
    path("branches/", views.branch_list, name="branches"),
    path("branches/<slug:slug>/", views.branch_detail, name="branch"),
]
