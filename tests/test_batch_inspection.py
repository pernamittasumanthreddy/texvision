"""Tests for multi-image batch inspection API endpoint."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
import torch
from apps.inspections.models import Inspection
from apps.ml_models.models import ModelVersion
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status

from ml_engine.classification.models import build_classifier
from ml_engine.inference.engine import MODEL_REGISTRY
from tests.conftest import make_woven_swatch


@pytest.mark.django_db
def test_batch_predict_endpoint(inspector_client, defect_categories, settings, tmp_path: Path):
    settings.MEDIA_ROOT = tmp_path / "media"
    MODEL_REGISTRY.invalidate()

    class_names = ["Defect-Free Fabric", "Holes"]
    model = build_classifier("CNN", num_classes=2, pretrained=False)
    ckpt = tmp_path / "batch_cnn.pt"
    torch.save(
        {
            "architecture": "CNN",
            "class_names": class_names,
            "input_size": 128,
            "seed": 42,
            "state_dict": model.state_dict(),
        },
        ckpt,
    )
    ModelVersion.objects.create(
        name="Batch Test CNN",
        architecture=ModelVersion.ARCH_CNN,
        version_tag="v1.0.0-batch",
        file_path=str(ckpt),
        num_classes=2,
        class_names=class_names,
        input_size=128,
        is_active=True,
        status=ModelVersion.STATUS_TRAINED,
    )

    uploads = []
    for idx in range(3):
        buf = io.BytesIO()
        make_woven_swatch(has_defect=(idx > 0), seed=idx + 10, size=128).save(buf, format="PNG")
        uploads.append(SimpleUploadedFile(f"batch_{idx}.png", buf.getvalue(), content_type="image/png"))

    res = inspector_client.post(
        "/api/detection/predict-batch/",
        {
            "images": uploads,
            "batch_id": "BATCH-TEST-01",
            "fabric_type": "Twill",
            "loom_id": "LOOM-07",
        },
        format="multipart",
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.data["summary"]["total"] == 3
    assert len(res.data["inspections"]) == 3
    assert Inspection.objects.filter(batch_id="BATCH-TEST-01").count() == 3
