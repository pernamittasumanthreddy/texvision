"""Unit tests for computer vision preprocessing, models, localization, and severity engine."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import torch

from ml_engine.classification.models import build_classifier
from ml_engine.datasets.adapters import AITEXAdapter, TILDAAdapter, get_dataset_adapter
from ml_engine.datasets.splitter import stratified_split_indices
from ml_engine.datasets.validator import hamming_distance_hex, validate_image_file
from ml_engine.detection.localizer import TinyYOLODefectDetector, localize_with_saliency
from ml_engine.inference.engine import TexVisionInferenceEngine
from ml_engine.segmentation.unet import UNetDefectSegmenter
from ml_engine.severity.engine import SeverityAssessmentEngine, SeverityRules
from tests.conftest import make_woven_swatch


def test_image_validation_and_duplicate_hashing(tmp_path: Path):
    img_a = tmp_path / "a.png"
    img_b = tmp_path / "b.png"
    swatch = make_woven_swatch(has_defect=True, seed=11, size=96)
    swatch.save(img_a)
    swatch.save(img_b)

    res_a = validate_image_file(img_a)
    res_b = validate_image_file(img_b)
    assert res_a.is_valid is True
    assert res_a.sha256_hash == res_b.sha256_hash
    assert hamming_distance_hex(res_a.perceptual_hash, res_b.perceptual_hash) == 0


def test_dataset_adapters_and_stratified_split(tmp_path: Path):
    aitex_dir = tmp_path / "aitex"
    (aitex_dir / "Defect_images").mkdir(parents=True)
    (aitex_dir / "Mask_images").mkdir(parents=True)
    (aitex_dir / "NODefect_images").mkdir(parents=True)

    make_woven_swatch(True, seed=1, size=64).save(aitex_dir / "Defect_images" / "0001_002_00.png")
    make_woven_swatch(False, seed=2, size=64).save(aitex_dir / "Mask_images" / "0001_002_00_mask.png")
    make_woven_swatch(False, seed=3, size=64).save(aitex_dir / "NODefect_images" / "0002_000_00.png")

    adapter = get_dataset_adapter("AITEX")
    assert isinstance(adapter, AITEXAdapter)
    samples = adapter.scan(aitex_dir)
    assert len(samples) == 2
    cats = {s.category_name for s in samples}
    assert "Broken Yarn" in cats
    assert "Defect-Free Fabric" in cats

    assert isinstance(get_dataset_adapter("TILDA"), TILDAAdapter)

    labels = ["Holes"] * 10 + ["Defect-Free Fabric"] * 10
    splits = stratified_split_indices(labels, seed=42)
    assert set(splits) == {"train", "val", "test"}
    assert splits.count("test") >= 2


def test_pytorch_model_architectures_forward_pass():
    x = torch.randn(2, 3, 224, 224)
    for arch in ("CNN", "RESNET50", "EFFICIENTNET_B0"):
        model = build_classifier(arch, num_classes=4, pretrained=False)
        out = model(x)
        assert out.shape == (2, 4)

    yolo = TinyYOLODefectDetector(num_classes=4, grid_size=7)
    y_out = yolo(x)
    assert y_out.shape == (2, 7, 7, 9)

    unet = UNetDefectSegmenter()
    u_out = unet(torch.randn(1, 3, 128, 128))
    assert u_out.shape == (1, 1, 128, 128)


def test_saliency_localization_and_configurable_severity():
    swatch = np.asarray(make_woven_swatch(has_defect=True, seed=5, size=128))
    detections, mask = localize_with_saliency(
        swatch, predicted_label="Holes", confidence=0.92, is_defect_free=False
    )
    assert len(detections) >= 1
    assert np.count_nonzero(mask) > 0

    engine = SeverityAssessmentEngine(
        SeverityRules(low_max_area_pct=1.0, medium_max_area_pct=4.0, warning_max_severity_score=0.4)
    )
    res = engine.assess(
        predicted_category="Holes",
        is_defect_free=False,
        confidence=0.92,
        detections=detections,
        total_area_pct=6.5,
        category_severity_weight=1.4,
    )
    assert res.severity_level == "HIGH"
    assert res.quality_status == "FAIL"
    assert "Holes" in res.explanation


def test_pending_status_when_no_model_checkpoint(tmp_path: Path):
    img_path = tmp_path / "swatch.png"
    make_woven_swatch(has_defect=False, seed=1, size=96).save(img_path)

    engine = TexVisionInferenceEngine()
    out = engine.inspect_image(image_path=img_path, classifier_checkpoint=None)
    assert out.model_available is False
    assert out.processing_status == "PENDING"
    assert out.quality_status == "PENDING"
