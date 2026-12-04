"""Analytics URL routes."""

from django.urls import path

from apps.analytics.views import (
    DashboardAnalyticsView,
    DefectAnalyticsView,
    LoomFabricAnalyticsView,
    TrendAnalyticsView,
)

urlpatterns = [
    path("dashboard/", DashboardAnalyticsView.as_view(), name="analytics-dashboard"),
    path("defects/", DefectAnalyticsView.as_view(), name="analytics-defects"),
    path("trends/", TrendAnalyticsView.as_view(), name="analytics-trends"),
    path("looms/", LoomFabricAnalyticsView.as_view(), name="analytics-looms"),
]
