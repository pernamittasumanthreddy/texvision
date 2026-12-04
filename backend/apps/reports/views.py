"""REST API views for listing, generating, and downloading inspection reports."""

from __future__ import annotations

from pathlib import Path

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.inspections.models import Inspection
from apps.reports.models import InspectionReport
from apps.reports.serializers import GenerateReportRequestSerializer, InspectionReportSerializer
from apps.reports.services import generate_inspection_report
from apps.users.services import log_user_activity


class ReportListView(generics.ListAPIView):
    """GET /api/reports/ - List generated inspection reports."""

    queryset = InspectionReport.objects.select_related("generated_by", "inspection").all()
    serializer_class = InspectionReportSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["report_format", "scope"]
    search_fields = ["report_code", "title", "inspection__inspection_code"]


class GenerateReportView(APIView):
    """POST /api/reports/generate/ - Generate a PDF or CSV report for single or batch inspections."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = GenerateReportRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        scope = data["scope"]
        inspection = None
        inspections = None

        if scope == InspectionReport.SCOPE_SINGLE:
            ins_id = data.get("inspection_id")
            if not ins_id:
                return Response({"detail": "inspection_id is required for SINGLE scope."}, status=400)
            inspection = get_object_or_404(
                Inspection.objects.select_related("predicted_category", "model_version").prefetch_related("detections"),
                pk=ins_id,
            )
        else:
            qs = Inspection.objects.select_related("predicted_category", "model_version").prefetch_related("detections").all()
            q_status = data.get("quality_status")
            if q_status:
                qs = qs.filter(quality_status=q_status)
            inspections = list(qs[: data["limit"]])
            if not inspections:
                return Response({"detail": "No matching inspections found for batch report."}, status=400)

        report = generate_inspection_report(
            report_format=data["report_format"],
            scope=scope,
            user=request.user,
            title=data.get("title", ""),
            inspection=inspection,
            inspections=inspections,
        )
        log_user_activity(
            request.user,
            "REPORT_GENERATED",
            "InspectionReport",
            report.id,
            {"report_code": report.report_code, "format": report.report_format, "scope": report.scope},
            request,
        )
        return Response(
            InspectionReportSerializer(report, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class DownloadReportView(APIView):
    """GET /api/reports/{id}/download/ - Stream generated PDF or CSV report."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk: int):
        report = get_object_or_404(InspectionReport, pk=pk)
        path = Path(report.file_path)
        if not path.exists():
            return Response({"detail": "Report file no longer exists on disk."}, status=404)
        content_type = "application/pdf" if report.report_format == "PDF" else "text/csv"
        return FileResponse(
            open(path, "rb"),
            as_attachment=True,
            filename=path.name,
            content_type=content_type,
        )
