"""Train & evaluate all 5 CV architectures on the AITEX dataset and run initial inspections."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
for p in (str(PROJECT_ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from apps.authentication.models import User
from apps.datasets.models import DatasetImage, FabricDataset
from apps.detection.services import execute_inspection_inference
from apps.inspections.models import Inspection
from apps.ml_models.models import ModelVersion
from apps.ml_models.services import activate_model_version, run_training_pipeline
from django.core.files import File

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("train_all_models")


def main() -> None:
    admin = User.objects.filter(username="admin").first() or User.objects.first()
    dataset = FabricDataset.objects.filter(name__icontains="AITEX").first()
    if dataset is None or dataset.valid_images == 0:
        raise RuntimeError("AITEX dataset not found in database. Run scripts/seed_demo_data.py first.")

    specs = [
        ("CNN", "Baseline CNN Classifier", "v1.0.0", 8, 16, 1e-3, True),
        ("EFFICIENTNET_B0", "EfficientNet-B0 Textile Classifier", "v1.0.0", 6, 16, 5e-4, True),
        ("RESNET50", "ResNet50 Deep Defect Classifier", "v1.0.0", 5, 16, 3e-4, True),
        ("YOLO", "TinyYOLO Defect Localizer", "v1.0.0", 8, 16, 1e-3, False),
        ("UNET", "U-Net Pixel Defect Segmenter", "v1.0.0", 4, 16, 1e-3, False),
    ]

    trained_classifiers: list[ModelVersion] = []
    for arch, name, tag, epochs, bs, lr, pretrained in specs:
        existing = ModelVersion.objects.filter(
            architecture=arch,
            version_tag=tag,
            status=ModelVersion.STATUS_TRAINED,
        ).first()
        if existing and existing.file_path and Path(existing.file_path).exists():
            logger.info("Skipping already trained %s (%s)", name, arch)
            mv = existing
            if arch in {"CNN", "EFFICIENTNET_B0", "RESNET50"}:
                trained_classifiers.append(mv)
            else:
                activate_model_version(mv)
            continue

        logger.info("=== Training %s (%s) ===", name, arch)
        mv, exp = run_training_pipeline(
            dataset=dataset,
            architecture=arch,
            version_tag=tag,
            user=admin,
            name=name,
            epochs=epochs,
            batch_size=bs,
            learning_rate=lr,
            random_seed=42,
            activate=False,
            pretrained=pretrained,
        )
        logger.info(
            "Finished %s | acc=%s f1=%s roc_auc=%s map50=%s iou=%s inf_ms=%s duration=%ss",
            arch,
            mv.accuracy,
            mv.f1_score,
            mv.roc_auc,
            mv.map_50,
            mv.iou_score,
            mv.avg_inference_ms,
            exp.duration_seconds,
        )
        if arch in {"CNN", "EFFICIENTNET_B0", "RESNET50"}:
            trained_classifiers.append(mv)
        else:
            activate_model_version(mv)

    # Activate best classifier based on measured held-out F1-score / accuracy
    if trained_classifiers:
        best_cls = max(
            trained_classifiers,
            key=lambda m: ((m.f1_score or 0.0), (m.accuracy or 0.0)),
        )
        activate_model_version(best_cls)
        logger.info("Activated best classifier: %s (acc=%s, f1=%s)", best_cls.name, best_cls.accuracy, best_cls.f1_score)

    # Run real inference on held-out test images to populate realistic inspection history
    if Inspection.objects.count() == 0:
        test_samples = list(
            dataset.images.select_related("defect_category")
            .filter(split=DatasetImage.SPLIT_TEST, is_valid=True, is_duplicate=False)
            .order_by("defect_category__is_defect_free", "id")[:12]
        )
        for idx, sample in enumerate(test_samples, start=1):
            img_path = Path(sample.file_path)
            if not img_path.exists():
                continue
            ins = Inspection(
                inspector=admin,
                batch_id=f"AITEX-LOT-{100 + (idx // 3)}",
                fabric_type="AITEX Woven Cotton",
                loom_id=f"LOOM-0{(idx % 4) + 1}",
                notes="Initial validation inspection from held-out AITEX test split.",
            )
            with open(img_path, "rb") as f:
                ins.original_image.save(img_path.name, File(f), save=False)
            ins.save()
            execute_inspection_inference(ins)
            logger.info(
                "Sample inspection %s -> %s (%s, %.1f%% conf, %.2f%% area)",
                ins.inspection_code,
                ins.quality_status,
                ins.predicted_category.name if ins.predicted_category else "N/A",
                ins.confidence_score * 100,
                ins.defect_area_percentage,
            )


if __name__ == "__main__":
    main()
