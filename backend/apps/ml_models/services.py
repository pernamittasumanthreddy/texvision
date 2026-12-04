"""Services connecting Django ModelVersion & TrainingExperiment to PyTorch trainers."""

from __future__ import annotations

from django.utils import timezone
from django.utils.text import slugify

from apps.datasets.models import DatasetImage, FabricDataset
from apps.ml_models.models import ModelVersion, TrainingExperiment
from ml_engine.inference.engine import MODEL_REGISTRY
from ml_engine.training.trainer import (
    LabeledImageItem,
    train_classification_model,
    train_unet_segmenter,
    train_yolo_detector,
)


def activate_model_version(model_version: ModelVersion) -> ModelVersion:
    """Set model_version active within its family (classifiers vs segmenters vs detectors)."""
    if model_version.status != ModelVersion.STATUS_TRAINED:
        raise ValueError("Only trained models can be activated for inference.")

    if model_version.architecture in {
        ModelVersion.ARCH_CNN,
        ModelVersion.ARCH_RESNET50,
        ModelVersion.ARCH_EFFICIENTNET_B0,
    }:
        ModelVersion.objects.filter(
            architecture__in=[
                ModelVersion.ARCH_CNN,
                ModelVersion.ARCH_RESNET50,
                ModelVersion.ARCH_EFFICIENTNET_B0,
            ],
            is_active=True,
        ).update(is_active=False)
    else:
        ModelVersion.objects.filter(
            architecture=model_version.architecture,
            is_active=True,
        ).update(is_active=False)

    model_version.is_active = True
    model_version.save(update_fields=["is_active", "updated_at"])
    MODEL_REGISTRY.invalidate()
    return model_version


def run_training_pipeline(
    dataset: FabricDataset,
    architecture: str,
    version_tag: str,
    user=None,
    name: str | None = None,
    epochs: int = 6,
    batch_size: int = 16,
    learning_rate: float = 1e-3,
    random_seed: int = 42,
    activate: bool = False,
    pretrained: bool = True,
) -> tuple[ModelVersion, TrainingExperiment]:
    """Execute reproducible training and held-out test evaluation for a dataset version."""
    valid_images = list(
        dataset.images.select_related("defect_category")
        .filter(is_valid=True, is_duplicate=False, defect_category__isnull=False)
        .order_by("id")
    )
    if not valid_images:
        raise ValueError("Dataset contains no valid labeled images for training.")

    class_names = sorted({img.defect_category.name for img in valid_images})
    class_to_idx = {c: i for i, c in enumerate(class_names)}

    train_items: list[LabeledImageItem] = []
    val_items: list[LabeledImageItem] = []
    test_items: list[LabeledImageItem] = []

    for img in valid_images:
        item = LabeledImageItem(
            image_path=img.file_path,
            label_idx=class_to_idx[img.defect_category.name],
            mask_path=img.mask_path or None,
            is_defect_free=img.defect_category.is_defect_free,
        )
        if img.split == DatasetImage.SPLIT_VAL:
            val_items.append(item)
        elif img.split == DatasetImage.SPLIT_TEST:
            test_items.append(item)
        else:
            train_items.append(item)

    if not train_items or not test_items:
        raise ValueError("Dataset must have non-empty train and test splits before training.")

    display_name = name or f"{dict(ModelVersion.ARCH_CHOICES).get(architecture, architecture)} ({dataset.name})"
    mv, _ = ModelVersion.objects.update_or_create(
        architecture=architecture,
        version_tag=version_tag,
        defaults={
            "name": display_name,
            "dataset": dataset,
            "num_classes": len(class_names),
            "class_names": class_names,
            "input_size": 128 if architecture == ModelVersion.ARCH_UNET else 224,
            "status": ModelVersion.STATUS_PENDING,
            "created_by": user,
        },
    )

    exp = TrainingExperiment.objects.create(
        model_version=mv,
        dataset=dataset,
        epochs=epochs,
        batch_size=batch_size,
        learning_rate=learning_rate,
        random_seed=random_seed,
        augmentation_config={"horizontal_flip": True, "vertical_flip": True, "rotation_degrees": 15},
        status=TrainingExperiment.STATUS_RUNNING,
        created_by=user,
    )

    ckpt_name = f"{slugify(architecture)}_{slugify(version_tag)}.pt"
    try:
        if architecture in {ModelVersion.ARCH_CNN, ModelVersion.ARCH_RESNET50, ModelVersion.ARCH_EFFICIENTNET_B0}:
            out = train_classification_model(
                architecture=architecture,
                train_items=train_items,
                val_items=val_items,
                test_items=test_items,
                class_names=class_names,
                checkpoint_filename=ckpt_name,
                epochs=epochs,
                batch_size=batch_size,
                learning_rate=learning_rate,
                seed=random_seed,
                pretrained=pretrained,
            )
        elif architecture == ModelVersion.ARCH_UNET:
            out = train_unet_segmenter(
                train_items=train_items,
                val_items=val_items,
                test_items=test_items,
                class_names=class_names,
                checkpoint_filename=ckpt_name,
                epochs=epochs,
                batch_size=min(batch_size, 8),
                learning_rate=learning_rate,
                seed=random_seed,
            )
        elif architecture == ModelVersion.ARCH_YOLO:
            out = train_yolo_detector(
                train_items=train_items,
                val_items=val_items,
                test_items=test_items,
                class_names=class_names,
                checkpoint_filename=ckpt_name,
                epochs=epochs,
                batch_size=batch_size,
                learning_rate=learning_rate,
                seed=random_seed,
            )
        else:
            raise ValueError(f"Unsupported architecture: {architecture}")

        metrics = out["metrics"]
        history = out["history"]

        mv.file_path = out["checkpoint_path"]
        mv.accuracy = metrics.get("accuracy")
        mv.precision = metrics.get("precision")
        mv.recall = metrics.get("recall")
        mv.f1_score = metrics.get("f1_score")
        mv.roc_auc = metrics.get("roc_auc")
        mv.map_50 = metrics.get("map_50")
        mv.iou_score = metrics.get("iou_score")
        mv.avg_inference_ms = metrics.get("avg_inference_ms")
        mv.confusion_matrix = metrics.get("confusion_matrix", [])
        mv.classification_report = metrics.get("classification_report", {})
        mv.status = ModelVersion.STATUS_TRAINED
        mv.save()

        exp.train_loss_history = history.get("train_loss", [])
        exp.val_loss_history = history.get("val_loss", [])
        exp.train_acc_history = history.get("train_acc", [])
        exp.val_acc_history = history.get("val_acc", [])
        exp.duration_seconds = out["duration_seconds"]
        exp.status = TrainingExperiment.STATUS_COMPLETED
        exp.completed_at = timezone.now()
        exp.save()

        if activate:
            activate_model_version(mv)

    except Exception as exc:
        mv.status = ModelVersion.STATUS_FAILED
        mv.notes = str(exc)
        mv.save(update_fields=["status", "notes", "updated_at"])
        exp.status = TrainingExperiment.STATUS_FAILED
        exp.error_message = str(exc)
        exp.completed_at = timezone.now()
        exp.save(update_fields=["status", "error_message", "completed_at"])
        raise

    return mv, exp
