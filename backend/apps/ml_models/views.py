"""REST API views for ML model registry, training experiments, activation, and evaluation."""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.permissions import IsAdminRole
from apps.datasets.models import FabricDataset
from apps.ml_models.models import ModelVersion, TrainingExperiment
from apps.ml_models.serializers import (
    ModelVersionSerializer,
    TrainingExperimentSerializer,
    TrainModelRequestSerializer,
)
from apps.ml_models.services import activate_model_version, run_training_pipeline
from apps.users.services import log_user_activity
from ml_engine.evaluation.exporter import export_torchscript_and_benchmark


class ModelListView(generics.ListAPIView):
    """GET /api/models/ - List registered models."""

    queryset = ModelVersion.objects.select_related("dataset", "created_by").all()
    serializer_class = ModelVersionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["architecture", "is_active", "status"]


class ModelVersionsView(generics.ListAPIView):
    """GET /api/models/versions/ - List all model versions ordered by active status and recency."""

    queryset = ModelVersion.objects.select_related("dataset", "created_by").all()
    serializer_class = ModelVersionSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None


class ModelEvaluationView(APIView):
    """GET /api/models/evaluation/ - Side-by-side comparison of measured model evaluation metrics."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        trained = ModelVersion.objects.filter(status=ModelVersion.STATUS_TRAINED).order_by("-is_active", "-f1_score", "-created_at")
        experiments = TrainingExperiment.objects.select_related("model_version", "dataset").all()[:20]
        return Response(
            {
                "models": ModelVersionSerializer(trained, many=True).data,
                "experiments": TrainingExperimentSerializer(experiments, many=True).data,
            }
        )


class ExperimentListView(generics.ListAPIView):
    """GET /api/models/experiments/ - List training experiment histories."""

    queryset = TrainingExperiment.objects.select_related("model_version", "dataset").all()
    serializer_class = TrainingExperimentSerializer
    permission_classes = [permissions.IsAuthenticated]


class TrainModelView(APIView):
    """POST /api/models/train/ - Trigger reproducible model training and test evaluation (Admin only)."""

    permission_classes = [IsAdminRole]

    def post(self, request):
        serializer = TrainModelRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        dataset = get_object_or_404(FabricDataset, pk=data["dataset_id"])
        mv, exp = run_training_pipeline(
            dataset=dataset,
            architecture=data["architecture"],
            version_tag=data["version_tag"],
            user=request.user,
            name=data.get("name"),
            epochs=data["epochs"],
            batch_size=data["batch_size"],
            learning_rate=data["learning_rate"],
            random_seed=data["random_seed"],
            activate=data["activate"],
            pretrained=data["pretrained"],
        )
        log_user_activity(
            request.user,
            "MODEL_TRAINED",
            "ModelVersion",
            mv.id,
            {"architecture": mv.architecture, "version_tag": mv.version_tag, "accuracy": mv.accuracy},
            request,
        )
        return Response(
            {
                "model": ModelVersionSerializer(mv).data,
                "experiment": TrainingExperimentSerializer(exp).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ActivateModelView(APIView):
    """POST /api/models/{id}/activate/ - Activate a trained model version for live inference."""

    permission_classes = [IsAdminRole]

    def post(self, request, pk: int):
        mv = get_object_or_404(ModelVersion, pk=pk)
        try:
            activate_model_version(mv)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        log_user_activity(
            request.user,
            "MODEL_ACTIVATED",
            "ModelVersion",
            mv.id,
            {"architecture": mv.architecture, "version_tag": mv.version_tag},
            request,
        )
        return Response(ModelVersionSerializer(mv).data)


class ExportModelBenchmarkView(APIView):
    """POST /api/models/{id}/benchmark/ - Trace model to TorchScript and run latency benchmark."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk: int):
        mv = get_object_or_404(ModelVersion, pk=pk)
        if mv.status != ModelVersion.STATUS_TRAINED or not mv.file_path or not Path(mv.file_path).exists():
            return Response({"detail": "Model checkpoint is not available for export."}, status=400)

        out_dir = Path(settings.ML_CHECKPOINTS_DIR) / "torchscript"
        out_name = f"{slugify(mv.architecture)}_{slugify(mv.version_tag)}.ts"
        result = export_torchscript_and_benchmark(mv.file_path, out_dir / out_name)

        log_user_activity(
            request.user,
            "MODEL_TORCHSCRIPT_BENCHMARKED",
            "ModelVersion",
            mv.id,
            {"mean_ms": result.mean_ms, "throughput_fps": result.throughput_fps},
            request,
        )
        return Response(
            {
                "model_id": mv.id,
                "architecture": mv.architecture,
                "version_tag": mv.version_tag,
                "file_size_mb": result.file_size_mb,
                "input_size": result.input_size,
                "mean_ms": result.mean_ms,
                "p50_ms": result.p50_ms,
                "p95_ms": result.p95_ms,
                "throughput_fps": result.throughput_fps,
                "max_abs_diff": result.max_abs_diff,
                "download_url": request.build_absolute_uri(f"/api/models/{mv.id}/download-torchscript/"),
            }
        )


class DownloadTorchScriptView(APIView):
    """GET /api/models/{id}/download-torchscript/ - Download traced TorchScript archive."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk: int):
        mv = get_object_or_404(ModelVersion, pk=pk)
        out_name = f"{slugify(mv.architecture)}_{slugify(mv.version_tag)}.ts"
        ts_path = Path(settings.ML_CHECKPOINTS_DIR) / "torchscript" / out_name
        if not ts_path.exists():
            return Response({"detail": "TorchScript export not generated yet."}, status=404)
        return FileResponse(
            open(ts_path, "rb"),
            as_attachment=True,
            filename=out_name,
            content_type="application/octet-stream",
        )
