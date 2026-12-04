"""PyTorch TinyYOLO defect detector + OpenCV spatial localizer & image annotator."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
import torch
import torch.nn as nn

from ml_engine.preprocessing.pipeline import compute_gabor_anomaly_map


@dataclass
class LocalizedDefect:
    x: int
    y: int
    width: int
    height: int
    area_px: int
    area_percentage: float
    confidence: float
    label: str


class TinyYOLODefectDetector(nn.Module):
    """
    Single-stage YOLO-style grid defect detector predicting (obj, cx, cy, w, h, class_logits)
    over an SxS spatial grid (default S=7).
    """

    def __init__(self, num_classes: int, grid_size: int = 7) -> None:
        super().__init__()
        self.num_classes = num_classes
        self.grid_size = grid_size
        self.backbone = nn.Sequential(
            nn.Conv2d(3, 32, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(32),
            nn.LeakyReLU(0.1, inplace=True),
            nn.Conv2d(32, 64, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.LeakyReLU(0.1, inplace=True),
            nn.Conv2d(64, 128, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(128),
            nn.LeakyReLU(0.1, inplace=True),
            nn.Conv2d(128, 256, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(256),
            nn.LeakyReLU(0.1, inplace=True),
            nn.Conv2d(256, 256, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(256),
            nn.LeakyReLU(0.1, inplace=True),
            nn.AdaptiveAvgPool2d((grid_size, grid_size)),
        )
        # Output channels per cell: 5 (obj, x, y, w, h) + num_classes
        self.head = nn.Conv2d(256, 5 + num_classes, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        features = self.backbone(x)
        out = self.head(features)  # (B, 5 + C, S, S)
        return out.permute(0, 2, 3, 1)  # (B, S, S, 5 + C)

    def decode_boxes(
        self,
        pred: torch.Tensor,
        img_width: int,
        img_height: int,
        class_names: list[str],
        conf_threshold: float = 0.35,
        iou_threshold: float = 0.45,
    ) -> list[LocalizedDefect]:
        """Decode grid predictions (S, S, 5+C) into pixel-space NMS-filtered boxes."""
        s = self.grid_size
        pred_np = pred.detach().cpu()
        obj_probs = torch.sigmoid(pred_np[..., 0])
        cell_xy = torch.sigmoid(pred_np[..., 1:3])
        cell_wh = torch.sigmoid(pred_np[..., 3:5])
        cls_probs = torch.softmax(pred_np[..., 5:], dim=-1)

        raw_boxes = []
        scores = []
        labels = []
        for gy in range(s):
            for gx in range(s):
                obj_p = float(obj_probs[gy, gx])
                if obj_p < conf_threshold:
                    continue
                cls_prob, cls_idx = torch.max(cls_probs[gy, gx], dim=0)
                score = obj_p * float(cls_prob)
                if score < conf_threshold:
                    continue
                cx = (gx + float(cell_xy[gy, gx, 0])) / s * img_width
                cy = (gy + float(cell_xy[gy, gx, 1])) / s * img_height
                bw = max(8.0, float(cell_wh[gy, gx, 0]) * img_width)
                bh = max(8.0, float(cell_wh[gy, gx, 1]) * img_height)
                x1 = max(0, int(round(cx - bw / 2)))
                y1 = max(0, int(round(cy - bh / 2)))
                w_px = min(img_width - x1, int(round(bw)))
                h_px = min(img_height - y1, int(round(bh)))
                if w_px <= 2 or h_px <= 2:
                    continue
                raw_boxes.append([x1, y1, w_px, h_px])
                scores.append(score)
                label_idx = int(cls_idx)
                labels.append(class_names[label_idx] if label_idx < len(class_names) else "Defect")

        if not raw_boxes:
            return []

        indices = cv2.dnn.NMSBoxes(raw_boxes, scores, conf_threshold, iou_threshold)
        total_px = max(1, img_width * img_height)
        results: list[LocalizedDefect] = []
        if len(indices) > 0:
            for i in np.array(indices).flatten():
                x, y, w_px, h_px = raw_boxes[i]
                area = w_px * h_px
                results.append(
                    LocalizedDefect(
                        x=x,
                        y=y,
                        width=w_px,
                        height=h_px,
                        area_px=area,
                        area_percentage=round((area / total_px) * 100.0, 3),
                        confidence=round(float(scores[i]), 4),
                        label=labels[i],
                    )
                )
        return results


def extract_regions_from_mask(
    probability_map: np.ndarray,
    label: str,
    base_confidence: float,
    threshold: float = 0.48,
    min_area_ratio: float = 0.0015,
) -> tuple[list[LocalizedDefect], np.ndarray]:
    """Extract clean bounding boxes and binary defect mask from a [0, 1] spatial probability map."""
    h, w = probability_map.shape[:2]
    total_px = max(1, h * w)
    binary = (probability_map >= threshold).astype(np.uint8) * 255

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)

    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_area = max(36, int(total_px * min_area_ratio))

    filtered_mask = np.zeros_like(binary)
    detections: list[LocalizedDefect] = []
    for cnt in contours:
        area = int(cv2.contourArea(cnt))
        if area < min_area:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        # Skip border artifacts covering nearly the entire frame unless real
        if bw * bh > 0.85 * total_px:
            continue
        cv2.drawContours(filtered_mask, [cnt], -1, 255, thickness=-1)
        roi_scores = probability_map[y : y + bh, x : x + bw]
        local_conf = float(np.clip(0.55 * base_confidence + 0.45 * float(np.max(roi_scores)), 0.0, 0.999))
        mask_area = int(np.count_nonzero(filtered_mask[y : y + bh, x : x + bw]))
        area_px = max(mask_area, area)
        detections.append(
            LocalizedDefect(
                x=int(x),
                y=int(y),
                width=int(bw),
                height=int(bh),
                area_px=area_px,
                area_percentage=round((area_px / total_px) * 100.0, 3),
                confidence=round(local_conf, 4),
                label=label,
            )
        )

    detections.sort(key=lambda d: d.area_px, reverse=True)
    return detections, filtered_mask


def localize_with_saliency(
    image_rgb: np.ndarray,
    predicted_label: str,
    confidence: float,
    is_defect_free: bool,
) -> tuple[list[LocalizedDefect], np.ndarray]:
    """
    Generate pixel-level defect mask and bounding boxes via Gabor-FFT residual saliency
    guided by the classifier's prediction.
    """
    h, w = image_rgb.shape[:2]
    if is_defect_free:
        return [], np.zeros((h, w), dtype=np.uint8)

    saliency = compute_gabor_anomaly_map(image_rgb)
    # Adaptive threshold targeting top anomalous textile regions
    adaptive_thresh = max(0.45, float(np.percentile(saliency, 94)))
    detections, mask = extract_regions_from_mask(
        saliency,
        label=predicted_label,
        base_confidence=confidence,
        threshold=min(adaptive_thresh, 0.72),
    )

    # Fallback: if classifier is confident of defect but saliency threshold missed, use lower threshold
    if not detections and confidence >= 0.50:
        detections, mask = extract_regions_from_mask(
            saliency,
            label=predicted_label,
            base_confidence=confidence,
            threshold=0.35,
            min_area_ratio=0.001,
        )

    return detections, mask


def render_annotated_outputs(
    image_rgb: np.ndarray,
    detections: list[LocalizedDefect],
    binary_mask: np.ndarray,
    accent_hex: str = "#EA580C",
) -> tuple[np.ndarray, np.ndarray]:
    """Render annotated bounding-box + mask overlay image and standalone colored mask visual."""
    annotated = image_rgb.copy()
    h, w = annotated.shape[:2]

    hex_clean = accent_hex.lstrip("#")
    if len(hex_clean) == 6:
        r, g, b = tuple(int(hex_clean[i : i + 2], 16) for i in (0, 2, 4))
    else:
        r, g, b = (234, 88, 12)

    # Translucent highlight for defective pixels
    mask_bool = binary_mask > 0
    if np.any(mask_bool):
        overlay = annotated.copy()
        overlay[mask_bool] = (r, g, b)
        annotated = cv2.addWeighted(overlay, 0.35, annotated, 0.65, 0)

    thickness = max(2, min(h, w) // 180)
    font_scale = max(0.45, min(h, w) / 700.0)

    for idx, det in enumerate(detections, start=1):
        pt1 = (det.x, det.y)
        pt2 = (det.x + det.width, det.y + det.height)
        cv2.rectangle(annotated, pt1, pt2, (r, g, b), thickness)

        tag = f"#{idx} {det.label} {det.confidence * 100:.0f}% ({det.area_percentage:.1f}%)"
        (tw, th), baseline = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, font_scale, max(1, thickness - 1))
        label_y = max(th + 8, det.y)
        cv2.rectangle(
            annotated,
            (det.x, label_y - th - 8),
            (min(w - 1, det.x + tw + 10), label_y + baseline - 2),
            (24, 24, 27),
            -1,
        )
        cv2.putText(
            annotated,
            tag,
            (det.x + 5, label_y - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            (255, 255, 255),
            max(1, thickness - 1),
            cv2.LINE_AA,
        )

    # Create standalone mask heatmap visualization (dark charcoal bg + highlighted defect pixels)
    mask_vis = np.full((h, w, 3), (24, 24, 27), dtype=np.uint8)
    if np.any(mask_bool):
        mask_vis[mask_bool] = (r, g, b)

    return annotated, mask_vis
