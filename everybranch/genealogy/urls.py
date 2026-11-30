from django.urls import path

from . import branch_admin, import_views, merge_views, views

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
    path("editorial/import/", import_views.imports, name="imports"),
    path("editorial/import/<uuid:pk>/", import_views.import_detail, name="import_detail"),
    path("editorial/import/<uuid:pk>/run/", import_views.import_run, name="import_run"),
    path("editorial/import/<uuid:pk>/undo/", import_views.import_undo, name="import_undo"),
    path("editorial/duplicates/", merge_views.duplicates, name="duplicates"),
    path("editorial/duplicates/merge/", merge_views.compare, name="merge_compare"),
    path("editorial/duplicates/merge/run/", merge_views.do_merge, name="merge_run"),
    path("editorial/duplicates/different/", merge_views.dismiss, name="duplicate_dismiss"),
    path("editorial/duplicates/undo/<uuid:pk>/", merge_views.undo_merge, name="merge_undo"),
]
