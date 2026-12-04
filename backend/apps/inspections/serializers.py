"""Serializers for textile inspections, localized defect detections, and severity thresholds."""

from __future__ import annotations

from rest_framework import serializers

from apps.detection.serializers import validate_uploaded_image_file
from apps.inspections.models import DefectDetection, Inspection, SeverityThresholdConfig


class DefectDetectionSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="defect_category.name", read_only=True, default="")
    color_hex = serializers.CharField(source="defect_category.color_hex", read_only=True, default="#EA580C")

    class Meta:
        model = DefectDetection
        fields = [
            "id",
            "label",
            "category_name",
            "color_hex",
            "confidence",
            "bbox_x",
            "bbox_y",
            "bbox_width",
            "bbox_height",
            "area_px",
            "area_percentage",
            "severity_contribution",
            "created_at",
        ]


class InspectionListSerializer(serializers.ModelSerializer):
    inspector_username = serializers.CharField(source="inspector.username", read_only=True, default="system")
    predicted_category_name = serializers.SerializerMethodField()
    predicted_category_color = serializers.CharField(
        source="predicted_category.color_hex", read_only=True, default="#EA580C"
    )
    model_version_name = serializers.SerializerMethodField()
    original_image_url = serializers.SerializerMethodField()
    annotated_image_url = serializers.SerializerMethodField()

    class Meta:
        model = Inspection
        fields = [
            "id",
            "inspection_code",
            "inspector_username",
            "batch_id",
            "fabric_type",
            "loom_id",
            "original_image_url",
            "annotated_image_url",
            "image_width",
            "image_height",
            "processing_status",
            "predicted_category",
            "predicted_category_name",
            "predicted_category_color",
            "confidence_score",
            "defect_count",
            "defect_area_percentage",
            "severity_level",
            "severity_score",
            "quality_status",
            "model_version_name",
            "inference_time_ms",
            "created_at",
        ]

    def get_predicted_category_name(self, obj: Inspection) -> str:
        if obj.predicted_category:
            return obj.predicted_category.name
        return "Pending Model Training" if obj.processing_status == Inspection.PROC_PENDING else "Unclassified"

    def get_model_version_name(self, obj: Inspection) -> str:
        if obj.model_version:
            return f"{obj.model_version.name} ({obj.model_version.version_tag})"
        return "Not Assigned"

    def _build_file_url(self, field) -> str | None:
        if not field:
            return None
        request = self.context.get("request")
        url = field.url
        return request.build_absolute_uri(url) if request else url

    def get_original_image_url(self, obj: Inspection) -> str | None:
        return self._build_file_url(obj.original_image)

    def get_annotated_image_url(self, obj: Inspection) -> str | None:
        return self._build_file_url(obj.annotated_image)


class InspectionDetailSerializer(InspectionListSerializer):
    detections = DefectDetectionSerializer(many=True, read_only=True)
    mask_image_url = serializers.SerializerMethodField()
    model_architecture = serializers.CharField(source="model_version.architecture", read_only=True, default="")

    class Meta(InspectionListSerializer.Meta):
        fields = InspectionListSerializer.Meta.fields + [
            "mask_image_url",
            "alternative_predictions",
            "total_defect_area_px",
            "status_explanation",
            "model_version",
            "model_architecture",
            "notes",
            "detections",
            "updated_at",
        ]

    def get_mask_image_url(self, obj: Inspection) -> str | None:
        return self._build_file_url(obj.mask_image)


class InspectionCreateSerializer(serializers.Serializer):
    original_image = serializers.ImageField(required=False)
    image = serializers.ImageField(required=False)
    batch_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    fabric_type = serializers.CharField(max_length=80, required=False, allow_blank=True, default="Woven Cotton")
    loom_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    model_version_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, attrs: dict) -> dict:
        img = attrs.get("original_image") or attrs.get("image")
        validate_uploaded_image_file(img)
        attrs["resolved_image"] = img
        return attrs


class SeverityThresholdConfigSerializer(serializers.ModelSerializer):
    updated_by_username = serializers.CharField(source="updated_by.username", read_only=True, default="system")

    class Meta:
        model = SeverityThresholdConfig
        fields = [
            "id",
            "name",
            "low_max_area_pct",
            "medium_max_area_pct",
            "low_max_defects",
            "medium_max_defects",
            "pass_max_severity_score",
            "warning_max_severity_score",
            "min_confidence_threshold",
            "is_active",
            "updated_by_username",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_by_username", "updated_at"]
