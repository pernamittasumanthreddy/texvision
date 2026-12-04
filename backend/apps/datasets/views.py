"""Dataset administration REST API views."""

from __future__ import annotations

from pathlib import Path

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.authentication.permissions import IsAdminOrReadOnly
from apps.datasets.models import FabricDataset
from apps.datasets.serializers import (
    DatasetImageSerializer,
    FabricDatasetDetailSerializer,
    FabricDatasetSerializer,
)
from apps.datasets.services import (
    apply_stratified_split,
    extract_uploaded_zip,
    ingest_directory_into_dataset,
    save_uploaded_images_to_dataset,
)
from apps.users.services import log_user_activity


class FabricDatasetViewSet(viewsets.ModelViewSet):
    """Manage textile datasets, versions, imports, validation, and stratified splits."""

    queryset = FabricDataset.objects.select_related("created_by").all()
    permission_classes = [IsAdminOrReadOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    search_fields = ["name", "version", "source_type", "description"]
    filterset_fields = ["source_type", "status"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return FabricDatasetDetailSerializer
        return FabricDatasetSerializer

    def create(self, request, *args, **kwargs):
        serializer = FabricDatasetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dataset = serializer.save(created_by=request.user)

        archive = request.FILES.get("archive")
        local_path = request.data.get("root_path", "").strip()

        if archive is not None:
            extracted_dir = extract_uploaded_zip(dataset, archive)
            ingest_directory_into_dataset(dataset, extracted_dir, auto_split=True)
        elif local_path and Path(local_path).exists():
            ingest_directory_into_dataset(dataset, local_path, auto_split=True)

        log_user_activity(
            request.user,
            "DATASET_CREATED",
            "FabricDataset",
            dataset.id,
            {"name": dataset.name, "version": dataset.version},
            request,
        )
        return Response(
            FabricDatasetDetailSerializer(dataset).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="upload-images")
    def upload_images(self, request, pk=None):
        dataset = self.get_object()
        files = request.FILES.getlist("images")
        if not files:
            return Response({"detail": "Provide one or more image files in 'images'."}, status=400)
        category_name = request.data.get("category_name", "Surface Abnormalities")
        save_uploaded_images_to_dataset(dataset, files, category_name=category_name)
        log_user_activity(
            request.user,
            "DATASET_IMAGES_UPLOADED",
            "FabricDataset",
            dataset.id,
            {"count": len(files), "category": category_name},
            request,
        )
        return Response(FabricDatasetDetailSerializer(dataset).data)

    @action(detail=True, methods=["post"])
    def split(self, request, pk=None):
        dataset = self.get_object()
        train_ratio = float(request.data.get("train_ratio", 0.70))
        val_ratio = float(request.data.get("val_ratio", 0.15))
        test_ratio = float(request.data.get("test_ratio", 0.15))
        seed = int(request.data.get("seed", 42))
        apply_stratified_split(
            dataset,
            train_ratio=train_ratio,
            val_ratio=val_ratio,
            test_ratio=test_ratio,
            seed=seed,
        )
        return Response(FabricDatasetDetailSerializer(dataset).data)

    @action(detail=True, methods=["get"])
    def images(self, request, pk=None):
        dataset = self.get_object()
        qs = dataset.images.select_related("defect_category").all()
        split_param = request.query_params.get("split")
        if split_param:
            qs = qs.filter(split=split_param)
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(DatasetImageSerializer(page, many=True).data)
        return Response(DatasetImageSerializer(qs, many=True).data)
