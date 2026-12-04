"""Service connecting Django Inspection records with the local PyTorch ML engine."""

from __future__ import annotations

import io
from pathlib import Path

from django.core.files.base import ContentFile
from django.utils.text import slugify
from PIL import Image

from apps.detection.models import DefectCategory
from apps.inspections.models import DefectDetection, Inspection, SeverityThresholdConfig
from apps.ml_models.models import ModelVersion
from ml_engine.inference.engine import TexVisionInferenceEngine
from ml_engine.severity.engine import SeverityRules


def _get_active_severity_rules() -> SeverityRules:
    cfg = SeverityThresholdConfig.objects.filter(is_active=True).order_by("-updated_at").first()
    if cfg is None:
        return SeverityRules()
    return SeverityRules(
        low_max_area_pct=cfg.low_max_area_pct,
        medium_max_area_pct=cfg.medium_max_area_pct,
        low_max_defects=cfg.low_max_defects,
        medium_max_defects=cfg.medium_max_defects,
        pass_max_severity_score=cfg.pass_max_severity_score,
        warning_max_severity_score=cfg.warning_max_severity_score,
        min_confidence_threshold=cfg.min_confidence_threshold,
    )


def _select_model_checkpoints(model_version_id: int | None = None):
    classifier_mv = None
    if model_version_id:
        classifier_mv = ModelVersion.objects.filter(
            id=model_version_id,
            status=ModelVersion.STATUS_TRAINED,
        ).first()
    if classifier_mv is None:
        classifier_mv = (
            ModelVersion.objects.filter(
                is_active=True,
                status=ModelVersion.STATUS_TRAINED,
                architecture__in=[
                    ModelVersion.ARCH_RESNET50,
                    ModelVersion.ARCH_EFFICIENTNET_B0,
                    ModelVersion.ARCH_CNN,
                ],
            )
            .order_by("-created_at")
            .first()
        )
    if classifier_mv is None:
        classifier_mv = (
            ModelVersion.objects.filter(
                status=ModelVersion.STATUS_TRAINED,
                architecture__in=[
                    ModelVersion.ARCH_RESNET50,
                    ModelVersion.ARCH_EFFICIENTNET_B0,
                    ModelVersion.ARCH_CNN,
                ],
            )
            .order_by("-accuracy", "-created_at")
            .first()
        )

    unet_mv = (
        ModelVersion.objects.filter(
            architecture=ModelVersion.ARCH_UNET,
            status=ModelVersion.STATUS_TRAINED,
        )
        .order_by("-is_active", "-iou_score", "-created_at")
        .first()
    )
    yolo_mv = (
        ModelVersion.objects.filter(
            architecture=ModelVersion.ARCH_YOLO,
            status=ModelVersion.STATUS_TRAINED,
        )
        .order_by("-is_active", "-map_50", "-created_at")
        .first()
    )
    return classifier_mv, unet_mv, yolo_mv


def _rgb_to_content_file(rgb_array, filename: str) -> ContentFile:
    buf = io.BytesIO()
    Image.fromarray(rgb_array).save(buf, format="PNG")
    return ContentFile(buf.getvalue(), name=filename)


def execute_inspection_inference(
    inspection: Inspection,
    model_version_id: int | None = None,
) -> Inspection:
    """Run local AI detection, localization, severity scoring, and save annotated assets."""
    inspection.processing_status = Inspection.PROC_PROCESSING
    inspection.save(update_fields=["processing_status", "updated_at"])

    classifier_mv, unet_mv, yolo_mv = _select_model_checkpoints(model_version_id)
    categories = DefectCategory.objects.all()
    category_meta = {
        cat.name.lower(): {
            "id": cat.id,
            "is_defect_free": cat.is_defect_free,
            "severity_weight": cat.severity_weight,
            "color_hex": cat.color_hex,
        }
        for cat in categories
    }
    category_by_name = {cat.name.lower(): cat for cat in categories}

    engine = TexVisionInferenceEngine()
    result = engine.inspect_image(
        image_path=Path(inspection.original_image.path),
        classifier_checkpoint=classifier_mv.file_path if classifier_mv else None,
        unet_checkpoint=unet_mv.file_path if unet_mv else None,
        yolo_checkpoint=yolo_mv.file_path if yolo_mv else None,
        severity_rules=_get_active_severity_rules(),
        category_meta=category_meta,
    )

    inspection.image_width = result.image_width
    inspection.image_height = result.image_height
    inspection.processing_status = result.processing_status
    inspection.confidence_score = result.confidence_score
    inspection.alternative_predictions = result.alternative_predictions
    inspection.defect_count = result.defect_count
    inspection.total_defect_area_px = result.total_defect_area_px
    inspection.defect_area_percentage = result.defect_area_percentage
    inspection.severity_level = result.severity_level
    inspection.severity_score = result.severity_score
    inspection.quality_status = result.quality_status
    inspection.status_explanation = result.status_explanation
    inspection.inference_time_ms = result.inference_time_ms
    inspection.model_version = classifier_mv

    if result.model_available:
        cat_obj = category_by_name.get(result.predicted_category.lower())
        if cat_obj is None:
            cat_obj, _ = DefectCategory.objects.get_or_create(
                slug=slugify(result.predicted_category),
                defaults={
                    "name": result.predicted_category,
                    "is_defect_free": "defect-free" in result.predicted_category.lower(),
                },
            )
        inspection.predicted_category = cat_obj
    else:
        inspection.predicted_category = None

    if result.annotated_rgb is not None:
        inspection.annotated_image.save(
            f"{inspection.inspection_code}_annotated.png",
            _rgb_to_content_file(result.annotated_rgb, f"{inspection.inspection_code}_annotated.png"),
            save=False,
        )
    if result.mask_rgb is not None:
        inspection.mask_image.save(
            f"{inspection.inspection_code}_mask.png",
            _rgb_to_content_file(result.mask_rgb, f"{inspection.inspection_code}_mask.png"),
            save=False,
        )

    inspection.save()

    # Replace existing bounding-box detections cleanly
    inspection.detections.all().delete()
    detection_rows = []
    for det in result.detections:
        det_cat = category_by_name.get(det.label.lower(), inspection.predicted_category)
        detection_rows.append(
            DefectDetection(
                inspection=inspection,
                defect_category=det_cat,
                label=det.label,
                confidence=det.confidence,
                bbox_x=det.x,
                bbox_y=det.y,
                bbox_width=det.width,
                bbox_height=det.height,
                area_px=det.area_px,
                area_percentage=det.area_percentage,
                severity_contribution=round(det.area_percentage * det.confidence, 4),
            )
        )
    if detection_rows:
        DefectDetection.objects.bulk_create(detection_rows)

    return inspection
