"""Detection API URL routes."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.detection.views import DefectCategoryViewSet, DetectionResultView, PredictView

router = DefaultRouter()
router.register("categories", DefectCategoryViewSet, basename="defect-category")

urlpatterns = [
    path("predict/", PredictView.as_view(), name="detection-predict"),
    path("results/<str:pk>/", DetectionResultView.as_view(), name="detection-result"),
    path("", include(router.urls)),
]
