"""Benchmark script for HybridCNNViT inference latency, throughput, and memory footprint."""

import argparse
import sys
import time
from pathlib import Path

import torch

# Ensure src is in python path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from terraspectra.models.hybrid import HybridCNNViT, HybridConfig


def benchmark_hybrid(
    batch_sizes: list[int] = [16, 32, 64],
    num_runs: int = 15,
    warmup: int = 5,
    device_str: str = "auto",
) -> list[dict[str, float]]:
    """Measure inference latency (ms), throughput (patches/sec), and memory footprint."""
    if device_str == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(device_str)

    print(f"Benchmarking HybridCNNViT on {device.type.upper()} ({torch.cuda.get_device_name(0) if device.type == 'cuda' else 'CPU'})")

    config = HybridConfig(
        depth=32,
        patch_size=11,
        cnn_base_channels=16,
        d_model=128,
        n_layers=4,
        n_heads=4,
    )
    model = HybridCNNViT(config=config).to(device)
    model.eval()

    params = model.parameter_count_report()
    print(f"Total Parameters: {params['total']:,} ({params['total'] * 4 / (1024*1024):.2f} MB float32)")

    results: list[dict[str, float]] = []

    for bs in batch_sizes:
        x = torch.randn(bs, 1, 32, 11, 11, device=device)

        # Warmup
        with torch.no_grad():
            for _ in range(warmup):
                _ = model(x)
        if device.type == "cuda":
            torch.cuda.synchronize()

        # Timed runs
        times = []
        with torch.no_grad():
            for _ in range(num_runs):
                t0 = time.perf_counter()
                _ = model(x)
                if device.type == "cuda":
                    torch.cuda.synchronize()
                t1 = time.perf_counter()
                times.append((t1 - t0) * 1000.0)  # ms

        mean_ms = sum(times) / len(times)
        throughput = (bs / (mean_ms / 1000.0))

        mem_mb = 0.0
        if device.type == "cuda":
            mem_mb = torch.cuda.max_memory_allocated(device) / (1024 * 1024)

        print(f"Batch {bs:2d} | Latency: {mean_ms:6.2f} ms | Throughput: {throughput:7.1f} patches/s | Peak GPU Mem: {mem_mb:5.1f} MB")

        results.append({
            "batch_size": float(bs),
            "latency_ms": round(mean_ms, 2),
            "throughput_fps": round(throughput, 1),
            "peak_memory_mb": round(mem_mb, 1),
        })

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HybridCNNViT Performance Benchmark")
    parser.add_argument("--device", type=str, default="auto", help="Device (cpu/cuda/auto)")
    args = parser.parse_args()
    benchmark_hybrid(device_str=args.device)
