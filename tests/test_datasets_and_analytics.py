"""Integration tests for dataset ingestion, model training API, and analytics endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest
from rest_framework import status


@pytest.mark.django_db
def test_dataset_ingest_model_train_and_analytics(
    admin_client,
    sample_dataset_dir: Path,
    defect_categories,
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setattr("ml_engine.training.trainer.CHECKPOINTS_DIR", tmp_path)

    ds_res = admin_client.post(
        "/api/datasets/",
        {
            "name": "Mini Textile Suite",
            "version": "v1.0",
            "source_type": "GENERIC",
            "root_path": str(sample_dataset_dir),
        },
        format="json",
    )
    assert ds_res.status_code == status.HTTP_201_CREATED
    assert ds_res.data["valid_images"] == 12
    assert ds_res.data["train_count"] >= 6
    assert ds_res.data["test_count"] >= 2
    ds_id = ds_res.data["id"]

    # Train baseline CNN via REST API
    train_res = admin_client.post(
        "/api/models/train/",
        {
            "dataset_id": ds_id,
            "architecture": "CNN",
            "version_tag": "v1.0.0-pytest",
            "epochs": 1,
            "batch_size": 4,
            "activate": True,
            "pretrained": False,
        },
        format="json",
    )
    assert train_res.status_code == status.HTTP_201_CREATED
    assert train_res.data["model"]["status"] == "TRAINED"
    assert train_res.data["model"]["is_active"] is True
    assert train_res.data["model"]["accuracy"] is not None

    # Model evaluation comparison endpoint
    eval_res = admin_client.get("/api/models/evaluation/")
    assert eval_res.status_code == status.HTTP_200_OK
    assert len(eval_res.data["models"]) >= 1

    # Analytics endpoints
    assert admin_client.get("/api/analytics/dashboard/").status_code == status.HTTP_200_OK
    assert admin_client.get("/api/analytics/defects/").status_code == status.HTTP_200_OK
    assert admin_client.get("/api/analytics/trends/").status_code == status.HTTP_200_OK
