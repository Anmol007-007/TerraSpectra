"""GPU/CPU dynamic batching, OOM backoff, pinned memory, CUDA streams, and tile DataLoader."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import torch
from numpy.typing import NDArray
from torch.utils.data import DataLoader, Dataset

from terraspectra.data.readers import CubeReader
from terraspectra.inference.tiling import TileSpec, preprocess_tile, read_tile_window


@dataclass
class ThroughputMetrics:
    """Performance and batching telemetry for tiled inference."""

    total_tiles: int = 0
    total_pixels: int = 0
    total_bytes: int = 0
    elapsed_seconds: float = 0.0
    batch_size_used: int = 1
    oom_retries: int = 0

    @property
    def tiles_per_second(self) -> float:
        """Return tile throughput in tiles/sec."""
        return self.total_tiles / max(self.elapsed_seconds, 1e-6)

    @property
    def pixels_per_second(self) -> float:
        """Return pixel throughput in pixels/sec."""
        return self.total_pixels / max(self.elapsed_seconds, 1e-6)

    @property
    def mb_per_second(self) -> float:
        """Return data throughput in MB/sec."""
        return (self.total_bytes / (1024.0 * 1024.0)) / max(self.elapsed_seconds, 1e-6)

    def to_dict(self) -> dict[str, float | int]:
        """Serialize metrics to a JSON-friendly dictionary."""
        return {
            "total_tiles": self.total_tiles,
            "total_pixels": self.total_pixels,
            "total_bytes": self.total_bytes,
            "elapsed_seconds": round(self.elapsed_seconds, 4),
            "tiles_per_second": round(self.tiles_per_second, 2),
            "pixels_per_second": round(self.pixels_per_second, 2),
            "mb_per_second": round(self.mb_per_second, 2),
            "batch_size_used": self.batch_size_used,
            "oom_retries": self.oom_retries,
        }


class ThroughputTracker:
    """Mutable context tracker that records tiled inference throughput."""

    def __init__(self, batch_size: int = 1) -> None:
        self._start: float = time.perf_counter()
        self._tiles: int = 0
        self._pixels: int = 0
        self._bytes: int = 0
        self._oom_retries: int = 0
        self._batch_size: int = batch_size

    def record_batch(self, n_tiles: int, tile_pixels: int, tile_bytes: int) -> None:
        """Record a completed batch of tiles."""
        self._tiles += n_tiles
        self._pixels += n_tiles * tile_pixels
        self._bytes += n_tiles * tile_bytes

    def record_oom_retry(self) -> None:
        """Increment OOM retry counter."""
        self._oom_retries += 1

    def snapshot(self) -> ThroughputMetrics:
        """Return current ThroughputMetrics snapshot."""
        return ThroughputMetrics(
            total_tiles=self._tiles,
            total_pixels=self._pixels,
            total_bytes=self._bytes,
            elapsed_seconds=max(0.0, time.perf_counter() - self._start),
            batch_size_used=self._batch_size,
            oom_retries=self._oom_retries,
        )


def select_dynamic_batch_size(
    tile_shape: tuple[int, int, int],
    device: torch.device | str,
    *,
    max_batch_size: int = 16,
    min_batch_size: int = 1,
    activation_multiplier: float = 12.0,
    free_vram_bytes: int | None = None,
) -> int:
    """Select an appropriate batch size based on available device memory.

    Args:
        tile_shape: Single tile shape (bands, height, width).
        device: Target PyTorch device.
        max_batch_size: Upper bound on batch size.
        min_batch_size: Lower bound on batch size.
        activation_multiplier: Estimated peak activation memory factor over input size.
        free_vram_bytes: Optional explicit free VRAM override (useful for testing).

    Returns:
        Selected integer batch size in [min_batch_size, max_batch_size].
    """
    dev = torch.device(device)
    tile_bytes = max(1, int(np.prod(tile_shape)) * 4)
    est_per_tile = int(tile_bytes * activation_multiplier)

    if free_vram_bytes is None:
        if dev.type == "cuda" and torch.cuda.is_available():
            free_bytes, _total = torch.cuda.mem_get_info(dev)
            free_vram_bytes = int(free_bytes * 0.70)
        else:
            # Conservative CPU batch budget (~256 MB)
            free_vram_bytes = 256 * 1024 * 1024

    if est_per_tile <= 0:
        return max_batch_size

    fit = max(min_batch_size, free_vram_bytes // est_per_tile)
    # Snap down to power of 2 for kernel efficiency while respecting bounds
    pow2 = 1 << (fit.bit_length() - 1) if fit >= 1 else 1
    return max(min_batch_size, min(max_batch_size, pow2))


def is_oom_error(exc: BaseException) -> bool:
    """Return True if an exception represents a GPU/CPU out-of-memory failure."""
    if isinstance(exc, torch.OutOfMemoryError):
        return True
    if isinstance(exc, RuntimeError):
        msg = str(exc).lower()
        return "out of memory" in msg or "cuda error: out of memory" in msg
    return False


def run_with_oom_backoff(
    fn: Callable[[torch.Tensor], torch.Tensor],
    batch: torch.Tensor,
    *,
    min_batch_size: int = 1,
    on_retry: Callable[[int], None] | None = None,
) -> tuple[torch.Tensor, int]:
    """Execute ``fn(batch)`` and halve the batch size recursively on OOM.

    Args:
        fn: Callable mapping input tensor [N, ...] -> output tensor [N, ...].
        batch: Input batch tensor of shape [N, ...].
        min_batch_size: Minimum sub-batch size before re-raising OOM.
        on_retry: Optional callback invoked with the halved sub-batch size.

    Returns:
        Tuple of (concatenated output tensor, number of OOM retries performed).
    """
    try:
        return fn(batch), 0
    except Exception as exc:
        if not is_oom_error(exc):
            raise
        n = int(batch.shape[0])
        if n <= min_batch_size:
            raise
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        half = max(min_batch_size, n // 2)
        if on_retry is not None:
            on_retry(half)

        outputs: list[torch.Tensor] = []
        retries = 1
        for start in range(0, n, half):
            sub = batch[start : start + half]
            sub_out, sub_retries = run_with_oom_backoff(
                fn, sub, min_batch_size=min_batch_size, on_retry=on_retry
            )
            outputs.append(sub_out)
            retries += sub_retries
        return torch.cat(outputs, dim=0), retries


def to_device_pinned(
    tensor_or_array: torch.Tensor | NDArray[np.float32],
    device: torch.device | str,
    *,
    use_pinned: bool = True,
) -> torch.Tensor:
    """Transfer a tensor or NumPy array to ``device`` using pinned memory on CUDA.

    Args:
        tensor_or_array: Input CPU tensor or float32 NumPy array.
        device: Target compute device.
        use_pinned: Whether to pin host memory and use non_blocking transfer on CUDA.

    Returns:
        Float32 tensor on ``device``.
    """
    dev = torch.device(device)
    t = (
        tensor_or_array
        if isinstance(tensor_or_array, torch.Tensor)
        else torch.from_numpy(np.ascontiguousarray(tensor_or_array, dtype=np.float32))
    )
    if t.dtype != torch.float32:
        t = t.float()

    if dev.type == "cuda" and use_pinned and t.device.type == "cpu":
        t = t.pin_memory()
        return t.to(dev, non_blocking=True)
    return t.to(dev)


class CUDAStreamRunner:
    """Optional CUDA stream wrapper for overlapping H2D transfers and compute."""

    def __init__(self, device: torch.device | str, enabled: bool = True) -> None:
        self.device = torch.device(device)
        self.enabled = bool(enabled and self.device.type == "cuda" and torch.cuda.is_available())
        self._stream: Any = torch.cuda.Stream(device=self.device) if self.enabled else None

    def run(self, fn: Callable[[], torch.Tensor]) -> torch.Tensor:
        """Execute ``fn()`` inside the dedicated CUDA stream if enabled."""
        if not self.enabled or self._stream is None:
            return fn()
        with torch.cuda.stream(self._stream):
            out = fn()
        self._stream.synchronize()
        return out


class TileDataset(Dataset[tuple[int, NDArray[np.float32]]]):
    """PyTorch Dataset that streams and preprocesses tiles lazily by index."""

    def __init__(
        self,
        source: CubeReader | NDArray[Any],
        tiles: Sequence[TileSpec],
        *,
        bands: list[int] | None = None,
        mean: NDArray[np.float32] | float | None = None,
        std: NDArray[np.float32] | float | None = None,
        clip_range: tuple[float, float] | None = (0.0, 1.0),
    ) -> None:
        self.source = source
        self.tiles = list(tiles)
        self.bands = bands
        self.mean = mean
        self.std = std
        self.clip_range = clip_range

    def __len__(self) -> int:
        return len(self.tiles)

    def __getitem__(self, idx: int) -> tuple[int, NDArray[np.float32]]:
        spec = self.tiles[idx]
        raw = read_tile_window(self.source, spec, bands=self.bands)
        pre = preprocess_tile(raw, mean=self.mean, std=self.std, clip_range=self.clip_range)
        return spec.tile_id, pre


def create_tile_dataloader(
    dataset: TileDataset,
    batch_size: int = 4,
    *,
    num_workers: int = 0,
    pin_memory: bool = False,
) -> DataLoader[tuple[torch.Tensor, torch.Tensor]]:
    """Create a PyTorch DataLoader for deterministic ordered tile streaming."""
    return DataLoader(
        dataset,
        batch_size=max(1, batch_size),
        shuffle=False,
        num_workers=num_workers,
        pin_memory=pin_memory and torch.cuda.is_available(),
        drop_last=False,
    )
