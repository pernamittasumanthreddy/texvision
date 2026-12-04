"""Cached model registry and end-to-end local textile defect inference pipeline."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import torch

from ml_engine.classification.models import build_classifier
from ml_engine.config import DEFAULT_IMAGE_SIZE, SEGMENTATION_IMAGE_SIZE, get_device
from ml_engine.detection.localizer import (
    LocalizedDefect,
    TinyYOLODefectDetector,
    extract_regions_from_mask,
    localize_with_saliency,
    render_annotated_outputs,
)
from ml_engine.preprocessing.pipeline import load_rgb_image, preprocess_for_inference
from ml_engine.segmentation.unet import UNetDefectSegmenter
from ml_engine.severity.engine import SeverityAssessmentEngine, SeverityRules

logger = logging.getLogger("texvision.ml.inference")


@dataclass
class LoadedModelBundle:
    architecture: str
    model: torch.nn.Module
    class_names: list[str]
    input_size: int
    checkpoint_path: str


@dataclass
class InspectionInferenceOutput:
    model_available: bool
    processing_status: str  # COMPLETED or PENDING
    predicted_category: str
    confidence_score: float
    alternative_predictions: list[dict]
    detections: list[LocalizedDefect]
    defect_count: int
    total_defect_area_px: int
    defect_area_percentage: float
    severity_level: str
    severity_score: float
    quality_status: str
    status_explanation: str
    inference_time_ms: float
    image_width: int
    image_height: int
    annotated_rgb: np.ndarray | None = None
    mask_rgb: np.ndarray | None = None
    notes: str = ""
    raw_metadata: dict = field(default_factory=dict)


class ModelRegistry:
    """Thread-safe in-memory cache so PyTorch checkpoints are loaded once and reused."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: dict[str, LoadedModelBundle] = {}

    def invalidate(self, checkpoint_path: str | None = None) -> None:
        with self._lock:
            if checkpoint_path is None:
                self._cache.clear()
            else:
                self._cache.pop(str(checkpoint_path), None)

    def get_or_load(self, checkpoint_path: str, expected_arch: str | None = None) -> LoadedModelBundle:
        key = str(checkpoint_path)
        with self._lock:
            if key in self._cache:
                return self._cache[key]

            path = Path(checkpoint_path)
            if not path.exists():
                raise FileNotFoundError(f"Model checkpoint not found: {checkpoint_path}")

            device = get_device()
            payload = torch.load(path, map_location=device, weights_only=False)
            arch = (payload.get("architecture") or expected_arch or "CNN").upper()
            class_names = list(payload.get("class_names", []))
            input_size = int(payload.get("input_size", DEFAULT_IMAGE_SIZE))

            if arch in {"CNN", "RESNET50", "EFFICIENTNET_B0"}:
                model = build_classifier(arch, num_classes=len(class_names), pretrained=False)
            elif arch == "YOLO":
                grid_size = int(payload.get("grid_size", 7))
                model = TinyYOLODefectDetector(num_classes=len(class_names), grid_size=grid_size)
            elif arch == "UNET":
                model = UNetDefectSegmenter()
            else:
                raise ValueError(f"Unsupported checkpoint architecture: {arch}")

            model.load_state_dict(payload["state_dict"])
            model.to(device)
            model.eval()

            bundle = LoadedModelBundle(
                architecture=arch,
                model=model,
                class_names=class_names,
                input_size=input_size,
                checkpoint_path=key,
            )
            self._cache[key] = bundle
            logger.info("Loaded & cached model checkpoint %s (%s)", key, arch)
            return bundle


MODEL_REGISTRY = ModelRegistry()


