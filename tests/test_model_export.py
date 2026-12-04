"""Tests for TorchScript export, numerical parity check, and latency benchmark API."""

from __future__ import annotations

from pathlib import Path

import pytest
import torch
from apps.ml_models.models import ModelVersion
from rest_framework import status

from ml_engine.classification.models import build_classifier
from ml_engine.evaluation.exporter import export_torchscript_and_benchmark
from ml_engine.inference.engine import MODEL_REGISTRY


@pytest.mark.django_db
def test_torchscript_export_and_benchmark_api(admin_client, settings, tmp_path: Path):
    settings.ML_CHECKPOINTS_DIR = tmp_path
    MODEL_REGISTRY.invalidate()

    model = build_classifier("CNN", num_classes=3, pretrained=False)
    ckpt = tmp_path / "cnn_export_test.pt"
    torch.save(
        {
            "architecture": "CNN",
            "class_names": ["Defect-Free Fabric", "Holes", "Stains"],
            "input_size": 128,
            "seed": 42,
            "state_dict": model.state_dict(),
        },
        ckpt,
    )

    mv = ModelVersion.objects.create(
        name="Export Test CNN",
        architecture=ModelVersion.ARCH_CNN,
        version_tag="v1.0.0-exp",
        file_path=str(ckpt),
        num_classes=3,
        class_names=["Defect-Free Fabric", "Holes", "Stains"],
        input_size=128,
        status=ModelVersion.STATUS_TRAINED,
    )

    direct = export_torchscript_and_benchmark(ckpt, tmp_path / "direct.ts", warmup_runs=1, measured_runs=3)
    assert direct.max_abs_diff < 1e-4
    assert direct.throughput_fps > 0

    res = admin_client.post(f"/api/models/{mv.id}/benchmark/")
    assert res.status_code == status.HTTP_200_OK
    assert res.data["mean_ms"] > 0
    assert res.data["max_abs_diff"] < 1e-4

    dl = admin_client.get(f"/api/models/{mv.id}/download-torchscript/")
    assert dl.status_code == status.HTTP_200_OK
