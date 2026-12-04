"""Users URL routes."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.users.views import (
    RoleListView,
    UserActivityExportCSVView,
    UserActivityListView,
    UserManagementViewSet,
)

router = DefaultRouter()
router.register("", UserManagementViewSet, basename="user-manage")

urlpatterns = [
    path("roles/", RoleListView.as_view(), name="user-roles"),
    path("activity/", UserActivityListView.as_view(), name="user-activity"),
    path("activity/export/", UserActivityExportCSVView.as_view(), name="user-activity-export"),
    path("", include(router.urls)),
]
