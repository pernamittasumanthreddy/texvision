"""Dataset adapters supporting AITEX, TILDA, generic folder layouts, and custom uploads."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

AITEX_DEFECT_CODE_MAP = {
    "000": "Defect-Free Fabric",
    "002": "Broken Yarn",
    "006": "Missing Yarn",
    "010": "Broken Yarn",
    "016": "Weaving Irregularities",
    "019": "Surface Abnormalities",
    "022": "Thread Defects",
    "023": "Stains",
    "025": "Oil Spots",
    "027": "Holes",
    "029": "Slubs",
    "030": "Weaving Irregularities",
    "036": "Surface Abnormalities",
}

TILDA_CLASS_MAP = {
    "e0": "Defect-Free Fabric",
    "e1": "Holes",
    "e2": "Stains",
    "e3": "Oil Spots",
    "e4": "Broken Yarn",
    "e5": "Missing Yarn",
    "e6": "Weaving Irregularities",
    "e7": "Slubs",
    "good": "Defect-Free Fabric",
    "defect_free": "Defect-Free Fabric",
}

NORMALIZED_CATEGORY_ALIASES = {
    "defect-free": "Defect-Free Fabric",
    "defect_free": "Defect-Free Fabric",
    "defect free": "Defect-Free Fabric",
    "good": "Defect-Free Fabric",
    "normal": "Defect-Free Fabric",
    "nodfect": "Defect-Free Fabric",
    "nodefect": "Defect-Free Fabric",
    "hole": "Holes",
    "holes": "Holes",
    "cut": "Holes",
    "stain": "Stains",
    "stains": "Stains",
    "color_stain": "Stains",
    "broken_yarn": "Broken Yarn",
    "broken yarn": "Broken Yarn",
    "broken_end": "Broken Yarn",
    "broken_pick": "Broken Yarn",
    "missing_yarn": "Missing Yarn",
    "missing yarn": "Missing Yarn",
    "missing_pick": "Missing Yarn",
    "oil": "Oil Spots",
    "oil_spot": "Oil Spots",
    "oil_spots": "Oil Spots",
    "oil spots": "Oil Spots",
    "slub": "Slubs",
    "slubs": "Slubs",
    "weaving_irregularities": "Weaving Irregularities",
    "weaving irregularities": "Weaving Irregularities",
    "weave_defect": "Weaving Irregularities",
    "thread": "Thread Defects",
    "thread_defects": "Thread Defects",
    "thread defects": "Thread Defects",
    "surface_abnormalities": "Surface Abnormalities",
    "surface abnormalities": "Surface Abnormalities",
}


def normalize_category_name(raw_label: str) -> str:
    """Map raw folder or code names onto canonical TexVision defect categories."""
    cleaned = raw_label.strip().lower().replace("-", "_")
    if cleaned in NORMALIZED_CATEGORY_ALIASES:
        return NORMALIZED_CATEGORY_ALIASES[cleaned]
    return raw_label.replace("_", " ").replace("-", " ").strip().title()


@dataclass
class DatasetSampleRecord:
    image_path: Path
    category_name: str
    mask_path: Path | None = None
    bounding_boxes: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


class BaseDatasetAdapter(ABC):
    """Interface for adapting external textile defect datasets into TexVision format."""

    source_type: str = "GENERIC"

    @abstractmethod
    def scan(self, root_dir: str | Path) -> list[DatasetSampleRecord]:
        """Discover image samples, labels, and optional masks from root_dir."""


class GenericFolderAdapter(BaseDatasetAdapter):
    """Reads datasets structured as `<root>/<class_name>/*.png` or `<root>/<split>/<class_name>/*.png`."""

    source_type = "GENERIC"

    def scan(self, root_dir: str | Path) -> list[DatasetSampleRecord]:
        root = Path(root_dir)
        if not root.exists():
            return []

        records: list[DatasetSampleRecord] = []
        masks_dir = root / "masks"

        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            if any("mask" in p.lower() for p in path.parts):
                continue
            rel_parts = path.relative_to(root).parts
            if len(rel_parts) >= 2:
                raw_label = rel_parts[-2]
                if raw_label.lower() in {"images", "train", "val", "test"} and len(rel_parts) >= 3:
                    raw_label = rel_parts[-3]
            else:
                raw_label = "Surface Abnormalities"

            category = normalize_category_name(raw_label)
            candidate_mask = None
            if masks_dir.exists():
                for ext in (".png", ".bmp", ".jpg"):
                    m = masks_dir / f"{path.stem}{ext}"
                    if m.exists():
                        candidate_mask = m
                        break

            records.append(
                DatasetSampleRecord(
                    image_path=path,
                    category_name=category,
                    mask_path=candidate_mask,
                )
            )
        return records


class AITEXAdapter(BaseDatasetAdapter):
    """Adapter for the AITEX Fabric Image Database (Defect_images / NODefect_images / Mask_images)."""

    source_type = "AITEX"
    FILENAME_PATTERN = re.compile(r"(?P<sample>\d+)_(?P<defect>\d{3})_(?P<fabric>\d+)", re.IGNORECASE)

    def scan(self, root_dir: str | Path) -> list[DatasetSampleRecord]:
        root = Path(root_dir)
        if not root.exists():
            return []

        mask_lookup: dict[str, Path] = {}
        for path in root.rglob("*"):
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                if "mask" in str(path.parent).lower() or "_mask" in path.stem.lower():
                    clean_stem = path.stem.replace("_mask", "")
                    mask_lookup[clean_stem] = path

        records: list[DatasetSampleRecord] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            if "mask" in str(path.parent).lower() or "_mask" in path.stem.lower():
                continue

            match = self.FILENAME_PATTERN.search(path.stem)
            if "nodefect" in str(path.parent).lower() or (match and match.group("defect") == "000"):
                category = "Defect-Free Fabric"
                defect_code = "000"
            elif match:
                defect_code = match.group("defect")
                category = AITEX_DEFECT_CODE_MAP.get(defect_code, "Surface Abnormalities")
            else:
                category = normalize_category_name(path.parent.name)
                defect_code = "unknown"

            mask_path = mask_lookup.get(path.stem)
            records.append(
                DatasetSampleRecord(
                    image_path=path,
                    category_name=category,
                    mask_path=mask_path,
                    metadata={"aitex_defect_code": defect_code},
                )
            )
        return records


class TILDAAdapter(BaseDatasetAdapter):
    """Adapter for TILDA Textile Texture Database conventions."""

    source_type = "TILDA"
    ERROR_CODE_PATTERN = re.compile(r"(?:^|[_\-/])(e[0-7])(?:[_\-./]|$)", re.IGNORECASE)

    def scan(self, root_dir: str | Path) -> list[DatasetSampleRecord]:
        root = Path(root_dir)
        if not root.exists():
            return []

        records: list[DatasetSampleRecord] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            match = self.ERROR_CODE_PATTERN.search(str(path.relative_to(root)))
            if match:
                code = match.group(1).lower()
                category = TILDA_CLASS_MAP.get(code, "Surface Abnormalities")
            else:
                category = normalize_category_name(path.parent.name)
            records.append(DatasetSampleRecord(image_path=path, category_name=category))
        return records


def get_dataset_adapter(source_type: str) -> BaseDatasetAdapter:
    """Return the appropriate adapter for a given dataset source type."""
    mapping = {
        "AITEX": AITEXAdapter(),
        "TILDA": TILDAAdapter(),
        "GENERIC": GenericFolderAdapter(),
        "CUSTOM": GenericFolderAdapter(),
    }
    return mapping.get(source_type.upper(), GenericFolderAdapter())
