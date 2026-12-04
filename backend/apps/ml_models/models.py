"""Model registry, versioning, evaluation metrics, and training experiment models."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.datasets.models import FabricDataset


class ModelVersion(models.Model):
    """Registered ML/CV model checkpoint with measured evaluation metrics."""

    ARCH_CNN = "CNN"
    ARCH_RESNET50 = "RESNET50"
    ARCH_EFFICIENTNET_B0 = "EFFICIENTNET_B0"
    ARCH_YOLO = "YOLO"
    ARCH_UNET = "UNET"

    ARCH_CHOICES = [
        (ARCH_CNN, "Baseline CNN"),
        (ARCH_RESNET50, "ResNet50"),
        (ARCH_EFFICIENTNET_B0, "EfficientNet-B0"),
        (ARCH_YOLO, "TinyYOLO Defect Detector"),
        (ARCH_UNET, "U-Net Defect Segmenter"),
    ]

    STATUS_PENDING = "PENDING"
    STATUS_TRAINED = "TRAINED"
    STATUS_FAILED = "FAILED"
    STATUS_ARCHIVED = "ARCHIVED"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending Training"),
        (STATUS_TRAINED, "Trained & Evaluated"),
        (STATUS_FAILED, "Training Failed"),
        (STATUS_ARCHIVED, "Archived"),
    ]

    name = models.CharField(max_length=120)
    architecture = models.CharField(max_length=32, choices=ARCH_CHOICES, db_index=True)
    version_tag = models.CharField(max_length=32, default="v1.0.0")
    file_path = models.CharField(max_length=512, blank=True)
    dataset = models.ForeignKey(
        FabricDataset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="model_versions",
    )

    num_classes = models.PositiveIntegerField(default=0)
    class_names = models.JSONField(default=list, blank=True)
    input_size = models.PositiveIntegerField(default=224)

    # Measured evaluation metrics on held-out test set (nullable until actually evaluated)
    accuracy = models.FloatField(null=True, blank=True)
    precision = models.FloatField(null=True, blank=True)
    recall = models.FloatField(null=True, blank=True)
    f1_score = models.FloatField(null=True, blank=True)
    roc_auc = models.FloatField(null=True, blank=True)
    map_50 = models.FloatField(null=True, blank=True, help_text="Mean Average Precision @ IoU=0.50")
    iou_score = models.FloatField(null=True, blank=True, help_text="Mean Intersection over Union")
    avg_inference_ms = models.FloatField(null=True, blank=True)

    confusion_matrix = models.JSONField(default=list, blank=True)
    classification_report = models.JSONField(default=dict, blank=True)

    is_active = models.BooleanField(default=False, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    notes = models.TextField(blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registered_models",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "model_versions"
        ordering = ["-is_active", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["architecture", "version_tag"],
                name="unique_model_arch_version",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} [{self.architecture} {self.version_tag}]"


class TrainingExperiment(models.Model):
    """Reproducible training run record linked to a dataset and model version."""

    STATUS_QUEUED = "QUEUED"
    STATUS_RUNNING = "RUNNING"
    STATUS_COMPLETED = "COMPLETED"
    STATUS_FAILED = "FAILED"

    STATUS_CHOICES = [
        (STATUS_QUEUED, "Queued"),
        (STATUS_RUNNING, "Running"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_FAILED, "Failed"),
    ]

    model_version = models.ForeignKey(
        ModelVersion,
        on_delete=models.CASCADE,
        related_name="experiments",
    )
    dataset = models.ForeignKey(
        FabricDataset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="training_experiments",
    )
    epochs = models.PositiveIntegerField(default=10)
    batch_size = models.PositiveIntegerField(default=16)
    learning_rate = models.FloatField(default=1e-3)
    optimizer = models.CharField(max_length=32, default="AdamW")
    random_seed = models.IntegerField(default=42)
    augmentation_config = models.JSONField(default=dict, blank=True)

    train_loss_history = models.JSONField(default=list, blank=True)
    val_loss_history = models.JSONField(default=list, blank=True)
    train_acc_history = models.JSONField(default=list, blank=True)
    val_acc_history = models.JSONField(default=list, blank=True)

    duration_seconds = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_QUEUED)
    error_message = models.TextField(blank=True)

    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="training_experiments",
    )

    class Meta:
        db_table = "training_experiments"
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"Experiment #{self.id} - {self.model_version}"
