"""Shared Pytest fixtures for TexVision AI."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pytest
from apps.authentication.models import User, UserRole
from apps.detection.models import DefectCategory
from PIL import Image, ImageDraw
from rest_framework.test import APIClient

from ml_engine.config import DEFAULT_DEFECT_CATEGORIES


@pytest.fixture
def roles(db):
    created = {}
    for code, name in UserRole.ROLE_CHOICES:
        role, _ = UserRole.objects.get_or_create(code=code, defaults={"name": name})
        created[code] = role
    return created


@pytest.fixture
def admin_user(db, roles):
    u = User.objects.create_user(
        username="test_admin",
        email="test_admin@texvision.ai",
        password="Password123!",
        full_name="Test Admin",
        role=roles[UserRole.ADMIN],
        is_staff=True,
    )
    return u


@pytest.fixture
def inspector_user(db, roles):
    return User.objects.create_user(
        username="test_inspector",
        email="test_inspector@texvision.ai",
        password="Password123!",
        full_name="Test Inspector",
        role=roles[UserRole.QUALITY_INSPECTOR],
    )


@pytest.fixture
def manager_user(db, roles):
    return User.objects.create_user(
        username="test_manager",
        email="test_manager@texvision.ai",
        password="Password123!",
        full_name="Test Manager",
        role=roles[UserRole.PRODUCTION_MANAGER],
    )


@pytest.fixture
def admin_client(admin_user):
    client = APIClient()
    client.force_authenticate(user=admin_user)
    return client


@pytest.fixture
def inspector_client(inspector_user):
    client = APIClient()
    client.force_authenticate(user=inspector_user)
    return client


@pytest.fixture
def manager_client(manager_user):
    client = APIClient()
    client.force_authenticate(user=manager_user)
    return client


@pytest.fixture
def defect_categories(db):
    cats = []
    for item in DEFAULT_DEFECT_CATEGORIES:
        cat, _ = DefectCategory.objects.get_or_create(
            slug=item["slug"],
            defaults={
                "name": item["name"],
                "description": item["description"],
                "color_hex": item["color_hex"],
                "severity_weight": item["severity_weight"],
                "is_defect_free": item["is_defect_free"],
            },
        )
        cats.append(cat)
    return cats


def make_woven_swatch(has_defect: bool = False, seed: int = 0, size: int = 128) -> Image.Image:
    """Create a deterministic woven-grid PNG swatch for unit testing."""
    rng = np.random.default_rng(seed)
    base = np.full((size, size, 3), 215, dtype=np.int16)
    for i in range(0, size, 4):
        base[i, :, :] -= 18
        base[:, i, :] -= 18
    noise = rng.integers(-6, 7, size=(size, size, 3), dtype=np.int16)
    arr = np.clip(base + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)
    if has_defect:
        draw = ImageDraw.Draw(img)
        draw.ellipse((size // 3, size // 3, size // 2 + 12, size // 2 + 12), fill=(35, 25, 20))
    return img


@pytest.fixture
def sample_image_bytes() -> io.BytesIO:
    img = make_woven_swatch(has_defect=True, seed=7, size=128)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


@pytest.fixture
def sample_dataset_dir(tmp_path: Path) -> Path:
    root = tmp_path / "mini_fabric_ds"
    for cls_name, defective in [("Defect-Free Fabric", False), ("Holes", True)]:
        d = root / cls_name
        d.mkdir(parents=True, exist_ok=True)
        for i in range(6):
            make_woven_swatch(has_defect=defective, seed=i + (100 if defective else 0), size=96).save(
                d / f"swatch_{i}.png"
            )
    return root
