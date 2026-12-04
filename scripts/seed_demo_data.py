"""Seed initial RBAC roles, demo accounts, defect categories, severity rules, and AITEX dataset."""

from __future__ import annotations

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

from apps.authentication.models import User, UserRole
from apps.datasets.models import FabricDataset
from apps.datasets.services import ingest_directory_into_dataset
from apps.detection.models import DefectCategory
from apps.inspections.models import SeverityThresholdConfig

from ml_engine.config import DEFAULT_DEFECT_CATEGORIES


def seed_roles_and_users() -> User:
    roles_spec = [
        (
            UserRole.ADMIN,
            "Administrator",
            "Full system access: manage users, datasets, model training, severity rules, and inspections.",
            {"manage_users": True, "manage_datasets": True, "manage_models": True, "inspect": True, "reports": True},
        ),
        (
            UserRole.QUALITY_INSPECTOR,
            "Quality Inspector",
            "Perform fabric image inspections, view localization results, and generate inspection reports.",
            {"manage_users": False, "manage_datasets": False, "manage_models": False, "inspect": True, "reports": True},
        ),
        (
            UserRole.PRODUCTION_MANAGER,
            "Production Manager",
            "Monitor production quality analytics, trends, thresholds, and batch inspection reports.",
            {"manage_users": False, "manage_datasets": False, "manage_models": False, "inspect": False, "reports": True},
        ),
    ]
    role_map = {}
    for code, name, desc, perms in roles_spec:
        role, _ = UserRole.objects.update_or_create(
            code=code,
            defaults={"name": name, "description": desc, "permissions": perms},
        )
        role_map[code] = role

    users_spec = [
        ("admin", "admin@texvision.ai", "Dr. Elena Vance", UserRole.ADMIN, "AI Quality Engineering", "EMP-1001", "Admin@12345", True),
        ("inspector", "inspector@texvision.ai", "Marcus Chen", UserRole.QUALITY_INSPECTOR, "Loom Floor QA", "EMP-2042", "Inspector@12345", False),
        ("manager", "manager@texvision.ai", "Priya Nair", UserRole.PRODUCTION_MANAGER, "Mill Operations", "EMP-3010", "Manager@12345", False),
    ]

    admin_user = None
    for username, email, full_name, role_code, dept, emp_id, password, is_super in users_spec:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "full_name": full_name,
                "role": role_map[role_code],
                "department": dept,
                "employee_id": emp_id,
                "is_staff": is_super,
                "is_superuser": is_super,
            },
        )
        if created:
            user.set_password(password)
            user.save()
        if username == "admin":
            admin_user = user
    return admin_user


def seed_categories_and_thresholds(admin_user: User) -> None:
    for item in DEFAULT_DEFECT_CATEGORIES:
        DefectCategory.objects.update_or_create(
            slug=item["slug"],
            defaults={
                "name": item["name"],
                "description": item["description"],
                "color_hex": item["color_hex"],
                "severity_weight": item["severity_weight"],
                "is_defect_free": item["is_defect_free"],
                "is_active": True,
            },
        )

    if not SeverityThresholdConfig.objects.filter(is_active=True).exists():
        SeverityThresholdConfig.objects.create(
            name="Standard Industrial Thresholds",
            low_max_area_pct=1.5,
            medium_max_area_pct=5.0,
            low_max_defects=1,
            medium_max_defects=3,
            pass_max_severity_score=0.15,
            warning_max_severity_score=0.45,
            min_confidence_threshold=0.45,
            is_active=True,
            updated_by=admin_user,
        )


def seed_aitex_dataset(admin_user: User) -> FabricDataset | None:
    patches_dir = PROJECT_ROOT / "data" / "processed" / "aitex_patches"
    if not patches_dir.exists():
        print(f"AITEX patches directory not found at {patches_dir}; skipping dataset ingestion.")
        return None

    dataset, created = FabricDataset.objects.get_or_create(
        name="AITEX Fabric Image Database (Patches)",
        version="v1.0",
        defaults={
            "source_type": FabricDataset.SOURCE_GENERIC,
            "description": (
                "256x256 square fabric patches and binary segmentation masks extracted from the "
                "public AITEX Textile Defect Database covering 7 fabric structures."
            ),
            "license_info": "AITEX / UPV Public Research Textile Dataset",
            "root_path": str(patches_dir),
            "preprocessing_config": {"patch_size": 256, "clahe": True, "normalization": "imagenet"},
            "created_by": admin_user,
        },
    )
    if created or dataset.total_images == 0:
        ingest_directory_into_dataset(dataset, patches_dir, auto_split=True, seed=42)
    print(
        f"Dataset ready: {dataset.name} {dataset.version} | total={dataset.total_images} "
        f"valid={dataset.valid_images} dup={dataset.duplicate_images} "
        f"train={dataset.train_count} val={dataset.val_count} test={dataset.test_count}"
    )
    return dataset


if __name__ == "__main__":
    admin = seed_roles_and_users()
    seed_categories_and_thresholds(admin)
    seed_aitex_dataset(admin)
    print("Database seeding completed successfully.")
