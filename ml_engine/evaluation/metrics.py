"""Quantitative evaluation metrics for classification, detection (mAP), and segmentation (IoU)."""

from __future__ import annotations

from typing import Sequence

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def evaluate_classification_predictions(
    y_true: Sequence[int],
    y_pred: Sequence[int],
    y_prob: np.ndarray | None,
    class_names: list[str],
    avg_inference_ms: float,
) -> dict:
    """Compute real held-out test metrics for textile defect classification."""
    labels = list(range(len(class_names)))
    acc = float(accuracy_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    rec = float(recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    f1 = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()
    report = classification_report(
        y_true,
        y_pred,
        labels=labels,
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )

    roc_auc: float | None = None
    if y_prob is not None and len(set(y_true)) >= 2:
        try:
            if len(class_names) == 2:
                roc_auc = float(roc_auc_score(y_true, y_prob[:, 1]))
            else:
                roc_auc = float(
                    roc_auc_score(
                        y_true,
                        y_prob,
                        multi_class="ovr",
                        average="macro",
                        labels=labels,
                    )
                )
        except ValueError:
            roc_auc = None

    return {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "confusion_matrix": cm,
        "classification_report": report,
        "avg_inference_ms": round(avg_inference_ms, 2),
    }


def compute_mask_iou(pred_mask: np.ndarray, true_mask: np.ndarray) -> float:
    """Compute Intersection over Union (IoU) between two binary masks."""
    pred_b = pred_mask.astype(bool)
    true_b = true_mask.astype(bool)
    union = np.logical_or(pred_b, true_b).sum()
    if union == 0:
        return 1.0
    intersection = np.logical_and(pred_b, true_b).sum()
    return float(intersection / union)


def box_iou(box_a: tuple[int, int, int, int], box_b: tuple[int, int, int, int]) -> float:
    """Compute IoU between two (x, y, w, h) bounding boxes."""
    ax1, ay1, aw, ah = box_a
    bx1, by1, bw, bh = box_b
    ax2, ay2 = ax1 + aw, ay1 + ah
    bx2, by2 = bx1 + bw, by1 + bh

    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw = max(0, ix2 - ix1)
    ih = max(0, iy2 - iy1)
    inter = iw * ih
    if inter == 0:
        return 0.0
    union = aw * ah + bw * bh - inter
    return float(inter / max(union, 1))


def compute_map_50(
    pred_boxes_per_image: list[list[dict]],
    gt_boxes_per_image: list[list[dict]],
    iou_threshold: float = 0.50,
) -> float:
    """Compute Mean Average Precision @ IoU=0.50 across detected classes."""
    all_classes = sorted(
        {
            b["label"]
            for boxes in gt_boxes_per_image
            for b in boxes
        }
    )
    if not all_classes:
        return 0.0

    aps: list[float] = []
    for cls_name in all_classes:
        preds: list[tuple[int, float, tuple[int, int, int, int]]] = []
        gt_by_img: dict[int, list[tuple[int, int, int, int]]] = {}
        total_gt = 0
        for img_idx, gt_list in enumerate(gt_boxes_per_image):
            cls_gt = [
                (b["x"], b["y"], b["width"], b["height"])
                for b in gt_list
                if b["label"] == cls_name
            ]
            gt_by_img[img_idx] = cls_gt
            total_gt += len(cls_gt)

        for img_idx, pred_list in enumerate(pred_boxes_per_image):
            for b in pred_list:
                if b["label"] == cls_name:
                    preds.append((img_idx, float(b["confidence"]), (b["x"], b["y"], b["width"], b["height"])))

        if total_gt == 0:
            continue
        if not preds:
            aps.append(0.0)
            continue

        preds.sort(key=lambda x: x[1], reverse=True)
        matched: dict[int, set[int]] = {i: set() for i in gt_by_img}
        tp = np.zeros(len(preds))
        fp = np.zeros(len(preds))

        for idx, (img_idx, _conf, p_box) in enumerate(preds):
            gts = gt_by_img.get(img_idx, [])
            best_iou = 0.0
            best_gt_idx = -1
            for gt_i, g_box in enumerate(gts):
                if gt_i in matched[img_idx]:
                    continue
                iou = box_iou(p_box, g_box)
                if iou > best_iou:
                    best_iou = iou
                    best_gt_idx = gt_i
            if best_iou >= iou_threshold and best_gt_idx >= 0:
                matched[img_idx].add(best_gt_idx)
                tp[idx] = 1.0
            else:
                fp[idx] = 1.0

        tp_cum = np.cumsum(tp)
        fp_cum = np.cumsum(fp)
        recalls = tp_cum / total_gt
        precisions = tp_cum / np.maximum(tp_cum + fp_cum, 1e-8)

        # 11-point interpolated AP
        ap = 0.0
        for t in np.linspace(0.0, 1.0, 11):
            p = np.max(precisions[recalls >= t]) if np.any(recalls >= t) else 0.0
            ap += float(p) / 11.0
        aps.append(ap)

    return round(float(np.mean(aps)) if aps else 0.0, 4)
