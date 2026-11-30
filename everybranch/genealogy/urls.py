from django.urls import path

from . import branch_admin, views

app_name = "genealogy"

urlpatterns = [
    path("family/people/", views.directory, name="directory"),
    path("family/people/<uuid:pk>/", views.person_detail, name="person"),
    path("family/tree/", views.tree, name="tree"),
    path("family/how-are-we-related/", views.relationship_view, name="relationship"),
    path("family/branches/", views.branch_list, name="branches"),
    path("family/branches/<slug:slug>/", views.branch_detail, name="branch"),
    # Editor's Desk: family historians manage branches.
    path("editorial/branches/", branch_admin.manage, name="branch_manage"),
    path("editorial/branches/new/", branch_admin.edit, name="branch_new"),
    path("editorial/branches/<uuid:pk>/", branch_admin.edit, name="branch_edit"),
    path("editorial/branches/<uuid:pk>/delete/", branch_admin.delete, name="branch_delete"),
]
