"""REST API views for ML model registry, training experiments, activation, and evaluation."""

from __future__ import annotations

from django.shortcuts import get_object_or_404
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
