"""Inspections API URL routes."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.inspections.views import InspectionViewSet, SeverityThresholdConfigView

router = DefaultRouter()
router.register("", InspectionViewSet, basename="inspection")

urlpatterns = [
    path("severity-config/", SeverityThresholdConfigView.as_view(), name="severity-config"),
    path("", include(router.urls)),
]
