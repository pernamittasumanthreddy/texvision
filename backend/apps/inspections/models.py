"""Inspection records, defect detections, and configurable severity thresholds."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

from apps.detection.models import DefectCategory
from apps.ml_models.models import ModelVersion


def generate_inspection_code() -> str:
    return f"TXV-{uuid.uuid4().hex[:8].upper()}"


class SeverityThresholdConfig(models.Model):
    """Configurable rules for defect severity and PASS/WARNING/FAIL status."""

    name = models.CharField(max_length=100, default="Standard Industrial Thresholds")
    low_max_area_pct = models.FloatField(default=1.5, help_text="Max affected area % for LOW severity.")
    medium_max_area_pct = models.FloatField(default=5.0, help_text="Max affected area % for MEDIUM severity.")
    low_max_defects = models.PositiveIntegerField(default=1, help_text="Max defect regions for LOW severity.")
    medium_max_defects = models.PositiveIntegerField(default=3, help_text="Max defect regions for MEDIUM severity.")
    pass_max_severity_score = models.FloatField(default=0.15, help_text="Max severity score to assign PASS.")
    warning_max_severity_score = models.FloatField(default=0.45, help_text="Max severity score to assign WARNING.")
    min_confidence_threshold = models.FloatField(default=0.45, help_text="Min model confidence to flag a defect.")
    is_active = models.BooleanField(default=True, db_index=True)

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="severity_configs",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "severity_threshold_configs"
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"{self.name} ({'Active' if self.is_active else 'Inactive'})"


class Inspection(models.Model):
    """Single textile fabric inspection job with inference, localization, and quality outcome."""

    PROC_PENDING = "PENDING"
    PROC_PROCESSING = "PROCESSING"
    PROC_COMPLETED = "COMPLETED"
    PROC_FAILED = "FAILED"

    PROC_CHOICES = [
        (PROC_PENDING, "Pending"),
        (PROC_PROCESSING, "Processing"),
        (PROC_COMPLETED, "Completed"),
        (PROC_FAILED, "Failed"),
    ]

    SEV_NONE = "NONE"
    SEV_LOW = "LOW"
    SEV_MEDIUM = "MEDIUM"
    SEV_HIGH = "HIGH"

    SEV_CHOICES = [
        (SEV_NONE, "None"),
        (SEV_LOW, "Low"),
        (SEV_MEDIUM, "Medium"),
        (SEV_HIGH, "High"),
    ]

    STATUS_PASS = "PASS"
    STATUS_WARNING = "WARNING"
    STATUS_FAIL = "FAIL"
    STATUS_PENDING = "PENDING"

    QUALITY_CHOICES = [
        (STATUS_PASS, "Pass"),
        (STATUS_WARNING, "Warning"),
        (STATUS_FAIL, "Fail"),
        (STATUS_PENDING, "Pending"),
    ]

    inspection_code = models.CharField(
        max_length=32,
        unique=True,
        default=generate_inspection_code,
        db_index=True,
    )
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspections",
    )
    batch_id = models.CharField(max_length=64, blank=True, db_index=True)
    fabric_type = models.CharField(max_length=80, default="Woven Cotton", blank=True)
    loom_id = models.CharField(max_length=64, blank=True)

    original_image = models.ImageField(upload_to="original/%Y/%m/%d/")
    annotated_image = models.ImageField(upload_to="annotated/%Y/%m/%d/", blank=True, null=True)
    mask_image = models.ImageField(upload_to="annotated/masks/%Y/%m/%d/", blank=True, null=True)

    image_width = models.PositiveIntegerField(default=0)
    image_height = models.PositiveIntegerField(default=0)

    processing_status = models.CharField(max_length=20, choices=PROC_CHOICES, default=PROC_PENDING, db_index=True)
    predicted_category = models.ForeignKey(
        DefectCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspections",
    )
    confidence_score = models.FloatField(default=0.0)
    alternative_predictions = models.JSONField(default=list, blank=True)

    defect_count = models.PositiveIntegerField(default=0)
    total_defect_area_px = models.PositiveIntegerField(default=0)
    defect_area_percentage = models.FloatField(default=0.0)

    severity_level = models.CharField(max_length=16, choices=SEV_CHOICES, default=SEV_NONE, db_index=True)
    severity_score = models.FloatField(default=0.0)
    quality_status = models.CharField(max_length=16, choices=QUALITY_CHOICES, default=STATUS_PENDING, db_index=True)
    status_explanation = models.TextField(blank=True)

    model_version = models.ForeignKey(
        ModelVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspections",
    )
    inference_time_ms = models.FloatField(default=0.0)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "inspections"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["quality_status", "-created_at"]),
            models.Index(fields=["severity_level", "-created_at"]),
            models.Index(fields=["predicted_category", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.inspection_code} ({self.quality_status})"


class DefectDetection(models.Model):
    """Individual localized defect bounding box detected within an inspection image."""

    inspection = models.ForeignKey(
        Inspection,
        on_delete=models.CASCADE,
        related_name="detections",
    )
    defect_category = models.ForeignKey(
        DefectCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="detections",
    )
    label = models.CharField(max_length=80)
    confidence = models.FloatField(default=0.0)

    bbox_x = models.PositiveIntegerField()
    bbox_y = models.PositiveIntegerField()
    bbox_width = models.PositiveIntegerField()
    bbox_height = models.PositiveIntegerField()

    area_px = models.PositiveIntegerField(default=0)
    area_percentage = models.FloatField(default=0.0)
    severity_contribution = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "defect_detections"
        ordering = ["-area_px"]

    def __str__(self) -> str:
        return f"{self.label} ({self.confidence:.2f}) @ [{self.bbox_x},{self.bbox_y},{self.bbox_width},{self.bbox_height}]"
