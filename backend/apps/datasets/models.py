"""Dataset management and versioning models."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.detection.models import DefectCategory


class FabricDataset(models.Model):
    """Versioned textile defect dataset with preprocessing and split metadata."""

    SOURCE_AITEX = "AITEX"
    SOURCE_TILDA = "TILDA"
    SOURCE_CUSTOM = "CUSTOM"
    SOURCE_GENERIC = "GENERIC"

    SOURCE_CHOICES = [
        (SOURCE_AITEX, "AITEX Fabric Image Database"),
        (SOURCE_TILDA, "TILDA Textile Texture Database"),
        (SOURCE_CUSTOM, "Custom Uploaded Dataset"),
        (SOURCE_GENERIC, "Generic Folder / Standard Format"),
    ]

    STATUS_READY = "READY"
    STATUS_PROCESSING = "PROCESSING"
    STATUS_FAILED = "FAILED"

    STATUS_CHOICES = [
        (STATUS_READY, "Ready"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_FAILED, "Failed"),
    ]

    name = models.CharField(max_length=120)
    version = models.CharField(max_length=32, default="v1.0")
    source_type = models.CharField(max_length=24, choices=SOURCE_CHOICES, default=SOURCE_CUSTOM)
    description = models.TextField(blank=True)
    license_info = models.CharField(max_length=255, blank=True)
    root_path = models.CharField(max_length=512, blank=True)

    total_images = models.PositiveIntegerField(default=0)
    valid_images = models.PositiveIntegerField(default=0)
    duplicate_images = models.PositiveIntegerField(default=0)
    train_count = models.PositiveIntegerField(default=0)
    val_count = models.PositiveIntegerField(default=0)
    test_count = models.PositiveIntegerField(default=0)

    class_distribution = models.JSONField(default=dict, blank=True)
    preprocessing_config = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_READY)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_datasets",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "fabric_datasets"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["name", "version"], name="unique_dataset_name_version"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.version})"


class DatasetImage(models.Model):
    """Individual textile image entry belonging to a dataset version."""

    SPLIT_UNASSIGNED = "unassigned"
    SPLIT_TRAIN = "train"
    SPLIT_VAL = "val"
    SPLIT_TEST = "test"

    SPLIT_CHOICES = [
        (SPLIT_UNASSIGNED, "Unassigned"),
        (SPLIT_TRAIN, "Train"),
        (SPLIT_VAL, "Validation"),
        (SPLIT_TEST, "Test"),
    ]

    dataset = models.ForeignKey(FabricDataset, on_delete=models.CASCADE, related_name="images")
    file_path = models.CharField(max_length=512)
    filename = models.CharField(max_length=255)
    original_width = models.PositiveIntegerField(default=0)
    original_height = models.PositiveIntegerField(default=0)
    file_size_bytes = models.PositiveBigIntegerField(default=0)

    sha256_hash = models.CharField(max_length=64, db_index=True, blank=True)
    perceptual_hash = models.CharField(max_length=64, db_index=True, blank=True)
    is_duplicate = models.BooleanField(default=False)
    duplicate_of = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="duplicates",
    )

    defect_category = models.ForeignKey(
        DefectCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dataset_images",
    )
    split = models.CharField(max_length=16, choices=SPLIT_CHOICES, default=SPLIT_UNASSIGNED, db_index=True)

    has_mask = models.BooleanField(default=False)
    mask_path = models.CharField(max_length=512, blank=True)
    bounding_boxes = models.JSONField(default=list, blank=True)

    is_valid = models.BooleanField(default=True)
    validation_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "dataset_images"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["dataset", "split"]),
            models.Index(fields=["dataset", "defect_category"]),
        ]

    def __str__(self) -> str:
        return f"{self.filename} [{self.split}]"
