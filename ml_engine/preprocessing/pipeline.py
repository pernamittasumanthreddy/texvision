"""OpenCV & Torchvision image preprocessing, weave enhancement, and augmentation."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image
from torchvision import transforms

from ml_engine.config import DEFAULT_IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD


def apply_clahe_rgb(image_rgb: np.ndarray, clip_limit: float = 2.0) -> np.ndarray:
    """Enhance local contrast on fabric surface using LAB-space CLAHE."""
    lab = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
    cl = clahe.apply(l_ch)
    merged = cv2.merge((cl, a_ch, b_ch))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2RGB)


def load_rgb_image(image_source: str | Path | Image.Image | np.ndarray) -> np.ndarray:
    """Load an image from disk, PIL, or ndarray into an RGB uint8 NumPy array."""
    if isinstance(image_source, np.ndarray):
        if image_source.ndim == 2:
            return cv2.cvtColor(image_source, cv2.COLOR_GRAY2RGB)
        return image_source[:, :, :3].copy()
    if isinstance(image_source, Image.Image):
        return np.asarray(image_source.convert("RGB"), dtype=np.uint8)
    with Image.open(image_source) as img:
        return np.asarray(img.convert("RGB"), dtype=np.uint8)


def build_classification_transforms(
    image_size: int = DEFAULT_IMAGE_SIZE,
    is_train: bool = False,
    augment_config: dict | None = None,
) -> transforms.Compose:
    """Build reproducible PyTorch transforms for textile classification."""
    cfg = augment_config or {}
    if not is_train:
        return transforms.Compose(
            [
                transforms.Resize((image_size, image_size)),
                transforms.ToTensor(),
                transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            ]
        )

    ops: list = [transforms.Resize((image_size, image_size))]
    if cfg.get("horizontal_flip", True):
        ops.append(transforms.RandomHorizontalFlip(p=0.5))
    if cfg.get("vertical_flip", True):
        ops.append(transforms.RandomVerticalFlip(p=0.5))
    rotation_deg = int(cfg.get("rotation_degrees", 15))
    if rotation_deg > 0:
        ops.append(transforms.RandomRotation(degrees=rotation_deg))
    if cfg.get("color_jitter", True):
        ops.append(transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.1))

    ops.extend(
        [
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ]
    )
    return transforms.Compose(ops)


def preprocess_for_inference(
    image_rgb: np.ndarray,
    image_size: int = DEFAULT_IMAGE_SIZE,
    enhance_contrast: bool = True,
) -> torch.Tensor:
    """Prepare an RGB image array into a normalized (1, C, H, W) tensor."""
    processed = apply_clahe_rgb(image_rgb) if enhance_contrast else image_rgb
    pil_img = Image.fromarray(processed)
    tf = build_classification_transforms(image_size=image_size, is_train=False)
    return tf(pil_img).unsqueeze(0)


def compute_gabor_anomaly_map(image_rgb: np.ndarray) -> np.ndarray:
    """Compute a normalized [0, 1] spatial defect saliency map using multi-scale Gabor + FFT residual."""
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    h, w = gray.shape

    # 1. Local deviation from median weave texture (suppresses regular warp/weft periodicity)
    k = max(15, (min(h, w) // 16) | 1)
    k = min(k, 51)
    local_mean = cv2.GaussianBlur(gray, (k, k), 0)
    residual = np.abs(gray - local_mean)

    # 2. Multi-orientation Gabor filter bank energy deviation
    gabor_responses = []
    for theta in (0.0, np.pi / 4.0, np.pi / 2.0, 3.0 * np.pi / 4.0):
        kernel = cv2.getGaborKernel((15, 15), 3.2, theta, 8.0, 0.5, 0, ktype=cv2.CV_32F)
        filtered = cv2.filter2D(gray, cv2.CV_32F, kernel)
        med = float(np.median(np.abs(filtered)))
        dev = np.abs(np.abs(filtered) - med)
        gabor_responses.append(dev)
    gabor_map = np.mean(gabor_responses, axis=0)

    # 3. Color shift deviation (catches stains & oil spots even with smooth texture)
    lab = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    ab_dist = np.sqrt(
        (lab[:, :, 1] - np.median(lab[:, :, 1])) ** 2
        + (lab[:, :, 2] - np.median(lab[:, :, 2])) ** 2
    ) / 128.0

    # Normalize each component robustly
    def _norm(arr: np.ndarray) -> np.ndarray:
        hi = float(np.percentile(arr, 99.5))
        lo = float(np.percentile(arr, 10.0))
        if hi - lo < 1e-6:
            return np.zeros_like(arr, dtype=np.float32)
        return np.clip((arr - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)

    combined = 0.45 * _norm(residual) + 0.35 * _norm(gabor_map) + 0.20 * _norm(ab_dist)
    combined = cv2.GaussianBlur(combined, (9, 9), 0)
    return np.clip(combined, 0.0, 1.0).astype(np.float32)
