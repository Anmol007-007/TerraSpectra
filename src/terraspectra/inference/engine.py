"""Tiled inference engine combining windowed reads, GPU batching, and Hann stitching."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import torch
from numpy.typing import NDArray

from terraspectra.data.readers import CubeReader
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
from terraspectra.inference.stitch import MemmapTileStitcher, TileStitcher
from terraspectra.inference.tiling import (
    TileIndex,
    TileSpec,
    TilingConfig,
    generate_tile_grid,
)


TileModelFn = Callable[[torch.Tensor], torch.Tensor]
ProgressCallback = Callable[[int, int], None]
CancelCheckFn = Callable[[], bool]


@dataclass
class TiledInferenceResult:
    """Output container from TiledInferenceEngine."""

    prediction: NDArray[np.float32]
    tile_count: int
    metrics: ThroughputMetrics
    cancelled: bool = False


def infer_tile_batch(
    model_fn: TileModelFn,
    batch: torch.Tensor | NDArray[np.float32],
    device: torch.device | str = "cpu",
    *,
    use_pinned: bool = True,
    use_cuda_stream: bool = False,
    min_batch_size: int = 1,
    on_oom_retry: Callable[[int], None] | None = None,
) -> tuple[NDArray[np.float32], int]:
    """Run model inference on a single batch of tiles with pinned transfer and OOM backoff.

    Args:
        model_fn: Callable or nn.Module mapping [N, B, H, W] -> [N, C, H, W] or [N, H, W].
        batch: Input tile batch [N, B, H, W].
        device: Compute device.
        use_pinned: Use pinned memory for CUDA transfers.
        use_cuda_stream: Overlap H2D and compute on a dedicated CUDA stream.
        min_batch_size: Minimum batch size during OOM backoff.
        on_oom_retry: Optional callback when OOM backoff triggers.

    Returns:
        Tuple of (NumPy float32 prediction array, oom_retry_count).
    """
    dev = torch.device(device)
    runner = CUDAStreamRunner(dev, enabled=use_cuda_stream)

    def _exec() -> tuple[torch.Tensor, int]:
        dev_batch = to_device_pinned(batch, dev, use_pinned=use_pinned)
        with torch.no_grad():
            return run_with_oom_backoff(
                model_fn,
                dev_batch,
                min_batch_size=min_batch_size,
                on_retry=on_oom_retry,
            )

    if runner.enabled:
        retries_box = [0]

        def _stream_call() -> torch.Tensor:
            out_t, retries = _exec()
            retries_box[0] = retries
            return out_t

        out_tensor = runner.run(_stream_call)
        retries = retries_box[0]
    else:
        out_tensor, retries = _exec()

    out_np = out_tensor.detach().cpu().numpy().astype(np.float32)
    if out_np.ndim == 3:
        # [N, H, W] -> [N, 1, H, W]
        out_np = out_np[:, None, :, :]
    return out_np, retries


class TiledInferenceEngine:
    """End-to-end memory-bounded tiled inference and seamless stitching engine."""

    def __init__(
        self,
        model_fn: TileModelFn,
        *,
        device: torch.device | str = "cpu",
        tiling_config: TilingConfig | None = None,
        max_batch_size: int = 8,
        use_pinned: bool = True,
        use_cuda_stream: bool = False,
        use_memmap: bool = False,
        memmap_threshold_pixels: int = 1024 * 1024,
        work_dir: Path | str | None = None,
    ) -> None:
        self.model_fn = model_fn
        self.device = torch.device(device)
        self.tiling_config = tiling_config or TilingConfig()
        self.max_batch_size = max_batch_size
        self.use_pinned = use_pinned
        self.use_cuda_stream = use_cuda_stream
        self.use_memmap = use_memmap
        self.memmap_threshold_pixels = memmap_threshold_pixels
        self.work_dir = work_dir

    def run(
        self,
        source: CubeReader | NDArray[Any],
        *,
        bands: list[int] | None = None,
        out_channels: int = 1,
        mean: NDArray[np.float32] | float | None = None,
        std: NDArray[np.float32] | float | None = None,
        clip_range: tuple[float, float] | None = (0.0, 1.0),
        on_progress: ProgressCallback | None = None,
        is_cancelled: CancelCheckFn | None = None,
    ) -> TiledInferenceResult:
        """Execute tiled inference across ``source`` and return stitched prediction.

        Args:
            source: CubeReader or 3D array/memmap of shape [B, H, W].
            bands: Optional subset of band indices.
            out_channels: Number of output prediction channels.
            mean: Optional normalization mean.
            std: Optional normalization std.
            clip_range: Optional reflectance clamp range.
            on_progress: Optional callback ``(tiles_completed, tiles_total)``.
            is_cancelled: Optional cancellation predicate checked between batches.

        Returns:
            TiledInferenceResult containing stitched [out_channels, H, W] array and metrics.
        """
        if isinstance(source, CubeReader):
            n_bands, rows, cols = source.shape
        else:
            n_bands, rows, cols = int(source.shape[0]), int(source.shape[1]), int(source.shape[2])

        eff_bands = len(bands) if bands is not None else n_bands
        grid: TileIndex = generate_tile_grid(rows, cols, config=self.tiling_config)
        total_tiles = len(grid)

        tile_sz = self.tiling_config.tile_size
        batch_size = select_dynamic_batch_size(
            tile_shape=(eff_bands, tile_sz, tile_sz),
            device=self.device,
            max_batch_size=self.max_batch_size,
        )

        dataset = TileDataset(
            source,
            grid.tiles,
            bands=bands,
            mean=mean,
            std=std,
            clip_range=clip_range,
        )
        loader = create_tile_dataloader(
            dataset,
            batch_size=batch_size,
            pin_memory=self.use_pinned and self.device.type == "cuda",
        )

        use_mm = self.use_memmap or (rows * cols >= self.memmap_threshold_pixels)
        stitcher: TileStitcher | MemmapTileStitcher
        if use_mm:
            stitcher = MemmapTileStitcher(
                rows=rows,
                cols=cols,
                channels=out_channels,
                tile_size=tile_sz,
                work_dir=self.work_dir,
            )
        else:
            stitcher = TileStitcher(
                rows=rows,
                cols=cols,
                channels=out_channels,
                tile_size=tile_sz,
            )

        tracker = ThroughputTracker(batch_size=batch_size)
        completed = 0
        cancelled = False
        tile_pixels = tile_sz * tile_sz
        tile_bytes = eff_bands * tile_pixels * 4

        try:
            for tile_ids_t, batch_t in loader:
                if is_cancelled is not None and is_cancelled():
                    cancelled = True
                    break

                preds_np, retries = infer_tile_batch(
                    self.model_fn,
                    batch_t,
                    device=self.device,
                    use_pinned=self.use_pinned,
                    use_cuda_stream=self.use_cuda_stream,
                )
                for _ in range(retries):
                    tracker.record_oom_retry()

                tile_ids = tile_ids_t.tolist()
                for idx, tid in enumerate(tile_ids):
                    spec = grid.get(int(tid))
                    if spec is not None:
                        stitcher.add_tile(spec, preds_np[idx])

                n_in_batch = len(tile_ids)
                completed += n_in_batch
                tracker.record_batch(n_in_batch, tile_pixels=tile_pixels, tile_bytes=tile_bytes)
                if on_progress is not None:
                    on_progress(completed, total_tiles)

            stitched = stitcher.finalize()
        finally:
            if isinstance(stitcher, MemmapTileStitcher):
                stitcher.close()

        return TiledInferenceResult(
            prediction=stitched,
            tile_count=completed,
            metrics=tracker.snapshot(),
            cancelled=cancelled,
        )
