"""Stratified dataset splitting and class distribution analytics."""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from typing import Sequence


def stratified_split_indices(
    labels: Sequence[str],
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
) -> list[str]:
    """Assign each index to 'train', 'val', or 'test' using stratified sampling."""
    if abs((train_ratio + val_ratio + test_ratio) - 1.0) > 1e-4:
        raise ValueError("train_ratio + val_ratio + test_ratio must sum to 1.0")

    rng = random.Random(seed)
    by_class: dict[str, list[int]] = defaultdict(list)
    for idx, label in enumerate(labels):
        by_class[label].append(idx)

    splits = ["train"] * len(labels)
    for label_indices in by_class.values():
        rng.shuffle(label_indices)
        n = len(label_indices)
        if n == 1:
            splits[label_indices[0]] = "train"
            continue
        if n == 2:
            splits[label_indices[0]] = "train"
            splits[label_indices[1]] = "test"
            continue

        n_test = max(1, round(n * test_ratio))
        n_val = max(1, round(n * val_ratio)) if n >= 4 else 0
        if n_test + n_val >= n:
            n_val = max(0, n - n_test - 1)
        n_train = n - n_val - n_test

        for pos, item_idx in enumerate(label_indices):
            if pos < n_train:
                splits[item_idx] = "train"
            elif pos < n_train + n_val:
                splits[item_idx] = "val"
            else:
                splits[item_idx] = "test"
    return splits


def compute_class_distribution(labels: Sequence[str]) -> dict[str, int]:
    """Return sorted frequency dictionary for class labels."""
    counts = Counter(labels)
    return dict(sorted(counts.items(), key=lambda kv: kv[0]))
