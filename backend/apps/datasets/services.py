"""Dataset ingestion, validation, duplicate detection, and stratified splitting services."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils.text import slugify

from apps.datasets.models import DatasetImage, FabricDataset
from apps.detection.models import DefectCategory
from ml_engine.datasets.adapters import get_dataset_adapter
from ml_engine.datasets.splitter import compute_class_distribution, stratified_split_indices
from ml_engine.datasets.validator import hamming_distance_hex, validate_image_file


def refresh_dataset_statistics(dataset: FabricDataset) -> FabricDataset:
    """Recompute totals, split counts, and class distribution from DatasetImage records."""
    qs = dataset.images.select_related("defect_category").all()
    valid_qs = qs.filter(is_valid=True, is_duplicate=False)
    labels = [
        img.defect_category.name if img.defect_category else "Unlabeled"
        for img in valid_qs
    ]
    dataset.total_images = qs.count()
    dataset.valid_images = valid_qs.count()
    dataset.duplicate_images = qs.filter(is_duplicate=True).count()
    dataset.train_count = valid_qs.filter(split=DatasetImage.SPLIT_TRAIN).count()
    dataset.val_count = valid_qs.filter(split=DatasetImage.SPLIT_VAL).count()
    dataset.test_count = valid_qs.filter(split=DatasetImage.SPLIT_TEST).count()
    dataset.class_distribution = compute_class_distribution(labels)
    dataset.status = FabricDataset.STATUS_READY
    dataset.save()
    return dataset


@transaction.atomic
def ingest_directory_into_dataset(
    dataset: FabricDataset,
    root_dir: str | Path,
    auto_split: bool = True,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> FabricDataset:
    """Scan root_dir using dataset adapter, validate images, detect duplicates, and split."""
    adapter = get_dataset_adapter(dataset.source_type)
    records = adapter.scan(root_dir)

    seen_sha: dict[str, DatasetImage] = {
        img.sha256_hash: img
        for img in dataset.images.filter(is_duplicate=False).exclude(sha256_hash="")
    }
    seen_dhash: list[tuple[str, DatasetImage]] = [
        (img.perceptual_hash, img)
        for img in dataset.images.filter(is_duplicate=False).exclude(perceptual_hash="")
    ]

    category_cache = {c.name.lower(): c for c in DefectCategory.objects.all()}
    created_valid_images: list[DatasetImage] = []

    for rec in records:
        val = validate_image_file(rec.image_path)
        cat_name = rec.category_name
        cat_obj = category_cache.get(cat_name.lower())
        if cat_obj is None:
            cat_obj, _ = DefectCategory.objects.get_or_create(
                slug=slugify(cat_name),
                defaults={
                    "name": cat_name,
                    "is_defect_free": "defect-free" in cat_name.lower(),
                },
            )
            category_cache[cat_name.lower()] = cat_obj

        duplicate_of = None
        is_duplicate = False
        notes = val.notes

        if val.is_valid:
            if val.sha256_hash in seen_sha:
                is_duplicate = True
                duplicate_of = seen_sha[val.sha256_hash]
                notes = f"Exact SHA-256 duplicate of {duplicate_of.filename}"
            else:
                for prev_hash, prev_img in seen_dhash:
                    if hamming_distance_hex(val.perceptual_hash, prev_hash) <= 3:
                        is_duplicate = True
                        duplicate_of = prev_img
                        notes = f"Near-duplicate (perceptual hash) of {prev_img.filename}"
                        break

        img_row = DatasetImage.objects.create(
            dataset=dataset,
            file_path=str(rec.image_path.resolve()),
            filename=rec.image_path.name,
            original_width=val.width,
            original_height=val.height,
            file_size_bytes=val.file_size_bytes,
            sha256_hash=val.sha256_hash,
            perceptual_hash=val.perceptual_hash,
            is_duplicate=is_duplicate,
            duplicate_of=duplicate_of,
            defect_category=cat_obj,
            has_mask=bool(rec.mask_path and rec.mask_path.exists()),
            mask_path=str(rec.mask_path.resolve()) if rec.mask_path else "",
            bounding_boxes=rec.bounding_boxes,
            is_valid=val.is_valid,
            validation_notes=notes,
        )

        if val.is_valid and not is_duplicate:
            seen_sha[val.sha256_hash] = img_row
            seen_dhash.append((val.perceptual_hash, img_row))
            created_valid_images.append(img_row)

    if auto_split and created_valid_images:
        apply_stratified_split(dataset, train_ratio=train_ratio, val_ratio=val_ratio, test_ratio=test_ratio, seed=seed)
    else:
        refresh_dataset_statistics(dataset)

    return dataset


def apply_stratified_split(
    dataset: FabricDataset,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> FabricDataset:
    """Assign stratified train/val/test splits to all valid non-duplicate images in a dataset."""
    valid_imgs = list(dataset.images.select_related("defect_category").filter(is_valid=True, is_duplicate=False).order_by("id"))
    if valid_imgs:
        labels = [img.defect_category.name if img.defect_category else "Unlabeled" for img in valid_imgs]
        splits = stratified_split_indices(
            labels,
            train_ratio=train_ratio,
            val_ratio=val_ratio,
            test_ratio=test_ratio,
            seed=seed,
        )
        for img, sp in zip(valid_imgs, splits):
            img.split = sp
        DatasetImage.objects.bulk_update(valid_imgs, ["split"])

    return refresh_dataset_statistics(dataset)


def extract_uploaded_zip(dataset: FabricDataset, zip_file) -> Path:
    """Safely extract an uploaded ZIP archive into the dataset storage directory."""
    target_dir = Path(settings.DATASETS_STORAGE_DIR) / f"{slugify(dataset.name)}_{slugify(dataset.version)}"
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / "upload.zip"
    with open(zip_path, "wb") as out:
        for chunk in zip_file.chunks():
            out.write(chunk)

    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            dest = (target_dir / member.filename).resolve()
            if not str(dest).startswith(str(target_dir.resolve())):
                raise ValueError("Unsafe path traversal detected in archive.")
        zf.extractall(target_dir)

    zip_path.unlink(missing_ok=True)
    dataset.root_path = str(target_dir)
    dataset.save(update_fields=["root_path"])
    return target_dir


def save_uploaded_images_to_dataset(
    dataset: FabricDataset,
    files: list,
    category_name: str,
) -> FabricDataset:
    """Save uploaded fabric images into dataset directory, validate, deduplicate, and split."""
    target_dir = Path(
        dataset.root_path
        or (Path(settings.DATASETS_STORAGE_DIR) / f"{slugify(dataset.name)}_{slugify(dataset.version)}")
    )
    class_dir = target_dir / slugify(category_name)
    class_dir.mkdir(parents=True, exist_ok=True)

    for f in files:
        safe_name = Path(f.name).name
        dest_path = class_dir / safe_name
        with open(dest_path, "wb") as dst:
            shutil.copyfileobj(f, dst)

    if not dataset.root_path:
        dataset.root_path = str(target_dir)
        dataset.save(update_fields=["root_path"])

    # Re-ingest only newly saved files cleanly
    return ingest_directory_into_dataset(dataset, class_dir.parent, auto_split=True)
