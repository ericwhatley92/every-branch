from django.urls import path

from . import views

app_name = "membership"

urlpatterns = [
    path("request-access/", views.request_access, name="request_access"),
    path("request-access/thank-you/", views.request_received, name="request_received"),
    path("join/group/<str:token>/", views.join_shared, name="join_shared"),
    path("join/confirm/<str:token>/", views.join_confirm, name="join_confirm"),
    path("join/<str:token>/", views.join, name="join"),
    path("family/invite/", views.invite, name="invite"),
    path("family/invite/share/", views.share_link, name="share_link"),
    path(
        "family/invite/share/<uuid:pk>/cancel/",
        views.shared_link_cancel,
        name="shared_link_cancel",
    ),
    path(
        "family/invite/<uuid:pk>/<str:action>/", views.invitation_action, name="invitation_action"
    ),
    path("family/people/<uuid:person_id>/this-is-me/", views.this_is_me, name="this_is_me"),
    path("family/circles/", views.circles, name="circles"),
    path("family/circles/approve/<uuid:pk>/", views.approve_pending, name="approve_pending"),
    path("editorial/access-requests/", views.admin_requests, name="admin_requests"),
    path("editorial/access-requests/<uuid:pk>/", views.admin_request_detail, name="admin_request"),
    path("editorial/link-requests/<int:pk>/", views.admin_link_decision, name="admin_link"),
    path("editorial/invitations/", views.admin_invitations, name="admin_invitations"),
    path("editorial/members/", views.admin_members, name="admin_members"),
    path("editorial/members/<uuid:pk>/", views.admin_member_detail, name="admin_member"),
    path("editorial/circles/new/", views.circle_edit, name="circle_new"),
    path("editorial/circles/<uuid:pk>/", views.circle_edit, name="circle_edit"),
    path("editorial/settings/", views.settings_view, name="settings"),
]
