"""PyTorch classification architectures: Baseline CNN, ResNet50, and EfficientNet-B0."""

from __future__ import annotations

import logging

import torch
import torch.nn as nn
from torchvision import models

logger = logging.getLogger("texvision.ml.classification")


class BaselineDefectCNN(nn.Module):
    """Lightweight 4-stage convolutional baseline for textile defect classification."""

    def __init__(self, num_classes: int, dropout: float = 0.3) -> None:
        super().__init__()
        self.features = nn.Sequential(
            # Stage 1: 224 -> 112
            nn.Conv2d(3, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            # Stage 2: 112 -> 56
            nn.Conv2d(32, 64, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            # Stage 3: 56 -> 28
            nn.Conv2d(64, 128, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(128),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            # Stage 4: 28 -> 14
            nn.Conv2d(128, 256, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(256),
            nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d((1, 1)),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(p=dropout),
            nn.Linear(256, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(p=dropout * 0.5),
            nn.Linear(128, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.features(x)
        return self.classifier(x)


def _load_resnet50(num_classes: int, pretrained: bool) -> nn.Module:
    weights = None
    if pretrained:
        try:
            weights = models.ResNet50_Weights.DEFAULT
            model = models.resnet50(weights=weights)
        except Exception as exc:
            logger.warning("Pretrained ResNet50 weights unavailable offline (%s); initializing fresh.", exc)
            model = models.resnet50(weights=None)
    else:
        model = models.resnet50(weights=None)

    in_features = model.fc.in_features
    model.fc = nn.Sequential(
        nn.Dropout(p=0.3),
        nn.Linear(in_features, num_classes),
    )
    return model


def _load_efficientnet_b0(num_classes: int, pretrained: bool) -> nn.Module:
    if pretrained:
        try:
            weights = models.EfficientNet_B0_Weights.DEFAULT
            model = models.efficientnet_b0(weights=weights)
        except Exception as exc:
            logger.warning("Pretrained EfficientNet-B0 weights unavailable offline (%s); initializing fresh.", exc)
            model = models.efficientnet_b0(weights=None)
    else:
        model = models.efficientnet_b0(weights=None)

    in_features = model.classifier[1].in_features
    model.classifier = nn.Sequential(
        nn.Dropout(p=0.25),
        nn.Linear(in_features, num_classes),
    )
    return model


def build_classifier(
    architecture: str,
    num_classes: int,
    pretrained: bool = True,
) -> nn.Module:
    """Factory returning the requested PyTorch classification model."""
    arch = architecture.upper()
    if arch == "CNN":
        return BaselineDefectCNN(num_classes=num_classes)
    if arch == "RESNET50":
        return _load_resnet50(num_classes=num_classes, pretrained=pretrained)
    if arch == "EFFICIENTNET_B0":
        return _load_efficientnet_b0(num_classes=num_classes, pretrained=pretrained)
    raise ValueError(f"Unsupported classification architecture: {architecture}")
