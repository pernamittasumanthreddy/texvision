"""Download and prepare the public AITEX Fabric Image Database for TexVision AI."""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml_engine.datasets.adapters import AITEX_DEFECT_CODE_MAP

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("prepare_aitex")

RAW_CLONE_DIR = PROJECT_ROOT / "data" / "raw" / "jraad_aitex"
RAW_AITEX_DIR = RAW_CLONE_DIR / "data" / "aitex"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed" / "aitex_patches"
FIXTURES_DIR = PROJECT_ROOT / "tests" / "fixtures" / "sample_fabrics"

FILENAME_PATTERN = re.compile(r"(?P<sample>\d+)_(?P<defect>\d{3})_(?P<fabric>\d+)", re.IGNORECASE)
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


def download_aitex_sparse() -> Path:
    """Shallow sparse-checkout of the AITEX dataset folder from jraad/fabric_defect_detection."""
    if RAW_AITEX_DIR.exists() and any(RAW_AITEX_DIR.rglob("*.png")):
        logger.info("Using existing raw AITEX files at %s", RAW_AITEX_DIR)
        return RAW_AITEX_DIR

    RAW_CLONE_DIR.parent.mkdir(parents=True, exist_ok=True)
    if RAW_CLONE_DIR.exists():
        shutil.rmtree(RAW_CLONE_DIR)

    logger.info("Cloning AITEX dataset subset from GitHub (jraad/fabric_defect_detection)...")
    subprocess.run(
        [
            "git",
            "clone",
            "--depth",
            "1",
            "--filter=blob:none",
            "--sparse",
            "https://github.com/jraad/fabric_defect_detection.git",
            str(RAW_CLONE_DIR),
        ],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(RAW_CLONE_DIR), "sparse-checkout", "set", "data/aitex"],
        check=True,
    )
    return RAW_AITEX_DIR


def extract_patches(aitex_dir: Path, out_dir: Path, patch_size: int = 256, max_clean_per_strip: int = 2) -> dict[str, int]:
    """
    Slice 4096x256 AITEX fabric strips into 256x256 square textile patches with masks.
    Defective patches are extracted wherever the ground-truth mask indicates real defect pixels.
    """
    if out_dir.exists():
        shutil.rmtree(out_dir)
    masks_out_dir = out_dir / "masks"
    masks_out_dir.mkdir(parents=True, exist_ok=True)

    mask_lookup: dict[str, Path] = {}
    for p in aitex_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS and "mask" in str(p).lower():
            clean_stem = p.stem.replace("_mask", "")
            mask_lookup[clean_stem] = p

    counts: dict[str, int] = {}

    def _save_patch(category: str, name: str, img_patch: np.ndarray, mask_patch: np.ndarray | None = None) -> None:
        cat_dir = out_dir / category
        cat_dir.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(cat_dir / name), img_patch)
        if mask_patch is not None:
            cv2.imwrite(str(masks_out_dir / name), mask_patch)
        counts[category] = counts.get(category, 0) + 1

    # 1. Process Defect_images using Mask_images ground truth
    defect_dir = aitex_dir / "Defect_images"
    for img_path in sorted(defect_dir.rglob("*")):
        if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTS:
            continue
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h, w = img.shape[:2]

        match = FILENAME_PATTERN.search(img_path.stem)
        defect_code = match.group("defect") if match else "019"
        category = AITEX_DEFECT_CODE_MAP.get(defect_code, "Surface Abnormalities")

        mask_path = mask_lookup.get(img_path.stem)
        if mask_path is None:
            continue
        mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
        if mask is None:
            continue
        if mask.shape[:2] != (h, w):
            mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)

        stride = patch_size // 2
        saved_clean = 0
        for x0 in range(0, max(1, w - patch_size + 1), stride):
            x1 = min(w, x0 + patch_size)
            if x1 - x0 < patch_size:
                x0 = max(0, w - patch_size)
                x1 = w
            y0 = 0
            y1 = min(h, patch_size)
            img_crop = img[y0:y1, x0:x1]
            mask_crop = mask[y0:y1, x0:x1]
            if img_crop.shape[0] != patch_size or img_crop.shape[1] != patch_size:
                img_crop = cv2.resize(img_crop, (patch_size, patch_size))
                mask_crop = cv2.resize(mask_crop, (patch_size, patch_size), interpolation=cv2.INTER_NEAREST)

            defect_px = int(np.count_nonzero(mask_crop > 127))
            if defect_px >= 40:
                patch_name = f"{img_path.stem}_x{x0}.png"
                _save_patch(category, patch_name, img_crop, (mask_crop > 127).astype(np.uint8) * 255)
            elif defect_px == 0 and saved_clean < 1:
                # Also extract one clean patch away from defects
                patch_name = f"{img_path.stem}_clean_x{x0}.png"
                _save_patch("Defect-Free Fabric", patch_name, img_crop, np.zeros((patch_size, patch_size), dtype=np.uint8))
                saved_clean += 1

    # 2. Process NODefect_images
    nodefect_dir = aitex_dir / "NODefect_images"
    for img_path in sorted(nodefect_dir.rglob("*")):
        if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTS:
            continue
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h, w = img.shape[:2]
        step = max(patch_size, (w - patch_size) // max(1, max_clean_per_strip))
        taken = 0
        for x0 in range(0, max(1, w - patch_size + 1), step):
            if taken >= max_clean_per_strip:
                break
            img_crop = img[0 : min(h, patch_size), x0 : x0 + patch_size]
            if img_crop.shape[0] != patch_size or img_crop.shape[1] != patch_size:
                img_crop = cv2.resize(img_crop, (patch_size, patch_size))
            patch_name = f"nodefect_{img_path.stem}_x{x0}.png"
            _save_patch("Defect-Free Fabric", patch_name, img_crop, np.zeros((patch_size, patch_size), dtype=np.uint8))
            taken += 1

    # 3. Copy representative real fixtures for tests & demo inspection
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    for cat_dir in sorted(out_dir.iterdir()):
        if not cat_dir.is_dir() or cat_dir.name == "masks":
            continue
        imgs = sorted(cat_dir.glob("*.png"))
        if imgs:
            slug = cat_dir.name.lower().replace(" ", "_")
            shutil.copy2(imgs[0], FIXTURES_DIR / f"{slug}_sample.png")

    logger.info("Extracted AITEX patch counts: %s", counts)
    return counts


if __name__ == "__main__":
    aitex_root = download_aitex_sparse()
    extract_patches(aitex_root, PROCESSED_DIR)
