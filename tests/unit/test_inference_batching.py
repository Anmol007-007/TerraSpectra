"""Unit tests for dynamic GPU/CPU batching, OOM backoff, DataLoader, and throughput metrics."""

from __future__ import annotations

import numpy as np
import pytest
import torch

from terraspectra.inference.batching import (
    CUDAStreamRunner,
    ThroughputMetrics,
    ThroughputTracker,
    TileDataset,
    create_tile_dataloader,
    run_with_oom_backoff,
    select_dynamic_batch_size,
    to_device_pinned,
)
from terraspectra.inference.tiling import generate_tile_grid

pytestmark = pytest.mark.unit


def test_select_dynamic_batch_size_bounds() -> None:
    bs_large = select_dynamic_batch_size(
        (32, 64, 64), "cpu", max_batch_size=16, free_vram_bytes=2 * 1024**3
    )
    assert bs_large == 16

    bs_tiny = select_dynamic_batch_size(
        (32, 256, 256), "cpu", max_batch_size=16, min_batch_size=1, free_vram_bytes=1024
    )
    assert bs_tiny == 1


def test_run_with_oom_backoff_halves_and_recovers() -> None:
    calls: list[int] = []

    def flaky_fn(x: torch.Tensor) -> torch.Tensor:
        calls.append(int(x.shape[0]))
        if x.shape[0] > 2:
            raise RuntimeError("CUDA out of memory. Tried to allocate 512 MiB")
        return x * 2.0

    batch = torch.ones((8, 4, 8, 8), dtype=torch.float32)
    retries_seen: list[int] = []
    out, retries = run_with_oom_backoff(flaky_fn, batch, on_retry=retries_seen.append)

    assert out.shape == batch.shape
    assert torch.allclose(out, batch * 2.0)
    assert retries > 0
    assert retries_seen[0] == 4
    assert 2 in retries_seen


def test_run_with_oom_backoff_reraises_non_oom() -> None:
    def broken_fn(_x: torch.Tensor) -> torch.Tensor:
        raise ValueError("bad tensor shape")

    with pytest.raises(ValueError, match="bad tensor shape"):
        run_with_oom_backoff(broken_fn, torch.ones((4, 2)))


def test_to_device_pinned_and_cuda_stream_runner_cpu_fallback() -> None:
    arr = np.ones((2, 4, 8, 8), dtype=np.float32)
    t = to_device_pinned(arr, "cpu", use_pinned=True)
    assert t.device.type == "cpu"
    assert t.dtype == torch.float32

    runner = CUDAStreamRunner("cpu", enabled=True)
    assert runner.enabled is False
    res = runner.run(lambda: t + 1.0)
    assert torch.allclose(res, t + 1.0)


def test_tile_dataloader_and_throughput_tracker() -> None:
    cube = np.random.RandomState(7).rand(4, 48, 48).astype(np.float32)
    grid = generate_tile_grid(48, 48, tile_size=32, overlap=8)
    ds = TileDataset(cube, grid.tiles)
    loader = create_tile_dataloader(ds, batch_size=2)

    tracker = ThroughputTracker(batch_size=2)
    total_seen = 0
    for tile_ids, batch in loader:
        assert batch.ndim == 4
        assert batch.shape[1:] == (4, 32, 32)
        n = len(tile_ids)
        total_seen += n
        tracker.record_batch(n, tile_pixels=32 * 32, tile_bytes=4 * 32 * 32 * 4)

    assert total_seen == len(grid)
    metrics: ThroughputMetrics = tracker.snapshot()
    assert metrics.total_tiles == len(grid)
    assert metrics.tiles_per_second > 0.0
    assert metrics.to_dict()["batch_size_used"] == 2
