from django.urls import path

from . import views

app_name = "scrapbook"

SECTION_KEYS = ("album", "stories", "kitchen", "mysteries")

urlpatterns = [
    path("family/files/<uuid:pk>/<str:variant>/", views.file, name="file"),
    path("family/kitchen/<uuid:pk>/print/", views.recipe_print, name="recipe_print"),
    path("family/album/<uuid:pk>/describe/", views.describe_unknown, name="describe_unknown"),
    path("family/album/tag/<int:tag_id>/<str:action>/", views.tag_action, name="tag_action"),
    path("family/mysteries/<uuid:pk>/status/", views.question_status, name="question_status"),
    path("family/comments/<int:comment_id>/edit/", views.comment_edit, name="comment_edit"),
    path("editorial/moderation/", views.moderation, name="moderation"),
    path(
        "editorial/moderation/report/<int:report_id>/",
        views.moderation_report,
        name="moderation_report",
    ),
    path(
        "editorial/moderation/comment/<int:comment_id>/",
        views.moderation_comment,
        name="moderation_comment",
    ),
]

for key in SECTION_KEYS:
    urlpatterns += [
        path(f"family/{key}/", views.item_list, {"section": key}, name=f"{key}_list"),
        path(f"family/{key}/add/", views.item_create, {"section": key}, name=f"{key}_add"),
        path(f"family/{key}/<uuid:pk>/", views.item_detail, {"section": key}, name=f"{key}_detail"),
        path(
            f"family/{key}/<uuid:pk>/edit/", views.item_edit, {"section": key}, name=f"{key}_edit"
        ),
        path(
            f"family/{key}/<uuid:pk>/people/",
            views.link_person,
            {"section": key},
            name=f"{key}_people",
        ),
        path(
            f"family/{key}/<uuid:pk>/comment/",
            views.comment_add,
            {"section": key},
            name=f"{key}_comment",
        ),
        path(
            f"family/{key}/<uuid:pk>/report/", views.report, {"section": key}, name=f"{key}_report"
        ),
        path(
            f"family/{key}/<uuid:pk>/report/<int:comment_id>/",
            views.report,
            {"section": key},
            name=f"{key}_report_comment",
        ),
        path(
            f"family/{key}/<uuid:pk>/moderate/",
            views.moderation_toggle,
            {"section": key},
            name=f"{key}_moderate",
        ),
    ]
