"""Dataset management serializers."""

from __future__ import annotations

from rest_framework import serializers

from apps.datasets.models import DatasetImage, FabricDataset


class DatasetImageSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="defect_category.name", read_only=True, default="Unlabeled")

    class Meta:
        model = DatasetImage
        fields = [
            "id",
            "filename",
            "file_path",
            "original_width",
            "original_height",
            "file_size_bytes",
            "sha256_hash",
            "perceptual_hash",
            "is_duplicate",
            "defect_category",
            "category_name",
            "split",
            "has_mask",
            "is_valid",
            "validation_notes",
            "created_at",
        ]


class FabricDatasetSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, default="system")

    class Meta:
        model = FabricDataset
        fields = [
            "id",
            "name",
            "version",
            "source_type",
            "description",
            "license_info",
            "root_path",
            "total_images",
            "valid_images",
            "duplicate_images",
            "train_count",
            "val_count",
            "test_count",
            "class_distribution",
            "preprocessing_config",
            "status",
            "created_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "total_images",
            "valid_images",
            "duplicate_images",
            "train_count",
            "val_count",
            "test_count",
            "class_distribution",
            "status",
            "created_by_username",
            "created_at",
            "updated_at",
        ]


class FabricDatasetDetailSerializer(FabricDatasetSerializer):
    sample_images = serializers.SerializerMethodField()

    class Meta(FabricDatasetSerializer.Meta):
        fields = FabricDatasetSerializer.Meta.fields + ["sample_images"]

    def get_sample_images(self, obj: FabricDataset) -> list[dict]:
        imgs = obj.images.select_related("defect_category").all()[:24]
        return DatasetImageSerializer(imgs, many=True).data
