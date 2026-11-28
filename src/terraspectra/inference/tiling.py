"""Tile grid generation, overlap configuration, reflection padding, and windowed tile reading.

Implements memory-safe spatial tiling for large hyperspectral rasters so that
only one tile (or mini-batch of tiles) is held in RAM at a time.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray

from terraspectra.data.readers import CubeReader
from terraspectra.data.windows import Window

TileOrder = Literal["row_major", "serpentine", "morton"]


@dataclass(frozen=True)
class TilingConfig:
    """Configuration for spatial tiling and overlap.

    Attributes:
        tile_size: Square tile side length in pixels (must be >= 16).
        overlap: Overlap between adjacent tiles in pixels (0 <= overlap < tile_size).
        order: Spatial traversal order ('row_major', 'serpentine', or 'morton').
        pad_mode: Padding mode for edge tiles ('reflect' or 'edge').
    """

    tile_size: int = 256
    overlap: int = 32
    order: TileOrder = "row_major"
    pad_mode: Literal["reflect", "edge"] = "reflect"

    def __post_init__(self) -> None:
        if self.tile_size < 16:
            raise ValueError(f"tile_size must be >= 16, got {self.tile_size}")
        if self.overlap < 0:
            raise ValueError(f"overlap must be >= 0, got {self.overlap}")
        if self.overlap >= self.tile_size:
            raise ValueError(
                f"overlap ({self.overlap}) must be strictly less than tile_size ({self.tile_size})"
            )

    @property
    def stride(self) -> int:
        """Step size between consecutive tile origins."""
        return self.tile_size - self.overlap


@dataclass(frozen=True)
class TileSpec:
    """Metadata describing a single spatial tile in a scene grid.

    Attributes:
        tile_id: Sequential 0-based identifier after ordering.
        row_idx: Grid row index (0-based).
        col_idx: Grid column index (0-based).
        row_off: Top pixel offset in the source raster.
        col_off: Left pixel offset in the source raster.
        height: Valid (unpadded) tile height in pixels.
        width: Valid (unpadded) tile width in pixels.
        pad_bottom: Reflection padding added on the bottom edge.
        pad_right: Reflection padding added on the right edge.
        tile_size: Target padded square tile size.
    """

    tile_id: int
    row_idx: int
    col_idx: int
    row_off: int
    col_off: int
    height: int
    width: int
    pad_bottom: int
    pad_right: int
    tile_size: int

    @property
    def window(self) -> Window:
        """Return the unpadded source raster Window."""
        return Window(
            row_off=self.row_off,
            col_off=self.col_off,
            height=self.height,
            width=self.width,
        )

    @property
    def needs_padding(self) -> bool:
        """Return True if this edge tile requires padding to reach tile_size."""
        return self.pad_bottom > 0 or self.pad_right > 0


def _morton_code(x: int, y: int) -> int:
    """Compute 2D Morton (Z-order) code by interleaving bits of x and y."""
    code = 0
    for bit in range(16):
        code |= ((x >> bit) & 1) << (2 * bit)
        code |= ((y >> bit) & 1) << (2 * bit + 1)
    return code


def order_tiles(tiles: Sequence[TileSpec], order: TileOrder = "row_major") -> list[TileSpec]:
    """Reorder a list of TileSpecs and assign sequential tile_ids.

    Args:
        tiles: Input sequence of TileSpec objects.
        order: Traversal strategy ('row_major', 'serpentine', or 'morton').

    Returns:
        Reordered list of TileSpec with updated tile_id values.
    """
    if order == "row_major":
        sorted_tiles = sorted(tiles, key=lambda t: (t.row_idx, t.col_idx))
    elif order == "serpentine":
        sorted_tiles = sorted(
            tiles,
            key=lambda t: (t.row_idx, t.col_idx if t.row_idx % 2 == 0 else -t.col_idx),
        )
    elif order == "morton":
        sorted_tiles = sorted(tiles, key=lambda t: _morton_code(t.col_idx, t.row_idx))
    else:
        raise ValueError(f"Unsupported tile order: {order}")

    return [
        TileSpec(
            tile_id=idx,
            row_idx=t.row_idx,
            col_idx=t.col_idx,
            row_off=t.row_off,
            col_off=t.col_off,
            height=t.height,
            width=t.width,
            pad_bottom=t.pad_bottom,
            pad_right=t.pad_right,
            tile_size=t.tile_size,
        )
        for idx, t in enumerate(sorted_tiles)
    ]


class TileIndex:
    """Spatial index over a generated tile grid for fast lookup."""

    def __init__(self, tiles: Sequence[TileSpec], rows: int, cols: int, config: TilingConfig) -> None:
        self.tiles = list(tiles)
        self.rows = rows
        self.cols = cols
        self.config = config
        self._by_id: dict[int, TileSpec] = {t.tile_id: t for t in self.tiles}
        self._by_rc: dict[tuple[int, int], TileSpec] = {
            (t.row_idx, t.col_idx): t for t in self.tiles
        }

    def __len__(self) -> int:
        return len(self.tiles)

    def get(self, tile_id: int) -> TileSpec | None:
        """Look up a tile by its sequential tile_id."""
        return self._by_id.get(tile_id)

    def get_by_grid(self, row_idx: int, col_idx: int) -> TileSpec | None:
        """Look up a tile by its (row_idx, col_idx) grid coordinates."""
        return self._by_rc.get((row_idx, col_idx))


def _axis_offsets(length: int, tile_size: int, stride: int) -> list[int]:
    """Compute 1D tile start offsets ensuring complete coverage of [0, length)."""
    if length <= tile_size:
        return [0]
    n_steps = math.ceil((length - tile_size) / stride) + 1
    offsets = [i * stride for i in range(n_steps)]
    # Ensure the last tile reaches the end
    while offsets[-1] + tile_size < length:
        offsets.append(offsets[-1] + stride)
    return offsets


def generate_tile_grid(
    rows: int,
    cols: int,
    config: TilingConfig | None = None,
    *,
    tile_size: int | None = None,
    overlap: int | None = None,
    order: TileOrder | None = None,
) -> TileIndex:
    """Generate a complete overlapping tile grid covering (rows, cols).

    Args:
        rows: Total raster height in pixels.
        cols: Total raster width in pixels.
        config: Optional TilingConfig instance.
        tile_size: Optional override for tile_size.
        overlap: Optional override for overlap.
        order: Optional override for tile ordering.

    Returns:
        TileIndex containing ordered TileSpec entries covering every pixel.
    """
    if rows <= 0 or cols <= 0:
        raise ValueError(f"Raster dimensions must be positive, got ({rows}, {cols})")

    base = config or TilingConfig()
    cfg = TilingConfig(
        tile_size=tile_size if tile_size is not None else base.tile_size,
        overlap=overlap if overlap is not None else base.overlap,
        order=order if order is not None else base.order,
        pad_mode=base.pad_mode,
    )

    r_offsets = _axis_offsets(rows, cfg.tile_size, cfg.stride)
    c_offsets = _axis_offsets(cols, cfg.tile_size, cfg.stride)

    raw_tiles: list[TileSpec] = []
    tid = 0
    for ri, r_off in enumerate(r_offsets):
        h = min(cfg.tile_size, rows - r_off)
        pad_b = cfg.tile_size - h
        for ci, c_off in enumerate(c_offsets):
            w = min(cfg.tile_size, cols - c_off)
            pad_r = cfg.tile_size - w
            raw_tiles.append(
                TileSpec(
                    tile_id=tid,
                    row_idx=ri,
                    col_idx=ci,
                    row_off=r_off,
                    col_off=c_off,
                    height=h,
                    width=w,
                    pad_bottom=pad_b,
                    pad_right=pad_r,
                    tile_size=cfg.tile_size,
                )
            )
            tid += 1

    ordered = order_tiles(raw_tiles, order=cfg.order)
    return TileIndex(tiles=ordered, rows=rows, cols=cols, config=cfg)


def pad_tile_reflection(
    tile: NDArray[np.float32],
    target_h: int,
    target_w: int,
) -> NDArray[np.float32]:
    """Pad a 2D [H, W] or 3D [B, H, W] tile on the bottom/right using reflection.

    Handles small edge tiles where padding exceeds the unpadded dimension by
    applying iterative reflection (or edge padding when a dimension is 1).

    Args:
        tile: Input array of shape [H, W] or [B, H, W].
        target_h: Desired output height.
        target_w: Desired output width.

    Returns:
        Padded float32 array of shape [target_h, target_w] or [B, target_h, target_w].
    """
    arr = np.asarray(tile, dtype=np.float32)
    if arr.ndim not in (2, 3):
        raise ValueError(f"Expected 2D or 3D tile array, got shape {arr.shape}")

    cur_h, cur_w = arr.shape[-2], arr.shape[-1]
    pad_h = max(0, target_h - cur_h)
    pad_w = max(0, target_w - cur_w)
    if pad_h == 0 and pad_w == 0:
        return arr

    out = arr
    # Iteratively reflect so pad_width never exceeds (dim - 1)
    while out.shape[-2] < target_h:
        cur = out.shape[-2]
        need = target_h - cur
        if cur <= 1:
            step = need
            pad_cfg = ((0, 0), (0, step), (0, 0)) if out.ndim == 3 else ((0, step), (0, 0))
            out = np.pad(out, pad_cfg, mode="edge")
        else:
            step = min(need, cur - 1)
            pad_cfg = ((0, 0), (0, step), (0, 0)) if out.ndim == 3 else ((0, step), (0, 0))
            out = np.pad(out, pad_cfg, mode="reflect")

    while out.shape[-1] < target_w:
        cur = out.shape[-1]
        need = target_w - cur
        if cur <= 1:
            step = need
            pad_cfg = ((0, 0), (0, 0), (0, step)) if out.ndim == 3 else ((0, 0), (0, step))
            out = np.pad(out, pad_cfg, mode="edge")
        else:
            step = min(need, cur - 1)
            pad_cfg = ((0, 0), (0, 0), (0, step)) if out.ndim == 3 else ((0, 0), (0, step))
            out = np.pad(out, pad_cfg, mode="reflect")

    return np.asarray(out, dtype=np.float32)


def read_tile_window(
    source: CubeReader | NDArray[Any],
    spec: TileSpec,
    bands: list[int] | None = None,
) -> NDArray[np.float32]:
    """Read a single spatial tile via windowed I/O and apply edge reflection padding.

    Args:
        source: CubeReader instance or 3D array/memmap [B, H, W].
        spec: TileSpec defining window bounds and padding.
        bands: Optional subset of 0-based band indices to read.

    Returns:
        Padded float32 array of shape [B_sub, spec.tile_size, spec.tile_size].
    """
    if isinstance(source, CubeReader):
        raw = source.read_window(spec.window, bands=bands)
    else:
        win = spec.window
        if bands is not None:
            raw = np.asarray(source[bands, win.row_off : win.row_off + win.height, win.col_off : win.col_off + win.width], dtype=np.float32)
        else:
            raw = np.asarray(source[:, win.row_off : win.row_off + win.height, win.col_off : win.col_off + win.width], dtype=np.float32)

    if spec.needs_padding:
        return pad_tile_reflection(raw, spec.tile_size, spec.tile_size)
    return np.asarray(raw, dtype=np.float32)


def preprocess_tile(
    tile: NDArray[np.float32],
    mean: NDArray[np.float32] | float | None = None,
    std: NDArray[np.float32] | float | None = None,
    clip_range: tuple[float, float] | None = (0.0, 1.0),
    nodata: float = -9999.0,
) -> NDArray[np.float32]:
    """Clean, clip, and normalize a single tile [B, H, W] in-place-safe float32.

    Args:
        tile: Input tile array [B, H, W].
        mean: Optional per-band [B] or scalar mean for standardization.
        std: Optional per-band [B] or scalar std for standardization.
        clip_range: Optional (min, max) reflectance clamp before standardization.
        nodata: Nodata sentinel value to replace with 0.0.

    Returns:
        Preprocessed float32 tile [B, H, W].
    """
    out = np.array(tile, dtype=np.float32, copy=True)
    invalid = ~np.isfinite(out) | (out == nodata)
    if np.any(invalid):
        out[invalid] = 0.0

    if clip_range is not None:
        np.clip(out, clip_range[0], clip_range[1], out=out)

    if mean is not None:
        m = np.asarray(mean, dtype=np.float32)
        if m.ndim == 1 and out.ndim == 3:
            m = m[:, None, None]
        out = out - m

    if std is not None:
        s = np.asarray(std, dtype=np.float32)
        s = np.maximum(s, np.float32(1e-6))
        if s.ndim == 1 and out.ndim == 3:
            s = s[:, None, None]
        out = out / s

    return np.asarray(out, dtype=np.float32)


def build_tile_batch(tiles: Sequence[NDArray[np.float32]]) -> NDArray[np.float32]:
    """Stack a sequence of preprocessed tiles into a contiguous float32 batch.

    Args:
        tiles: Non-empty sequence of tile arrays with identical shapes.

    Returns:
        Contiguous float32 array of shape [N, ...].
    """
    if not tiles:
        raise ValueError("Cannot build batch from an empty sequence of tiles")
    return np.ascontiguousarray(np.stack(tiles, axis=0), dtype=np.float32)
