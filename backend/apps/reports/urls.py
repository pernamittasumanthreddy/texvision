"""Reports URL routes."""

from django.urls import path

from apps.reports.views import DownloadReportView, GenerateReportView, ReportListView

urlpatterns = [
    path("", ReportListView.as_view(), name="reports-list"),
    path("generate/", GenerateReportView.as_view(), name="reports-generate"),
    path("<int:pk>/download/", DownloadReportView.as_view(), name="reports-download"),
]
