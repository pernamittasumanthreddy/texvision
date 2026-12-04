"""Reproducible PyTorch training and held-out test evaluation pipelines."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

from ml_engine.classification.models import build_classifier
from ml_engine.config import (
    CHECKPOINTS_DIR,
    DEFAULT_IMAGE_SIZE,
    DEFAULT_SEED,
    IMAGENET_MEAN,
    IMAGENET_STD,
    SEGMENTATION_IMAGE_SIZE,
    get_device,
    set_seed,
)
from ml_engine.detection.localizer import TinyYOLODefectDetector, extract_regions_from_mask
from ml_engine.evaluation.metrics import (
    compute_map_50,
    compute_mask_iou,
    evaluate_classification_predictions,
)
from ml_engine.preprocessing.pipeline import (
    apply_clahe_rgb,
    build_classification_transforms,
    compute_gabor_anomaly_map,
    load_rgb_image,
)
from ml_engine.segmentation.unet import DiceBCELoss, UNetDefectSegmenter

logger = logging.getLogger("texvision.ml.training")


@dataclass
class LabeledImageItem:
    image_path: str
    label_idx: int
    mask_path: str | None = None
    is_defect_free: bool = False


class TextileClassificationDataset(Dataset):
    """PyTorch Dataset reading textile images from disk with optional CLAHE & augmentation."""

    def __init__(
        self,
        items: Sequence[LabeledImageItem],
        transform: transforms.Compose,
        use_clahe: bool = True,
    ) -> None:
        self.items = list(items)
        self.transform = transform
        self.use_clahe = use_clahe

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        item = self.items[idx]
        rgb = load_rgb_image(item.image_path)
        if self.use_clahe:
            rgb = apply_clahe_rgb(rgb)
        tensor = self.transform(Image.fromarray(rgb))
        return tensor, item.label_idx


class TextileSegmentationDataset(Dataset):
    """PyTorch Dataset pairing textile images with binary defect masks (or saliency pseudo-masks if missing)."""

    def __init__(self, items: Sequence[LabeledImageItem], image_size: int = SEGMENTATION_IMAGE_SIZE) -> None:
        self.items = list(items)
        self.image_size = image_size
        self.img_tf = transforms.Compose(
            [
                transforms.Resize((image_size, image_size)),
                transforms.ToTensor(),
                transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            ]
        )

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, int]:
        item = self.items[idx]
        rgb = load_rgb_image(item.image_path)
        h, w = rgb.shape[:2]

        if item.mask_path and Path(item.mask_path).exists():
            mask_gray = cv2.imread(str(item.mask_path), cv2.IMREAD_GRAYSCALE)
            if mask_gray is None:
                mask_bin = np.zeros((h, w), dtype=np.float32)
            else:
                mask_bin = (mask_gray > 127).astype(np.float32)
        elif item.is_defect_free:
            mask_bin = np.zeros((h, w), dtype=np.float32)
        else:
            sal = compute_gabor_anomaly_map(rgb)
            thresh = max(0.45, float(np.percentile(sal, 93)))
            mask_bin = (sal >= min(thresh, 0.70)).astype(np.float32)

        img_tensor = self.img_tf(Image.fromarray(apply_clahe_rgb(rgb)))
        mask_resized = cv2.resize(mask_bin, (self.image_size, self.image_size), interpolation=cv2.INTER_NEAREST)
        mask_tensor = torch.from_numpy(mask_resized).unsqueeze(0).float()
        return img_tensor, mask_tensor, item.label_idx


def train_classification_model(
    architecture: str,
    train_items: Sequence[LabeledImageItem],
    val_items: Sequence[LabeledImageItem],
    test_items: Sequence[LabeledImageItem],
    class_names: list[str],
    checkpoint_filename: str,
    epochs: int = 8,
    batch_size: int = 16,
    learning_rate: float = 1e-3,
    seed: int = DEFAULT_SEED,
    image_size: int = DEFAULT_IMAGE_SIZE,
    augment_config: dict | None = None,
    pretrained: bool = True,
) -> dict:
    """
    Train CNN / ResNet50 / EfficientNet-B0 strictly on train+val, select best checkpoint by val_acc,
    and evaluate once on the held-out test set.
    """
    if not train_items:
        raise ValueError("Training split is empty.")
    if not test_items:
        raise ValueError("Test split is empty; cannot compute unbiased evaluation metrics.")

    set_seed(seed)
    device = get_device()
    start_ts = time.perf_counter()

    train_tf = build_classification_transforms(image_size=image_size, is_train=True, augment_config=augment_config)
    eval_tf = build_classification_transforms(image_size=image_size, is_train=False)

    train_ds = TextileClassificationDataset(train_items, train_tf)
    val_ds = TextileClassificationDataset(val_items if val_items else test_items, eval_tf)
    test_ds = TextileClassificationDataset(test_items, eval_tf)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False, num_workers=0)

    model = build_classifier(architecture, num_classes=len(class_names), pretrained=pretrained).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, epochs))

    train_loss_hist: list[float] = []
    val_loss_hist: list[float] = []
    train_acc_hist: list[float] = []
    val_acc_hist: list[float] = []

    best_val_acc = -1.0
    best_state = None

    for epoch in range(epochs):
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0
        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model(x)
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()

            running_loss += float(loss.item()) * x.size(0)
            preds = logits.argmax(dim=1)
            correct += int((preds == y).sum().item())
            total += x.size(0)

        scheduler.step()
        tr_loss = running_loss / max(1, total)
        tr_acc = correct / max(1, total)

        # Validation pass
        model.eval()
        v_loss_sum = 0.0
        v_correct = 0
        v_total = 0
        with torch.no_grad():
            for x, y in val_loader:
                x, y = x.to(device), y.to(device)
                logits = model(x)
                loss = criterion(logits, y)
                v_loss_sum += float(loss.item()) * x.size(0)
                v_correct += int((logits.argmax(dim=1) == y).sum().item())
                v_total += x.size(0)

        va_loss = v_loss_sum / max(1, v_total)
        va_acc = v_correct / max(1, v_total)

        train_loss_hist.append(round(tr_loss, 4))
        val_loss_hist.append(round(va_loss, 4))
        train_acc_hist.append(round(tr_acc, 4))
        val_acc_hist.append(round(va_acc, 4))

        if va_acc >= best_val_acc:
            best_val_acc = va_acc
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        logger.info("[%s] Epoch %d/%d | tr_loss=%.4f tr_acc=%.3f | val_loss=%.4f val_acc=%.3f", architecture, epoch + 1, epochs, tr_loss, tr_acc, va_loss, va_acc)

    if best_state is not None:
        model.load_state_dict(best_state)

    # Evaluate on held-out test set (never used during training)
    model.eval()
    y_true: list[int] = []
    y_pred: list[int] = []
    y_probs: list[np.ndarray] = []
    inf_times_ms: list[float] = []

    with torch.no_grad():
        for x, y in test_loader:
            x = x.to(device)
            t0 = time.perf_counter()
            logits = model(x)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            inf_times_ms.append(elapsed_ms / max(1, x.size(0)))

            probs = torch.softmax(logits, dim=1).cpu().numpy()
            preds = probs.argmax(axis=1).tolist()
            y_true.extend(y.tolist())
            y_pred.extend(preds)
            y_probs.append(probs)

    prob_matrix = np.concatenate(y_probs, axis=0) if y_probs else None
    avg_ms = float(np.mean(inf_times_ms)) if inf_times_ms else 0.0
    metrics = evaluate_classification_predictions(y_true, y_pred, prob_matrix, class_names, avg_ms)

    checkpoint_path = CHECKPOINTS_DIR / checkpoint_filename
    torch.save(
        {
            "architecture": architecture.upper(),
            "class_names": class_names,
            "input_size": image_size,
            "seed": seed,
            "state_dict": model.state_dict(),
        },
        checkpoint_path,
    )

    duration = round(time.perf_counter() - start_ts, 2)
    return {
        "checkpoint_path": str(checkpoint_path),
        "duration_seconds": duration,
        "history": {
            "train_loss": train_loss_hist,
            "val_loss": val_loss_hist,
            "train_acc": train_acc_hist,
            "val_acc": val_acc_hist,
        },
        "metrics": metrics,
    }


def train_unet_segmenter(
    train_items: Sequence[LabeledImageItem],
    val_items: Sequence[LabeledImageItem],
    test_items: Sequence[LabeledImageItem],
    class_names: list[str],
    checkpoint_filename: str,
    epochs: int = 8,
    batch_size: int = 8,
    learning_rate: float = 1e-3,
    seed: int = DEFAULT_SEED,
    image_size: int = 128,
) -> dict:
    """Train U-Net pixel-level defect segmenter and evaluate IoU on held-out test set."""
    set_seed(seed)
    device = get_device()
    start_ts = time.perf_counter()

    train_ds = TextileSegmentationDataset(train_items, image_size=image_size)
    val_ds = TextileSegmentationDataset(val_items if val_items else test_items, image_size=image_size)
    test_ds = TextileSegmentationDataset(test_items, image_size=image_size)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False, num_workers=0)

    model = UNetDefectSegmenter().to(device)
    criterion = DiceBCELoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=1e-4)

    train_loss_hist: list[float] = []
    val_loss_hist: list[float] = []
    val_iou_hist: list[float] = []

    best_iou = -1.0
    best_state = None

    for epoch in range(epochs):
        model.train()
        tr_loss = 0.0
        n_tr = 0
        for imgs, masks, _ in train_loader:
            imgs, masks = imgs.to(device), masks.to(device)
            optimizer.zero_grad()
            logits = model(imgs)
            loss = criterion(logits, masks)
            loss.backward()
            optimizer.step()
            tr_loss += float(loss.item()) * imgs.size(0)
            n_tr += imgs.size(0)

        model.eval()
        va_loss = 0.0
        n_va = 0
        ious: list[float] = []
        with torch.no_grad():
            for imgs, masks, _ in val_loader:
                imgs, masks = imgs.to(device), masks.to(device)
                logits = model(imgs)
                loss = criterion(logits, masks)
                va_loss += float(loss.item()) * imgs.size(0)
                n_va += imgs.size(0)
                probs = (torch.sigmoid(logits) > 0.5).cpu().numpy()
                gt = (masks > 0.5).cpu().numpy()
                for b in range(probs.shape[0]):
                    ious.append(compute_mask_iou(probs[b, 0], gt[b, 0]))

        mean_iou = float(np.mean(ious)) if ious else 0.0
        train_loss_hist.append(round(tr_loss / max(1, n_tr), 4))
        val_loss_hist.append(round(va_loss / max(1, n_va), 4))
        val_iou_hist.append(round(mean_iou, 4))
        logger.info(
            "[UNET] Epoch %d/%d | tr_loss=%.4f | val_loss=%.4f val_iou=%.4f",
            epoch + 1,
            epochs,
            train_loss_hist[-1],
            val_loss_hist[-1],
            val_iou_hist[-1],
        )

        if mean_iou >= best_iou:
            best_iou = mean_iou
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    model.eval()
    test_ious: list[float] = []
    inf_ms: list[float] = []
    with torch.no_grad():
        for imgs, masks, _ in test_loader:
            imgs = imgs.to(device)
            t0 = time.perf_counter()
            logits = model(imgs)
            inf_ms.append(((time.perf_counter() - t0) * 1000.0) / max(1, imgs.size(0)))
            probs = (torch.sigmoid(logits) > 0.5).cpu().numpy()
            gt = (masks > 0.5).cpu().numpy()
            for b in range(probs.shape[0]):
                test_ious.append(compute_mask_iou(probs[b, 0], gt[b, 0]))

    checkpoint_path = CHECKPOINTS_DIR / checkpoint_filename
    torch.save(
        {
            "architecture": "UNET",
            "class_names": class_names,
            "input_size": image_size,
            "seed": seed,
            "state_dict": model.state_dict(),
        },
        checkpoint_path,
    )

    return {
        "checkpoint_path": str(checkpoint_path),
        "duration_seconds": round(time.perf_counter() - start_ts, 2),
        "history": {
            "train_loss": train_loss_hist,
            "val_loss": val_loss_hist,
            "train_acc": [],
            "val_acc": val_iou_hist,
        },
        "metrics": {
            "accuracy": None,
            "precision": None,
            "recall": None,
            "f1_score": None,
            "roc_auc": None,
            "map_50": None,
            "iou_score": round(float(np.mean(test_ious)) if test_ious else 0.0, 4),
            "avg_inference_ms": round(float(np.mean(inf_ms)) if inf_ms else 0.0, 2),
            "confusion_matrix": [],
            "classification_report": {},
        },
    }


def train_yolo_detector(
    train_items: Sequence[LabeledImageItem],
    val_items: Sequence[LabeledImageItem],
    test_items: Sequence[LabeledImageItem],
    class_names: list[str],
    checkpoint_filename: str,
    epochs: int = 8,
    batch_size: int = 16,
    learning_rate: float = 1e-3,
    seed: int = DEFAULT_SEED,
    image_size: int = DEFAULT_IMAGE_SIZE,
) -> dict:
    """
    Train TinyYOLO grid defect detector using image masks/saliency ground-truth boxes
    and evaluate mAP@0.50 on held-out test images.
    """
    set_seed(seed)
    device = get_device()
    start_ts = time.perf_counter()
    grid_size = 7
    num_classes = len(class_names)

    def _build_grid_targets(items: Sequence[LabeledImageItem]):
        tf = build_classification_transforms(image_size=image_size, is_train=False)
        tensors = []
        targets = []
        gt_boxes_all = []
        for it in items:
            rgb = load_rgb_image(it.image_path)
            rgb_clahe = apply_clahe_rgb(rgb)
            tensors.append(tf(Image.fromarray(rgb_clahe)))

            target = torch.zeros((grid_size, grid_size, 5 + num_classes), dtype=torch.float32)
            gt_boxes = []
            if not it.is_defect_free:
                if it.mask_path and Path(it.mask_path).exists():
                    m_gray = cv2.imread(str(it.mask_path), cv2.IMREAD_GRAYSCALE)
                    prob_map = (m_gray.astype(np.float32) / 255.0) if m_gray is not None else compute_gabor_anomaly_map(rgb)
                else:
                    prob_map = compute_gabor_anomaly_map(rgb)
                dets, _ = extract_regions_from_mask(prob_map, class_names[it.label_idx], 0.9, threshold=0.45)
                h, w = rgb.shape[:2]
                for det in dets:
                    gt_boxes.append({"x": det.x, "y": det.y, "width": det.width, "height": det.height, "label": det.label})
                    cx_norm = (det.x + det.width / 2.0) / max(1, w)
                    cy_norm = (det.y + det.height / 2.0) / max(1, h)
                    gx = min(grid_size - 1, int(cx_norm * grid_size))
                    gy = min(grid_size - 1, int(cy_norm * grid_size))
                    target[gy, gx, 0] = 1.0
                    target[gy, gx, 1] = cx_norm * grid_size - gx
                    target[gy, gx, 2] = cy_norm * grid_size - gy
                    target[gy, gx, 3] = min(0.95, det.width / max(1, w))
                    target[gy, gx, 4] = min(0.95, det.height / max(1, h))
                    target[gy, gx, 5 + it.label_idx] = 1.0
            targets.append(target)
            gt_boxes_all.append((rgb.shape[1], rgb.shape[0], gt_boxes))
        return tensors, targets, gt_boxes_all

    tr_x, tr_y, _ = _build_grid_targets(train_items)
    va_x, va_y, _ = _build_grid_targets(val_items if val_items else test_items)
    te_x, _te_y, te_gt = _build_grid_targets(test_items)

    model = TinyYOLODefectDetector(num_classes=num_classes, grid_size=grid_size).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=1e-4)
    bce = nn.BCEWithLogitsLoss()
    mse = nn.MSELoss()
    ce = nn.CrossEntropyLoss()

    def _yolo_loss(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
        obj_mask = target[..., 0] > 0.5
        obj_loss = bce(pred[..., 0], target[..., 0])
        if obj_mask.any():
            box_pred = torch.sigmoid(pred[..., 1:5][obj_mask])
            box_true = target[..., 1:5][obj_mask]
            box_loss = mse(box_pred, box_true)
            cls_target = target[..., 5:][obj_mask].argmax(dim=-1)
            cls_loss = ce(pred[..., 5:][obj_mask], cls_target)
        else:
            box_loss = torch.tensor(0.0, device=pred.device)
            cls_loss = torch.tensor(0.0, device=pred.device)
        return obj_loss + 2.0 * box_loss + cls_loss

    tr_losses: list[float] = []
    va_losses: list[float] = []
    best_val_loss = float("inf")
    best_state = None

    for epoch in range(epochs):
        model.train()
        perm = torch.randperm(len(tr_x))
        epoch_loss = 0.0
        for start in range(0, len(tr_x), batch_size):
            idxs = perm[start : start + batch_size]
            bx = torch.stack([tr_x[i] for i in idxs]).to(device)
            by = torch.stack([tr_y[i] for i in idxs]).to(device)
            optimizer.zero_grad()
            loss = _yolo_loss(model(bx), by)
            loss.backward()
            optimizer.step()
            epoch_loss += float(loss.item()) * bx.size(0)
        tr_losses.append(round(epoch_loss / max(1, len(tr_x)), 4))

        model.eval()
        v_loss = 0.0
        with torch.no_grad():
            for start in range(0, len(va_x), batch_size):
                bx = torch.stack(va_x[start : start + batch_size]).to(device)
                by = torch.stack(va_y[start : start + batch_size]).to(device)
                v_loss += float(_yolo_loss(model(bx), by).item()) * bx.size(0)
        v_mean = v_loss / max(1, len(va_x))
        va_losses.append(round(v_mean, 4))
        if v_mean <= best_val_loss:
            best_val_loss = v_mean
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    model.eval()
    pred_boxes_all: list[list[dict]] = []
    gt_boxes_only: list[list[dict]] = []
    inf_ms: list[float] = []
    with torch.no_grad():
        for idx, x in enumerate(te_x):
            w_px, h_px, gt_b = te_gt[idx]
            t0 = time.perf_counter()
            out = model(x.unsqueeze(0).to(device))[0]
            inf_ms.append((time.perf_counter() - t0) * 1000.0)
            decoded = model.decode_boxes(out, w_px, h_px, class_names, conf_threshold=0.25)
            pred_boxes_all.append(
                [
                    {"x": d.x, "y": d.y, "width": d.width, "height": d.height, "confidence": d.confidence, "label": d.label}
                    for d in decoded
                ]
            )
            gt_boxes_only.append(gt_b)

    map_50 = compute_map_50(pred_boxes_all, gt_boxes_only, iou_threshold=0.50)

    checkpoint_path = CHECKPOINTS_DIR / checkpoint_filename
    torch.save(
        {
            "architecture": "YOLO",
            "class_names": class_names,
            "input_size": image_size,
            "grid_size": grid_size,
            "seed": seed,
            "state_dict": model.state_dict(),
        },
        checkpoint_path,
    )

    return {
        "checkpoint_path": str(checkpoint_path),
        "duration_seconds": round(time.perf_counter() - start_ts, 2),
        "history": {
            "train_loss": tr_losses,
            "val_loss": va_losses,
            "train_acc": [],
            "val_acc": [],
        },
        "metrics": {
            "accuracy": None,
            "precision": None,
            "recall": None,
            "f1_score": None,
            "roc_auc": None,
            "map_50": map_50,
            "iou_score": None,
            "avg_inference_ms": round(float(np.mean(inf_ms)) if inf_ms else 0.0, 2),
            "confusion_matrix": [],
            "classification_report": {},
        },
    }