class TexVisionInferenceEngine:
    """Executes classification, localization/segmentation, visualization, and severity scoring."""

    def __init__(self, registry: ModelRegistry | None = None) -> None:
        self.registry = registry or MODEL_REGISTRY

    def inspect_image(
        self,
        image_path: str | Path,
        classifier_checkpoint: str | None,
        unet_checkpoint: str | None = None,
        yolo_checkpoint: str | None = None,
        severity_rules: SeverityRules | None = None,
        category_meta: dict[str, dict] | None = None,
    ) -> InspectionInferenceOutput:
        rgb = load_rgb_image(image_path)
        h, w = rgb.shape[:2]
        total_px = max(1, h * w)

        if not classifier_checkpoint or not Path(classifier_checkpoint).exists():
            return InspectionInferenceOutput(
                model_available=False,
                processing_status="PENDING",
                predicted_category="Pending Model Training",
                confidence_score=0.0,
                alternative_predictions=[],
                detections=[],
                defect_count=0,
                total_defect_area_px=0,
                defect_area_percentage=0.0,
                severity_level="NONE",
                severity_score=0.0,
                quality_status="PENDING",
                status_explanation=(
                    "No trained active model checkpoint is currently available. "
                    "Please train or activate a model in Model Management before running inference."
                ),
                inference_time_ms=0.0,
                image_width=w,
                image_height=h,
                annotated_rgb=rgb.copy(),
                mask_rgb=np.full((h, w, 3), (24, 24, 27), dtype=np.uint8),
                notes="Model checkpoint unavailable; fabricated predictions disabled.",
            )

        t0 = time.perf_counter()
        device = get_device()
        cls_bundle = self.registry.get_or_load(classifier_checkpoint)
        cls_tensor = preprocess_for_inference(rgb, image_size=cls_bundle.input_size, enhance_contrast=True).to(device)

        with torch.no_grad():
            logits = cls_bundle.model(cls_tensor)
            probs = torch.softmax(logits, dim=1)[0].cpu().numpy()

        sorted_idxs = np.argsort(probs)[::-1]
        top_idx = int(sorted_idxs[0])
        predicted_category = cls_bundle.class_names[top_idx]
        confidence = float(probs[top_idx])

        alternatives = [
            {
                "category": cls_bundle.class_names[int(idx)],
                "confidence": round(float(probs[int(idx)]), 4),
            }
            for idx in sorted_idxs[1:4]
        ]

        cat_info = (category_meta or {}).get(predicted_category.lower(), {})
        is_defect_free = bool(cat_info.get("is_defect_free", "defect-free" in predicted_category.lower()))
        severity_weight = float(cat_info.get("severity_weight", 0.0 if is_defect_free else 1.0))
        accent_hex = str(cat_info.get("color_hex", "#16A34A" if is_defect_free else "#EA580C"))

        detections: list[LocalizedDefect] = []
        binary_mask = np.zeros((h, w), dtype=np.uint8)

        if not is_defect_free:
            # 1. If a trained U-Net checkpoint is available, run pixel-level segmentation
            if unet_checkpoint and Path(unet_checkpoint).exists():
                unet_bundle = self.registry.get_or_load(unet_checkpoint, expected_arch="UNET")
                seg_tensor = preprocess_for_inference(
                    rgb,
                    image_size=unet_bundle.input_size or SEGMENTATION_IMAGE_SIZE,
                    enhance_contrast=True,
                ).to(device)
                with torch.no_grad():
                    seg_logits = unet_bundle.model(seg_tensor)
                    seg_prob = torch.sigmoid(seg_logits)[0, 0].cpu().numpy()
                seg_prob_full = cv2.resize(seg_prob, (w, h), interpolation=cv2.INTER_LINEAR)
                detections, binary_mask = extract_regions_from_mask(
                    seg_prob_full,
                    label=predicted_category,
                    base_confidence=confidence,
                    threshold=0.45,
                )

            # 2. If a trained TinyYOLO detector is available and U-Net produced no regions, query YOLO
            if not detections and yolo_checkpoint and Path(yolo_checkpoint).exists():
                yolo_bundle = self.registry.get_or_load(yolo_checkpoint, expected_arch="YOLO")
                yolo_tensor = preprocess_for_inference(rgb, image_size=yolo_bundle.input_size).to(device)
                with torch.no_grad():
                    yolo_out = yolo_bundle.model(yolo_tensor)[0]
                detections = yolo_bundle.model.decode_boxes(
                    yolo_out,
                    w,
                    h,
                    yolo_bundle.class_names,
                    conf_threshold=0.30,
                )
                for det in detections:
                    binary_mask[det.y : det.y + det.height, det.x : det.x + det.width] = 255

            # 3. Fallback / refinement using Gabor-FFT spatial anomaly localization
            if not detections:
                detections, binary_mask = localize_with_saliency(
                    rgb,
                    predicted_label=predicted_category,
                    confidence=confidence,
                    is_defect_free=is_defect_free,
                )

        defect_area_px = int(np.count_nonzero(binary_mask))
        if defect_area_px == 0 and detections:
            defect_area_px = sum(d.area_px for d in detections)
        area_pct = round((defect_area_px / total_px) * 100.0, 3)

        annotated_rgb, mask_rgb = render_annotated_outputs(
            rgb,
            detections=detections,
            binary_mask=binary_mask,
            accent_hex=accent_hex,
        )

        severity_engine = SeverityAssessmentEngine(severity_rules)
        severity_result = severity_engine.assess(
            predicted_category=predicted_category,
            is_defect_free=is_defect_free,
            confidence=confidence,
            detections=detections,
            total_area_pct=area_pct,
            category_severity_weight=severity_weight,
        )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return InspectionInferenceOutput(
            model_available=True,
            processing_status="COMPLETED",
            predicted_category=predicted_category,
            confidence_score=round(confidence, 4),
            alternative_predictions=alternatives,
            detections=detections,
            defect_count=len(detections),
            total_defect_area_px=defect_area_px,
            defect_area_percentage=area_pct,
            severity_level=severity_result.severity_level,
            severity_score=severity_result.severity_score,
            quality_status=severity_result.quality_status,
            status_explanation=severity_result.explanation,
            inference_time_ms=elapsed_ms,
            image_width=w,
            image_height=h,
            annotated_rgb=annotated_rgb,
            mask_rgb=mask_rgb,
            notes=f"Inference executed locally with {cls_bundle.architecture}.",
        )
