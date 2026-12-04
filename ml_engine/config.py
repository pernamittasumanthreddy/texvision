"""Shared ML constants, deterministic seeding, and default textile defect taxonomy."""

from __future__ import annotations

import os
import random
from pathlib import Path

import numpy as np
import torch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHECKPOINTS_DIR = PROJECT_ROOT / "ml_engine" / "checkpoints"
CHECKPOINTS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_SEED = 42
DEFAULT_IMAGE_SIZE = 224
SEGMENTATION_IMAGE_SIZE = 256
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)

DEFAULT_DEFECT_CATEGORIES = [
    {
        "name": "Defect-Free Fabric",
        "slug": "defect-free-fabric",
        "description": "Normal woven or knitted textile surface free of structural or surface flaws.",
        "color_hex": "#16A34A",
        "severity_weight": 0.0,
        "is_defect_free": True,
    },
    {
        "name": "Holes",
        "slug": "holes",
        "description": "Puncture, tear, or open void breaking both warp and weft yarns.",
        "color_hex": "#DC2626",
        "severity_weight": 1.5,
        "is_defect_free": False,
    },
    {
        "name": "Stains",
        "slug": "stains",
        "description": "Color contamination, dye blotch, or chemical residue discoloration.",
        "color_hex": "#EA580C",
        "severity_weight": 1.1,
        "is_defect_free": False,
    },
    {
        "name": "Broken Yarn",
        "slug": "broken-yarn",
        "description": "Ruptured warp or weft filament creating a discontinuous thread line.",
        "color_hex": "#D97706",
        "severity_weight": 1.3,
        "is_defect_free": False,
    },
    {
        "name": "Missing Yarn",
        "slug": "missing-yarn",
        "description": "Missing pick or warp end leaving a linear gap across the weave.",
        "color_hex": "#B45309",
        "severity_weight": 1.35,
        "is_defect_free": False,
    },
    {
        "name": "Oil Spots",
        "slug": "oil-spots",
        "description": "Lubricant or machine oil droplets absorbed into the fabric weave.",
        "color_hex": "#9A3412",
        "severity_weight": 1.2,
        "is_defect_free": False,
    },
    {
        "name": "Slubs",
        "slug": "slubs",
        "description": "Thickened, unevenly spun yarn lump embedded in the woven pattern.",
        "color_hex": "#CA8A04",
        "severity_weight": 0.9,
        "is_defect_free": False,
    },
    {
        "name": "Weaving Irregularities",
        "slug": "weaving-irregularities",
        "description": "Reed marks, double picks, or local density distortion in the weave.",
        "color_hex": "#E11D48",
        "severity_weight": 1.25,
        "is_defect_free": False,
    },
    {
        "name": "Thread Defects",
        "slug": "thread-defects",
        "description": "Loose ends, knots, snags, or tangled surface threads.",
        "color_hex": "#F97316",
        "severity_weight": 1.0,
        "is_defect_free": False,
    },
    {
        "name": "Surface Abnormalities",
        "slug": "surface-abnormalities",
        "description": "Creases, abrasion fuzz, or localized surface texture anomalies.",
        "color_hex": "#7C2D12",
        "severity_weight": 0.95,
        "is_defect_free": False,
    },
]


def set_seed(seed: int = DEFAULT_SEED) -> None:
    """Set deterministic seeds across Python, NumPy, and PyTorch."""
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def get_device() -> torch.device:
    """Return CUDA device when available, otherwise CPU."""
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")
