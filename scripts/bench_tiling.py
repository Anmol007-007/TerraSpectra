"""Benchmark script for tiled inference throughput and memory usage."""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
import torch
import torch.nn as nn

from terraspectra.core.device import select_device
from terraspectra.inference.engine import TiledInferenceEngine
from terraspectra.inference.tiling import TilingConfig


class _LightweightTileModel(nn.Module):
    """Minimal spectral-spatial 2D/3D proxy model for tiling throughput benchmarks."""

    def __init__(self, in_bands: int = 32) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(in_bands, 16, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.Conv2d(16, 1, kernel_size=1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def run_benchmark(
    rows: int = 1024,
    cols: int = 1024,
    bands: int = 32,
    tile_size: int = 256,
    overlap: int = 32,
    max_batch_size: int = 8,
    use_memmap: bool = False,
) -> dict[str, float | int | str | bool]:
    """Run synthetic tiled inference benchmark and return throughput metrics."""
    device = select_device("auto")
    cube = np.random.RandomState(42).rand(bands, rows, cols).astype(np.float32)
    model = _LightweightTileModel(in_bands=bands).to(device).eval()

    engine = TiledInferenceEngine(
        model,
        device=device,
        tiling_config=TilingConfig(tile_size=tile_size, overlap=overlap),
        max_batch_size=max_batch_size,
        use_memmap=use_memmap,
    )
    t0 = time.perf_counter()
    res = engine.run(cube)
    wall_s = time.perf_counter() - t0

    summary: dict[str, float | int | str | bool] = {
        "device": str(device),
        "scene_shape": f"{bands}x{rows}x{cols}",
        "tile_size": tile_size,
        "overlap": overlap,
        "use_memmap": use_memmap,
        "wall_seconds": round(wall_s, 4),
        **res.metrics.to_dict(),
    }
    return summary


def main() -> None:
    """CLI entrypoint for tiling benchmark."""
    parser = argparse.ArgumentParser(description="Benchmark TerraSpectra tiled inference")
    parser.add_argument("--rows", type=int, default=1024)
    parser.add_argument("--cols", type=int, default=1024)
    parser.add_argument("--bands", type=int, default=32)
    parser.add_argument("--tile-size", type=int, default=256)
    parser.add_argument("--overlap", type=int, default=32)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--memmap", action="store_true")
    args = parser.parse_args()

    result = run_benchmark(
        rows=args.rows,
        cols=args.cols,
        bands=args.bands,
        tile_size=args.tile_size,
        overlap=args.overlap,
        max_batch_size=args.batch_size,
        use_memmap=args.memmap,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
