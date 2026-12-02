from django.urls import path

from . import views

app_name = "errors"

urlpatterns = [
    path("", views.error_log, name="log"),
    path("<str:code>/", views.error_detail, name="detail"),
    path("<str:code>/fixed/", views.resolve, name="resolve"),
]
