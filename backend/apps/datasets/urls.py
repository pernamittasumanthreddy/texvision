"""Datasets API URL routes."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.datasets.views import FabricDatasetViewSet

router = DefaultRouter()
router.register("", FabricDatasetViewSet, basename="dataset")

urlpatterns = [
    path("", include(router.urls)),
]
