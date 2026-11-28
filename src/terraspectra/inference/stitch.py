"""Seamless 2D Hann-window tile stitching and memmap-backed accumulation."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from terraspectra.core.constants import DEFAULT_CRS, NODATA
from terraspectra.data.writers import write_geotiff
from terraspectra.inference.tiling import TileSpec


def hann_window_2d(height: int, width: int, min_weight: float = 1e-5) -> NDArray[np.float32]:
    """Create a 2D separable Hann blending window with positive floor weights.

    Using a small positive ``min_weight`` ensures border pixels covered by only
    a single tile still receive non-zero weight during normalisation.

    Args:
        height: Window height in pixels.
        width: Window width in pixels.
        min_weight: Minimum weight floor in (0, 1].

    Returns:
        Float32 array of shape [height, width] with values in [min_weight, 1.0].
    """
    if height <= 0 or width <= 0:
        raise ValueError(f"Window dimensions must be positive, got ({height}, {width})")
    wy = np.hanning(height) if height > 1 else np.ones(1, dtype=np.float64)
    wx = np.hanning(width) if width > 1 else np.ones(1, dtype=np.float64)
    w2d = np.outer(wy, wx).astype(np.float32)
    return np.maximum(w2d, np.float32(min_weight))


class TileStitcher:
    """In-memory Hann-weighted tile stitcher for scene-level predictions.

    Accumulates ``sum(w * pred)`` and ``sum(w)`` across overlapping tiles and
    normalises by the weight sum to eliminate seam artifacts.
    """

    def __init__(
        self,
        rows: int,
        cols: int,
        channels: int = 1,
        tile_size: int = 256,
        min_weight: float = 1e-5,
    ) -> None:
        if rows <= 0 or cols <= 0 or channels <= 0:
            raise ValueError(f"Invalid stitcher shape ({channels}, {rows}, {cols})")
        self.rows = rows
        self.cols = cols
        self.channels = channels
        self.tile_size = tile_size
        self._window = hann_window_2d(tile_size, tile_size, min_weight=min_weight)
        self._weighted_sum = np.zeros((channels, rows, cols), dtype=np.float32)
        self._weight_sum = np.zeros((rows, cols), dtype=np.float32)
        self._tiles_added = 0

    @property
    def tiles_added(self) -> int:
        """Number of tiles accumulated so far."""
        return self._tiles_added

    def add_tile(self, spec: TileSpec, prediction: NDArray[np.float32]) -> None:
        """Accumulate a single tile prediction into the stitched canvas.

        Args:
            spec: TileSpec locating the tile in the output raster.
            prediction: Tile prediction array of shape [H, W] or [C, H, W].
        """
        arr = np.asarray(prediction, dtype=np.float32)
        if arr.ndim == 2:
            arr = arr[None, :, :]
        if arr.ndim != 3 or arr.shape[0] != self.channels:
            raise ValueError(
                f"Expected prediction with {self.channels} channels, got shape {prediction.shape}"
            )

        h, w = spec.height, spec.width
        valid_pred = arr[:, :h, :w]
        weights = self._window[:h, :w]

        r0, r1 = spec.row_off, spec.row_off + h
        c0, c1 = spec.col_off, spec.col_off + w

        self._weighted_sum[:, r0:r1, c0:c1] += valid_pred * weights[None, :, :]
        self._weight_sum[r0:r1, c0:c1] += weights
        self._tiles_added += 1

    def coverage_mask(self) -> NDArray[np.bool_]:
        """Return boolean mask of pixels that received at least one tile."""
        return np.asarray(self._weight_sum > 0.0, dtype=bool)

    def finalize(self) -> NDArray[np.float32]:
        """Normalise accumulated weighted predictions by total weight per pixel.

        Returns:
            Float32 array of shape [channels, rows, cols] (or [rows, cols] if channels == 1
            via ``finalize_2d``).
        """
        denom = np.maximum(self._weight_sum, np.float32(1e-8))[None, :, :]
        return np.asarray(self._weighted_sum / denom, dtype=np.float32)

    def finalize_2d(self) -> NDArray[np.float32]:
        """Return [rows, cols] array for single-channel stitchers."""
        if self.channels != 1:
            raise ValueError(f"finalize_2d requires channels=1, got {self.channels}")
        return self.finalize()[0]


class MemmapTileStitcher:
    """Disk-backed ``np.memmap`` stitcher for massive scenes (e.g. 2048x2048+).

    Keeps peak RAM proportional to a single tile rather than the full output
    raster.
    """

    def __init__(
        self,
        rows: int,
        cols: int,
        channels: int = 1,
        tile_size: int = 256,
        min_weight: float = 1e-5,
        work_dir: Path | str | None = None,
    ) -> None:
        if rows <= 0 or cols <= 0 or channels <= 0:
            raise ValueError(f"Invalid stitcher shape ({channels}, {rows}, {cols})")
        self.rows = rows
        self.cols = cols
        self.channels = channels
        self.tile_size = tile_size
        self._window = hann_window_2d(tile_size, tile_size, min_weight=min_weight)
        self._tiles_added = 0

        self._owns_dir = work_dir is None
        self._dir = Path(tempfile.mkdtemp(prefix="ts_stitch_")) if work_dir is None else Path(work_dir)
        self._dir.mkdir(parents=True, exist_ok=True)

        self._weighted_path = self._dir / "weighted_sum.dat"
        self._weight_path = self._dir / "weight_sum.dat"
        self._out_path = self._dir / "stitched_out.dat"

        self._weighted_sum: np.memmap[Any, np.dtype[np.float32]] = np.memmap(
            self._weighted_path, dtype=np.float32, mode="w+", shape=(channels, rows, cols)
        )
        self._weight_sum: np.memmap[Any, np.dtype[np.float32]] = np.memmap(
            self._weight_path, dtype=np.float32, mode="w+", shape=(rows, cols)
        )
        self._closed = False

    @property
    def tiles_added(self) -> int:
        """Number of tiles accumulated so far."""
        return self._tiles_added

    def add_tile(self, spec: TileSpec, prediction: NDArray[np.float32]) -> None:
        """Accumulate a single tile prediction into the memmap accumulators."""
        if self._closed:
            raise RuntimeError("Cannot add_tile to a closed MemmapTileStitcher")
        arr = np.asarray(prediction, dtype=np.float32)
        if arr.ndim == 2:
            arr = arr[None, :, :]
        if arr.ndim != 3 or arr.shape[0] != self.channels:
            raise ValueError(
                f"Expected prediction with {self.channels} channels, got shape {prediction.shape}"
            )

        h, w = spec.height, spec.width
        valid_pred = arr[:, :h, :w]
        weights = self._window[:h, :w]

        r0, r1 = spec.row_off, spec.row_off + h
        c0, c1 = spec.col_off, spec.col_off + w

        self._weighted_sum[:, r0:r1, c0:c1] += valid_pred * weights[None, :, :]
        self._weight_sum[r0:r1, c0:c1] += weights
        self._tiles_added += 1

    def finalize_to_memmap(self, chunk_rows: int = 256) -> np.memmap[Any, np.dtype[np.float32]]:
        """Normalise row-by-row into a memmap output file without full-scene RAM allocation."""
        out: np.memmap[Any, np.dtype[np.float32]] = np.memmap(
            self._out_path, dtype=np.float32, mode="w+", shape=(self.channels, self.rows, self.cols)
        )
        for r0 in range(0, self.rows, chunk_rows):
            r1 = min(self.rows, r0 + chunk_rows)
            denom = np.maximum(self._weight_sum[r0:r1, :], np.float32(1e-8))[None, :, :]
            out[:, r0:r1, :] = self._weighted_sum[:, r0:r1, :] / denom
        out.flush()
        return out

    def finalize(self) -> NDArray[np.float32]:
        """Normalise and return an in-memory float32 array [channels, rows, cols]."""
        mm = self.finalize_to_memmap()
        return np.array(mm, dtype=np.float32)

    def close(self) -> None:
        """Flush, release memmaps, and delete temporary directory if owned."""
        if self._closed:
            return
        self._closed = True
        try:
            self._weighted_sum.flush()
            self._weight_sum.flush()
        except Exception:
            pass
        del self._weighted_sum
        del self._weight_sum
        if self._owns_dir and self._dir.exists():
            shutil.rmtree(self._dir, ignore_errors=True)

    def __enter__(self) -> MemmapTileStitcher:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()


def write_stitched_geotiff(
    path: str | Path,
    stitched: NDArray[np.float32],
    crs: str = DEFAULT_CRS,
    transform: tuple[float, float, float, float, float, float] | None = None,
    nodata: float = NODATA,
    metadata_tags: dict[str, str] | None = None,
) -> Path:
    """Write a stitched prediction raster ([H, W] or [C, H, W]) to GeoTIFF/NPZ.

    Args:
        path: Output file path.
        stitched: Stitched prediction array [H, W] or [C, H, W].
        crs: Coordinate reference system string.
        transform: 6-element GDAL/Affine transform tuple.
        nodata: Nodata sentinel value.
        metadata_tags: Optional GeoTIFF metadata tags.

    Returns:
        Path to the written output file.
    """
    arr = np.asarray(stitched, dtype=np.float32)
    if arr.ndim == 2:
        arr = arr[None, :, :]
    elif arr.ndim != 3:
        raise ValueError(f"Expected 2D or 3D stitched array, got shape {arr.shape}")

    return write_geotiff(
        path=path,
        cube=arr,
        crs=crs,
        transform=transform,
        nodata=nodata,
        metadata_tags=metadata_tags,
    )
