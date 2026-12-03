from django.urls import path

from . import views

app_name = "contributions"

urlpatterns = [
    path("family/contribute/", views.add_to_book, name="add_to_book"),
    path("family/contribute/new/", views.add_person, name="add_person"),
    path("family/contribute/<uuid:pk>/detail/", views.suggest_fact, name="suggest_fact"),
    path("family/contribute/<uuid:pk>/relative/", views.add_relative, name="add_relative"),
    path("family/contribute/<uuid:pk>/connect/", views.connect, name="connect"),
    path("family/contribute/<uuid:pk>/quick-add/", views.quick_add, name="quick_add"),
    path("family/contribute/<uuid:pk>/quick-edit/", views.quick_edit, name="quick_edit"),
    path("family/contribute/<uuid:pk>/name/", views.add_name, name="add_name"),
    path("family/contribute/<uuid:pk>/name/fix/", views.correct_name, name="correct_name"),
    path(
        "family/contribute/<uuid:pk>/name/fix/<int:name_id>/",
        views.correct_name,
        name="correct_name",
    ),
    path("family/contribute/<uuid:pk>/source/", views.add_source, name="add_source"),
    path("family/contributions/", views.my_contributions, name="mine"),
    path("family/contributions/<uuid:pk>/", views.detail, name="detail"),
    path("family/contributions/<uuid:pk>/act/", views.act, name="act"),
    path("editorial/review/", views.review_queue, name="queue"),
]
