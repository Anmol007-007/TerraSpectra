"""Throughput and batch-scaling benchmark for 3D-CNN hyperspectral model."""

from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

src_dir = Path(__file__).resolve().parent.parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from terraspectra.core.console import console
from terraspectra.core.device import select_device
from terraspectra.core.settings import settings
from terraspectra.models.cnn3d import CNN3DClassifier, CNN3DConfig
from terraspectra.training.profiling import get_cpu_rss_mb, get_cuda_memory_stats


def run_throughput_benchmark(
    batch_sizes: list[int] = [8, 16, 32],
    depth: int = 32,
    patch_size: int = 11,
    num_iterations: int = 10,
) -> list[dict[str, Any]]:
    """Benchmark model forward-backward throughput across batch sizes."""
    dev = select_device()
    console.print(f"[bold cyan]⚡ Running Throughput Benchmark on {dev}...[/bold cyan]")

    model = CNN3DClassifier(
        CNN3DConfig(depth=depth, patch_size=patch_size, base_channels=16, num_classes=3)
    ).to(dev)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    criterion = nn.CrossEntropyLoss()

    results = []

    for bs in batch_sizes:
        console.print(f"  • Benchmarking Batch Size: {bs}...")
        x = torch.randn(bs, 1, depth, patch_size, patch_size, device=dev)
        y = torch.randint(0, 3, (bs,), device=dev)

        # Warmup
        for _ in range(2):
            optimizer.zero_grad()
            out = model(x)
            logits = out["logits"] if isinstance(out, dict) else out
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()

        if dev.type == "cuda":
            torch.cuda.synchronize(dev)

        times = []
        for _ in range(num_iterations):
            optimizer.zero_grad()
            t0 = time.perf_counter()
            out = model(x)
            logits = out["logits"] if isinstance(out, dict) else out
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()
            if dev.type == "cuda":
                torch.cuda.synchronize(dev)
            t1 = time.perf_counter()
            times.append(t1 - t0)

        avg_time = float(np.mean(times))
        throughput_patches_per_sec = round(bs / avg_time, 2)
        latency_ms = round(avg_time * 1000.0, 2)
        rss_mb = get_cpu_rss_mb()
        cuda_stats = get_cuda_memory_stats(dev)

        entry = {
            "batch_size": bs,
            "patch_dim": f"{depth}x{patch_size}x{patch_size}",
            "latency_ms": latency_ms,
            "throughput_patches_sec": throughput_patches_per_sec,
            "cpu_rss_mb": rss_mb,
            "cuda_allocated_mb": cuda_stats.get("allocated_mb", 0.0),
        }
        results.append(entry)
        console.print(
            f"    -> Latency: {latency_ms} ms | Throughput: {throughput_patches_per_sec} patches/sec | RSS: {rss_mb} MB"
        )

    # Save to CSV
    csv_path = settings.reports_dir / "benchmarks_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    console.print(f"[bold green]📊 Benchmark Results CSV Saved:[/bold green] {csv_path}")
    return results


if __name__ == "__main__":
    run_throughput_benchmark()
