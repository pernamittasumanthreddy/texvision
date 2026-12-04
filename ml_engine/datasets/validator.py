"""Image validation, cryptographic hashing, and perceptual duplicate detection."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "BMP", "TIFF", "WEBP"}


@dataclass
class ImageValidationResult:
    is_valid: bool
    width: int = 0
    height: int = 0
    image_format: str = ""
    file_size_bytes: int = 0
    sha256_hash: str = ""
    perceptual_hash: str = ""
    notes: str = ""


def compute_dhash(image: Image.Image, hash_size: int = 8) -> str:
    """Compute a 64-bit difference perceptual hash (dHash) for near-duplicate detection."""
    gray = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = "".join("1" if val else "0" for val in diff.flatten())
    return f"{int(bits, 2):016x}"


def hamming_distance_hex(hash_a: str, hash_b: str) -> int:
    """Compute Hamming distance between two hex perceptual hashes."""
    if not hash_a or not hash_b or len(hash_a) != len(hash_b):
        return 999
    xor_val = int(hash_a, 16) ^ int(hash_b, 16)
    return xor_val.bit_count()


def validate_image_file(
    file_path: str | Path,
    min_width: int = 32,
    min_height: int = 32,
    max_size_bytes: int = 20 * 1024 * 1024,
) -> ImageValidationResult:
    """Validate an image on disk for format, integrity, dimensions, and hashes."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        return ImageValidationResult(is_valid=False, notes="File does not exist.")

    file_size = path.stat().st_size
    if file_size == 0:
        return ImageValidationResult(is_valid=False, file_size_bytes=0, notes="File is empty.")
    if file_size > max_size_bytes:
        return ImageValidationResult(
            is_valid=False,
            file_size_bytes=file_size,
            notes=f"File exceeds maximum allowed size ({max_size_bytes} bytes).",
        )

    raw_bytes = path.read_bytes()
    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()

    try:
        with Image.open(path) as img:
            img_format = (img.format or "").upper()
            img.verify()
        with Image.open(path) as img_loaded:
            width, height = img_loaded.size
            if img_format not in ALLOWED_FORMATS:
                return ImageValidationResult(
                    is_valid=False,
                    width=width,
                    height=height,
                    image_format=img_format,
                    file_size_bytes=file_size,
                    sha256_hash=sha256_hash,
                    notes=f"Unsupported image format: {img_format}",
                )
            if width < min_width or height < min_height:
                return ImageValidationResult(
                    is_valid=False,
                    width=width,
                    height=height,
                    image_format=img_format,
                    file_size_bytes=file_size,
                    sha256_hash=sha256_hash,
                    notes=f"Image resolution {width}x{height} below minimum {min_width}x{min_height}.",
                )
            dhash = compute_dhash(img_loaded)
            return ImageValidationResult(
                is_valid=True,
                width=width,
                height=height,
                image_format=img_format,
                file_size_bytes=file_size,
                sha256_hash=sha256_hash,
                perceptual_hash=dhash,
                notes="Valid image",
            )
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        return ImageValidationResult(
            is_valid=False,
            file_size_bytes=file_size,
            sha256_hash=sha256_hash,
            notes=f"Corrupted or unreadable image: {exc}",
        )
