"""REST API views for inspection history, creation, filtering, and severity configuration."""

from __future__ import annotations

import django_filters
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.models import UserRole
from apps.authentication.permissions import IsInspectorWriteOrAuthenticatedRead
from apps.detection.services import execute_inspection_inference
from apps.inspections.models import Inspection, SeverityThresholdConfig
from apps.inspections.serializers import (
    InspectionCreateSerializer,
    InspectionDetailSerializer,
    InspectionListSerializer,
    SeverityThresholdConfigSerializer,
)
from apps.users.services import log_user_activity


class InspectionFilter(django_filters.FilterSet):
    date_from = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")
    defect_type = django_filters.CharFilter(field_name="predicted_category__slug", lookup_expr="iexact")

    class Meta:
        model = Inspection
        fields = ["quality_status", "severity_level", "predicted_category", "batch_id", "processing_status"]


class InspectionViewSet(viewsets.ModelViewSet):
    """List, create, inspect, filter, re-run, and delete textile quality inspections."""

    queryset = Inspection.objects.select_related("inspector", "predicted_category", "model_version").prefetch_related("detections").all()
    permission_classes = [IsInspectorWriteOrAuthenticatedRead]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_class = InspectionFilter
    search_fields = ["inspection_code", "batch_id", "fabric_type", "loom_id", "predicted_category__name"]
    ordering_fields = ["created_at", "confidence_score", "defect_area_percentage", "severity_score"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return InspectionDetailSerializer
        if self.action == "create":
            return InspectionCreateSerializer
        return InspectionListSerializer

    def create(self, request, *args, **kwargs):
        serializer = InspectionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        inspection = Inspection.objects.create(
            inspector=request.user,
            original_image=data["resolved_image"],
            batch_id=data.get("batch_id", ""),
            fabric_type=data.get("fabric_type", "Woven Cotton"),
            loom_id=data.get("loom_id", ""),
            notes=data.get("notes", ""),
        )
        execute_inspection_inference(inspection, model_version_id=data.get("model_version_id"))
        inspection.refresh_from_db()

        log_user_activity(
            request.user,
            "INSPECTION_CREATED",
            "Inspection",
            inspection.id,
            {"inspection_code": inspection.inspection_code, "quality_status": inspection.quality_status},
            request,
        )
        return Response(
            InspectionDetailSerializer(inspection, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def perform_destroy(self, instance):
        code = instance.inspection_code
        ins_id = instance.id
        instance.delete()
        log_user_activity(
            self.request.user,
            "INSPECTION_DELETED",
            "Inspection",
            ins_id,
            {"inspection_code": code},
            self.request,
        )

    @action(detail=True, methods=["post"])
    def reinspect(self, request, pk=None):
        """Re-run inference on an existing inspection image with optional model_version_id."""
        inspection = self.get_object()
        model_version_id = request.data.get("model_version_id")
        execute_inspection_inference(inspection, model_version_id=model_version_id)
        inspection.refresh_from_db()
        log_user_activity(
            request.user,
            "INSPECTION_REEXECUTED",
            "Inspection",
            inspection.id,
            {"inspection_code": inspection.inspection_code, "quality_status": inspection.quality_status},
            request,
        )
        return Response(InspectionDetailSerializer(inspection, context={"request": request}).data)


class SeverityThresholdConfigView(APIView):
    """GET/PUT /api/inspections/severity-config/ - Read or update configurable severity thresholds."""

    permission_classes = [permissions.IsAuthenticated]

    def _get_or_create_active(self) -> SeverityThresholdConfig:
        cfg = SeverityThresholdConfig.objects.filter(is_active=True).order_by("-updated_at").first()
        if cfg is None:
            cfg = SeverityThresholdConfig.objects.create(name="Default Industrial Thresholds", is_active=True)
        return cfg

    def get(self, request):
        cfg = self._get_or_create_active()
        return Response(SeverityThresholdConfigSerializer(cfg).data)

    def put(self, request):
        if not request.user.has_role(UserRole.ADMIN, UserRole.PRODUCTION_MANAGER):
            return Response(
                {"detail": "Only Administrators or Production Managers can update severity thresholds."},
                status=status.HTTP_403_FORBIDDEN,
            )
        cfg = self._get_or_create_active()
        serializer = SeverityThresholdConfigSerializer(cfg, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user, is_active=True)
        log_user_activity(
            request.user,
            "SEVERITY_THRESHOLDS_UPDATED",
            "SeverityThresholdConfig",
            cfg.id,
            serializer.data,
            request,
        )
        return Response(serializer.data)
