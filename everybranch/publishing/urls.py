from django.urls import path

from . import views

app_name = "publishing"

urlpatterns = [
    path("family/articles/", views.article_list, name="articles"),
    path("family/articles/add/", views.article_edit, name="article_add"),
    path("family/articles/<uuid:pk>/", views.article_detail, name="article"),
    path("family/articles/<uuid:pk>/edit/", views.article_edit, name="article_edit"),
    path("family/articles/<uuid:pk>/links/", views.article_links, name="article_links"),
    path(
        "family/publish/<str:kind>/<uuid:target_id>/", views.request_publish, name="request_publish"
    ),
    path("editorial/publishing/", views.desk, name="desk"),
    path("editorial/publishing/<uuid:pk>/", views.request_detail, name="request"),
    path("editorial/publishing/live/<int:pk>/unpublish/", views.unpublish, name="unpublish"),
]

public_urlpatterns = [
    path("history/", views.public_history, name="history"),
    path("history/<slug:slug>/", views.public_person, name="person"),
    path("stories/", views.public_article_list, name="articles"),
    path("stories/<slug:slug>/", views.public_article, name="article"),
    path("kitchen/", views.public_recipe_list, name="recipes"),
    path("kitchen/<slug:slug>/", views.public_recipe, name="recipe"),
    path(
        "kitchen/<slug:slug>/print/", views.public_recipe, {"printable": True}, name="recipe_print"
    ),
    path("photos/<slug:slug>/", views.public_photo, name="photo"),
    path("public-media/<int:pk>/", views.public_image, name="image"),
    path("search/", views.public_search, name="search"),
    path("sitemap.xml", views.sitemap, name="sitemap"),
    path("robots.txt", views.robots, name="robots"),
]
