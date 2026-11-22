"""DataLoader and windowed extraction benchmark across worker configurations."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import TensorDataset

src_dir = Path(__file__).resolve().parent.parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from terraspectra.core.console import console
from terraspectra.data.loaders import build_dataloader


def run_dataloader_benchmark(
    n_samples: int = 200,
    batch_size: int = 32,
    num_workers_list: list[int] = [0],
) -> list[dict[str, Any]]:
    """Measure DataLoader iteration latency and throughput."""
    console.print("[bold cyan]🔄 Running DataLoader Latency Benchmark...[/bold cyan]")

    x = torch.randn(n_samples, 1, 32, 11, 11)
    y = torch.randint(0, 3, (n_samples,))
    dataset = TensorDataset(x, y)

    results = []

    for nw in num_workers_list:
        loader = build_dataloader(dataset, batch_size=batch_size, num_workers=nw, shuffle=False)
        t0 = time.perf_counter()
        count = 0
        for b in loader:
            count += len(b[0])
        t1 = time.perf_counter()

        elapsed = t1 - t0
        throughput = round(count / elapsed, 2)
        console.print(f"  • Workers: {nw} -> {throughput} patches/sec (elapsed: {elapsed:.3f}s)")
        results.append({"workers": nw, "throughput_patches_sec": throughput, "elapsed_s": round(elapsed, 4)})

    return results


if __name__ == "__main__":
    run_dataloader_benchmark()
