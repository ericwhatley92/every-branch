from django.urls import path

from . import views

app_name = "devtools"

urlpatterns = [
    path("", views.index, name="index"),
    path("switch/", views.switch_user, name="switch_user"),
    path("inbox/", views.inbox, name="inbox"),
    path("inbox/<uuid:pk>/", views.inbox_detail, name="inbox_detail"),
    path("reset/", views.reset, name="reset"),
]
