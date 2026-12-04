"""Serializers for defect taxonomy and AI prediction endpoints."""

from __future__ import annotations

from django.conf import settings
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from apps.detection.models import DefectCategory


def validate_uploaded_image_file(file_obj) -> None:
    """Validate uploaded image size, extension, and PIL readability."""
    if file_obj is None:
        raise serializers.ValidationError("An image file is required.")

    max_bytes = getattr(settings, "MAX_UPLOAD_IMAGE_BYTES", 15 * 1024 * 1024)
    if file_obj.size > max_bytes:
        raise serializers.ValidationError(
            f"Image file exceeds maximum size limit ({max_bytes // (1024 * 1024)} MB)."
        )
    if file_obj.size == 0:
        raise serializers.ValidationError("Uploaded image file is empty.")

    try:
        file_obj.seek(0)
        with Image.open(file_obj) as img:
            fmt = (img.format or "").upper()
            img.verify()
        if fmt not in getattr(settings, "ALLOWED_IMAGE_FORMATS", {"JPEG", "PNG", "BMP", "TIFF", "WEBP"}):
            raise serializers.ValidationError(f"Unsupported image format '{fmt}'.")
        file_obj.seek(0)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise serializers.ValidationError(f"Invalid or corrupted image file: {exc}") from exc


class DefectCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DefectCategory
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "color_hex",
            "severity_weight",
            "is_defect_free",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PredictUploadSerializer(serializers.Serializer):
    image = serializers.ImageField()
    batch_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    fabric_type = serializers.CharField(max_length=80, required=False, allow_blank=True, default="Woven Cotton")
    loom_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    model_version_id = serializers.IntegerField(required=False, allow_null=True)

    def validate_image(self, value):
        validate_uploaded_image_file(value)
        return value


class PredictBatchUploadSerializer(serializers.Serializer):
    images = serializers.ListField(
        child=serializers.ImageField(),
        min_length=1,
        max_length=20,
    )
    batch_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    fabric_type = serializers.CharField(max_length=80, required=False, allow_blank=True, default="Woven Cotton")
    loom_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    model_version_id = serializers.IntegerField(required=False, allow_null=True)

    def validate_images(self, value):
        for img in value:
            validate_uploaded_image_file(img)
        return value
