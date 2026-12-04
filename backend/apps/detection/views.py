"""AI detection & defect category REST API views."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.permissions import IsAdminOrReadOnly, IsInspectorOrAdmin
from apps.detection.models import DefectCategory
from apps.detection.serializers import (
    DefectCategorySerializer,
    PredictBatchUploadSerializer,
    PredictUploadSerializer,
)
from apps.detection.services import execute_inspection_inference
from apps.inspections.models import Inspection
from apps.inspections.serializers import InspectionDetailSerializer
from apps.users.services import log_user_activity


class DefectCategoryViewSet(viewsets.ModelViewSet):
    """CRUD for textile defect categories (Admin write, authenticated read)."""

    queryset = DefectCategory.objects.all()
    serializer_class = DefectCategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    pagination_class = None
    filterset_fields = ["is_active", "is_defect_free"]
    search_fields = ["name", "description"]


class PredictView(APIView):
    """POST /api/detection/predict/ - Upload fabric image and run full AI defect inference."""

    permission_classes = [IsInspectorOrAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = PredictUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        inspection = Inspection.objects.create(
            inspector=request.user,
            original_image=data["image"],
            batch_id=data.get("batch_id", ""),
            fabric_type=data.get("fabric_type", "Woven Cotton"),
            loom_id=data.get("loom_id", ""),
            notes=data.get("notes", ""),
        )

        execute_inspection_inference(
            inspection,
            model_version_id=data.get("model_version_id"),
        )
        inspection.refresh_from_db()

        log_user_activity(
            request.user,
            "AI_DETECTION_EXECUTED",
            "Inspection",
            inspection.id,
            {
                "inspection_code": inspection.inspection_code,
                "quality_status": inspection.quality_status,
                "severity_level": inspection.severity_level,
            },
            request,
        )

        return Response(
            InspectionDetailSerializer(inspection, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class PredictBatchView(APIView):
    """POST /api/detection/predict-batch/ - Upload multiple fabric images and run batch AI inspection."""

    permission_classes = [IsInspectorOrAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        files = request.FILES.getlist("images")
        payload = {
            "images": files,
            "batch_id": request.data.get("batch_id", ""),
            "fabric_type": request.data.get("fabric_type", "Woven Cotton"),
            "loom_id": request.data.get("loom_id", ""),
            "notes": request.data.get("notes", ""),
            "model_version_id": request.data.get("model_version_id") or None,
        }
        serializer = PredictBatchUploadSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        results = []
        for img in data["images"]:
            inspection = Inspection.objects.create(
                inspector=request.user,
                original_image=img,
                batch_id=data.get("batch_id", ""),
                fabric_type=data.get("fabric_type", "Woven Cotton"),
                loom_id=data.get("loom_id", ""),
                notes=data.get("notes", ""),
            )
            execute_inspection_inference(inspection, model_version_id=data.get("model_version_id"))
            inspection.refresh_from_db()
            results.append(inspection)

        summary = {
            "total": len(results),
            "pass_count": sum(1 for r in results if r.quality_status == Inspection.STATUS_PASS),
            "warning_count": sum(1 for r in results if r.quality_status == Inspection.STATUS_WARNING),
            "fail_count": sum(1 for r in results if r.quality_status == Inspection.STATUS_FAIL),
            "pending_count": sum(1 for r in results if r.quality_status == Inspection.STATUS_PENDING),
        }
        log_user_activity(
            request.user,
            "BATCH_DETECTION_EXECUTED",
            "Inspection",
            "",
            {"batch_id": data.get("batch_id", ""), **summary},
            request,
        )
        return Response(
            {
                "summary": summary,
                "inspections": InspectionDetailSerializer(results, many=True, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


class DetectionResultView(APIView):
    """GET /api/detection/results/{id}/ - Retrieve detailed detection output for an inspection."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk: str):
        if pk.isdigit():
            inspection = get_object_or_404(
                Inspection.objects.select_related("predicted_category", "model_version", "inspector").prefetch_related("detections"),
                pk=int(pk),
            )
        else:
            inspection = get_object_or_404(
                Inspection.objects.select_related("predicted_category", "model_version", "inspector").prefetch_related("detections"),
                inspection_code=pk,
            )
        return Response(InspectionDetailSerializer(inspection, context={"request": request}).data)
