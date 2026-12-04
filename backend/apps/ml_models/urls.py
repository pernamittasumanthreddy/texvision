"""Model management URL routes (/api/models/...)."""

from django.urls import path

from apps.ml_models.views import (
    ActivateModelView,
    DownloadTorchScriptView,
    ExperimentListView,
    ExportModelBenchmarkView,
    ModelEvaluationView,
    ModelListView,
    ModelVersionsView,
    TrainModelView,
)

urlpatterns = [
    path("", ModelListView.as_view(), name="models-list"),
    path("versions/", ModelVersionsView.as_view(), name="models-versions"),
    path("evaluation/", ModelEvaluationView.as_view(), name="models-evaluation"),
    path("experiments/", ExperimentListView.as_view(), name="models-experiments"),
    path("train/", TrainModelView.as_view(), name="models-train"),
    path("<int:pk>/activate/", ActivateModelView.as_view(), name="models-activate"),
    path("<int:pk>/benchmark/", ExportModelBenchmarkView.as_view(), name="models-benchmark"),
    path("<int:pk>/download-torchscript/", DownloadTorchScriptView.as_view(), name="models-download-ts"),
]
