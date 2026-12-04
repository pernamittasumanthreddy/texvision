"""Integration tests for image upload, inference, inspection history, thresholds, and PDF/CSV reports."""

from __future__ import annotations

from pathlib import Path

import pytest
import torch
from apps.inspections.models import Inspection
from apps.ml_models.models import ModelVersion
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status

from ml_engine.classification.models import build_classifier
from ml_engine.inference.engine import MODEL_REGISTRY


@pytest.fixture
def trained_dummy_checkpoint(db, tmp_path: Path, defect_categories):
    """Create a real serialized PyTorch CNN checkpoint in tmp_path for isolated API inference tests."""
    MODEL_REGISTRY.invalidate()
    class_names = ["Defect-Free Fabric", "Holes"]
    model = build_classifier("CNN", num_classes=len(class_names), pretrained=False)
    ckpt_path = tmp_path / "test_cnn_v1.pt"
    torch.save(
        {
            "architecture": "CNN",
            "class_names": class_names,
            "input_size": 128,
            "seed": 42,
            "state_dict": model.state_dict(),
        },
        ckpt_path,
    )
    mv = ModelVersion.objects.create(
        name="Test CNN",
        architecture=ModelVersion.ARCH_CNN,
        version_tag="v0.0.1-test",
        file_path=str(ckpt_path),
        num_classes=len(class_names),
        class_names=class_names,
        input_size=128,
        accuracy=0.85,
        is_active=True,
        status=ModelVersion.STATUS_TRAINED,
    )
    return mv


@pytest.mark.django_db
def test_predict_history_reinspect_and_reports(
    inspector_client,
    admin_client,
    sample_image_bytes,
    trained_dummy_checkpoint,
    settings,
    tmp_path: Path,
):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.REPORTS_STORAGE_DIR = tmp_path / "media" / "reports"

    upload = SimpleUploadedFile("swatch.png", sample_image_bytes.getvalue(), content_type="image/png")
    res = inspector_client.post(
        "/api/detection/predict/",
        {
            "image": upload,
            "batch_id": "LOT-99",
            "fabric_type": "Twill Cotton",
            "loom_id": "LOOM-04",
        },
        format="multipart",
    )
    assert res.status_code == status.HTTP_201_CREATED
    ins_id = res.data["id"]
    assert res.data["processing_status"] == "COMPLETED"
    assert res.data["quality_status"] in {"PASS", "WARNING", "FAIL"}
    assert res.data["annotated_image_url"] is not None

    # Fetch result endpoint
    detail_res = inspector_client.get(f"/api/detection/results/{ins_id}/")
    assert detail_res.status_code == status.HTTP_200_OK
    assert detail_res.data["batch_id"] == "LOT-99"

    # Search inspection history
    hist_res = inspector_client.get("/api/inspections/?search=LOT-99")
    assert hist_res.status_code == status.HTTP_200_OK
    assert hist_res.data["count"] == 1

    # Update configurable severity thresholds as Admin
    thresh_res = admin_client.put(
        "/api/inspections/severity-config/",
        {"low_max_area_pct": 2.0, "medium_max_area_pct": 6.0},
        format="json",
    )
    assert thresh_res.status_code == status.HTTP_200_OK
    assert thresh_res.data["low_max_area_pct"] == 2.0

    # Generate PDF and CSV reports and verify downloadable content
    for fmt, expected_prefix in [("PDF", b"%PDF"), ("CSV", b"Inspection ID")]:
        rpt_res = inspector_client.post(
            "/api/reports/generate/",
            {"report_format": fmt, "scope": "SINGLE", "inspection_id": ins_id},
            format="json",
        )
        assert rpt_res.status_code == status.HTTP_201_CREATED
        dl_res = inspector_client.get(f"/api/reports/{rpt_res.data['id']}/download/")
        assert dl_res.status_code == status.HTTP_200_OK
        content = b"".join(dl_res.streaming_content)
        assert content.startswith(expected_prefix)

    # Cleanup
    del_res = inspector_client.delete(f"/api/inspections/{ins_id}/")
    assert del_res.status_code == status.HTTP_204_NO_CONTENT
    assert Inspection.objects.filter(pk=ins_id).count() == 0
