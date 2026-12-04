"""TorchScript model serialization and latency benchmarking utilities."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

from ml_engine.config import get_device
from ml_engine.inference.engine import MODEL_REGISTRY


@dataclass
class TorchScriptBenchmarkResult:
    torchscript_path: str
    file_size_mb: float
    input_size: int
    warmup_runs: int
    measured_runs: int
    mean_ms: float
    p50_ms: float
    p95_ms: float
    throughput_fps: float
    max_abs_diff: float


def export_torchscript_and_benchmark(
    checkpoint_path: str | Path,
    output_path: str | Path,
    warmup_runs: int = 3,
    measured_runs: int = 12,
) -> TorchScriptBenchmarkResult:
    """Trace a trained PyTorch checkpoint to TorchScript, verify numerical parity, and benchmark latency."""
    bundle = MODEL_REGISTRY.get_or_load(str(checkpoint_path))
    device = get_device()
    model = bundle.model
    model.eval()

    size = bundle.input_size or 224
    dummy = torch.randn(1, 3, size, size, device=device)

    with torch.no_grad():
        eager_out = model(dummy)
        traced = torch.jit.trace(model, dummy)
        ts_out = traced(dummy)
        max_diff = float(torch.max(torch.abs(eager_out - ts_out)).item())

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    traced.save(str(out_path))

    # Reload TorchScript archive and measure genuine single-image inference latency
    loaded_ts = torch.jit.load(str(out_path), map_location=device)
    loaded_ts.eval()
    with torch.no_grad():
        for _ in range(warmup_runs):
            loaded_ts(dummy)

        timings_ms: list[float] = []
        for _ in range(measured_runs):
            t0 = time.perf_counter()
            loaded_ts(dummy)
            timings_ms.append((time.perf_counter() - t0) * 1000.0)

    arr = np.asarray(timings_ms, dtype=np.float64)
    mean_ms = float(np.mean(arr))
    p50_ms = float(np.percentile(arr, 50))
    p95_ms = float(np.percentile(arr, 95))
    fps = 1000.0 / max(mean_ms, 1e-3)
    size_mb = out_path.stat().st_size / (1024.0 * 1024.0)

    return TorchScriptBenchmarkResult(
        torchscript_path=str(out_path),
        file_size_mb=round(size_mb, 3),
        input_size=size,
        warmup_runs=warmup_runs,
        measured_runs=measured_runs,
        mean_ms=round(mean_ms, 2),
        p50_ms=round(p50_ms, 2),
        p95_ms=round(p95_ms, 2),
        throughput_fps=round(fps, 2),
        max_abs_diff=round(max_diff, 7),
    )
