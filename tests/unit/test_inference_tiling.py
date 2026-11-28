"""Unit tests for spatial tiling, reflection padding, windowed reads, and Hann stitching."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from terraspectra.inference.stitch import (
    MemmapTileStitcher,
    TileStitcher,
    hann_window_2d,
    write_stitched_geotiff,
)
from terraspectra.inference.tiling import (
    TileSpec,
    TilingConfig,
    build_tile_batch,
    generate_tile_grid,
    order_tiles,
    pad_tile_reflection,
    preprocess_tile,
    read_tile_window,
)

pytestmark = pytest.mark.unit


def test_tiling_config_validation() -> None:
    cfg = TilingConfig(tile_size=64, overlap=16)
    assert cfg.stride == 48

    with pytest.raises(ValueError, match="tile_size"):
        TilingConfig(tile_size=8, overlap=2)
    with pytest.raises(ValueError, match="overlap"):
        TilingConfig(tile_size=64, overlap=-1)
    with pytest.raises(ValueError, match="strictly less"):
        TilingConfig(tile_size=64, overlap=64)


def test_generate_tile_grid_coverage_and_ordering() -> None:
    grid = generate_tile_grid(100, 140, tile_size=64, overlap=16, order="row_major")
    assert len(grid) == 6  # 2 rows x 3 cols
    assert grid.get(0) is not None
    assert grid.get_by_grid(1, 2) is not None

    serp = generate_tile_grid(100, 140, tile_size=64, overlap=16, order="serpentine")
    row1_cols = [t.col_idx for t in serp.tiles if t.row_idx == 1]
    assert row1_cols == [2, 1, 0]

    morton = generate_tile_grid(100, 140, tile_size=64, overlap=16, order="morton")
    assert len(morton) == len(grid)
    assert [t.tile_id for t in morton.tiles] == list(range(len(morton)))


def test_pad_tile_reflection_including_tiny_edge() -> None:
    tile = np.arange(12, dtype=np.float32).reshape(1, 3, 4)
    padded = pad_tile_reflection(tile, target_h=8, target_w=10)
    assert padded.shape == (1, 8, 10)
    assert np.allclose(padded[:, :3, :4], tile)

    # Edge case: 1x1 tile padded to 16x16
    tiny = np.array([[[0.42]]], dtype=np.float32)
    padded_tiny = pad_tile_reflection(tiny, target_h=16, target_w=16)
    assert padded_tiny.shape == (1, 16, 16)
    assert np.allclose(padded_tiny, 0.42)


def test_read_tile_window_and_preprocess_and_batch() -> None:
    cube = np.random.RandomState(0).rand(4, 50, 60).astype(np.float32)
    cube[:, 0, 0] = np.nan
    cube[:, 0, 1] = -9999.0

    grid = generate_tile_grid(50, 60, tile_size=32, overlap=8)
    tiles = []
    for spec in grid.tiles:
        raw = read_tile_window(cube, spec)
        assert raw.shape == (4, 32, 32)
        pre = preprocess_tile(raw, mean=0.5, std=0.25)
        assert np.all(np.isfinite(pre))
        tiles.append(pre)

    batch = build_tile_batch(tiles)
    assert batch.shape == (len(grid), 4, 32, 32)
    assert batch.dtype == np.float32


def test_hann_window_2d_and_stitcher_constant_field() -> None:
    w = hann_window_2d(32, 32, min_weight=1e-3)
    assert w.shape == (32, 32)
    assert float(w.min()) >= 1e-3
    assert float(w.max()) <= 1.0

    grid = generate_tile_grid(70, 90, tile_size=32, overlap=8)
    stitcher = TileStitcher(rows=70, cols=90, channels=2, tile_size=32)
    for spec in grid.tiles:
        pred = np.ones((2, 32, 32), dtype=np.float32)
        pred[1] = 2.5
        stitcher.add_tile(spec, pred)

    assert stitcher.coverage_mask().all()
    out = stitcher.finalize()
    assert out.shape == (2, 70, 90)
    assert np.allclose(out[0], 1.0, atol=1e-5)
    assert np.allclose(out[1], 2.5, atol=1e-5)


def test_memmap_stitcher_and_geotiff_write(tmp_path: Path) -> None:
    grid = generate_tile_grid(64, 80, tile_size=32, overlap=8)
    with MemmapTileStitcher(rows=64, cols=80, channels=1, tile_size=32, work_dir=tmp_path) as st:
        for spec in grid.tiles:
            st.add_tile(spec, np.full((1, 32, 32), 0.75, dtype=np.float32))
        out = st.finalize()

    assert out.shape == (1, 64, 80)
    assert np.allclose(out, 0.75, atol=1e-5)

    written = write_stitched_geotiff(tmp_path / "stitched.tif", out[0])
    assert written.exists()
