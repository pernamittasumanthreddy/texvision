"""Serializers for ML models, training experiments, and evaluation comparisons."""

from __future__ import annotations

from rest_framework import serializers

from apps.ml_models.models import ModelVersion, TrainingExperiment


class ModelVersionSerializer(serializers.ModelSerializer):
    dataset_name = serializers.CharField(source="dataset.name", read_only=True, default="")
    dataset_version = serializers.CharField(source="dataset.version", read_only=True, default="")
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, default="system")

    class Meta:
        model = ModelVersion
        fields = [
            "id",
            "name",
            "architecture",
            "version_tag",
            "file_path",
            "dataset",
            "dataset_name",
            "dataset_version",
            "num_classes",
            "class_names",
            "input_size",
            "accuracy",
            "precision",
            "recall",
            "f1_score",
            "roc_auc",
            "map_50",
            "iou_score",
            "avg_inference_ms",
            "confusion_matrix",
            "classification_report",
            "is_active",
            "status",
            "notes",
            "created_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "created_by_username"]


class TrainingExperimentSerializer(serializers.ModelSerializer):
    model_name = serializers.CharField(source="model_version.name", read_only=True)
    architecture = serializers.CharField(source="model_version.architecture", read_only=True)
    version_tag = serializers.CharField(source="model_version.version_tag", read_only=True)
    dataset_name = serializers.CharField(source="dataset.name", read_only=True, default="")

    class Meta:
        model = TrainingExperiment
        fields = [
            "id",
            "model_version",
            "model_name",
            "architecture",
            "version_tag",
            "dataset",
            "dataset_name",
            "epochs",
            "batch_size",
            "learning_rate",
            "optimizer",
            "random_seed",
            "augmentation_config",
            "train_loss_history",
            "val_loss_history",
            "train_acc_history",
            "val_acc_history",
            "duration_seconds",
            "status",
            "error_message",
            "started_at",
            "completed_at",
        ]


class TrainModelRequestSerializer(serializers.Serializer):
    dataset_id = serializers.IntegerField()
    architecture = serializers.ChoiceField(
        choices=[
            ModelVersion.ARCH_CNN,
            ModelVersion.ARCH_RESNET50,
            ModelVersion.ARCH_EFFICIENTNET_B0,
            ModelVersion.ARCH_YOLO,
            ModelVersion.ARCH_UNET,
        ]
    )
    name = serializers.CharField(max_length=120, required=False)
    version_tag = serializers.CharField(max_length=32, default="v1.0.0")
    epochs = serializers.IntegerField(min_value=1, max_value=100, default=6)
    batch_size = serializers.IntegerField(min_value=2, max_value=64, default=16)
    learning_rate = serializers.FloatField(min_value=1e-6, max_value=0.1, default=1e-3)
    random_seed = serializers.IntegerField(default=42)
    activate = serializers.BooleanField(default=False)
    pretrained = serializers.BooleanField(default=True)
