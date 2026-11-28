"""Integration and property-based tests for tiling correctness and seam-free stitching."""

from __future__ import annotations

import numpy as np
import pytest
import torch
import torch.nn as nn

from terraspectra.inference.engine import TiledInferenceEngine
from terraspectra.inference.stitch import TileStitcher
from terraspectra.inference.tiling import TilingConfig, generate_tile_grid

pytestmark = pytest.mark.integration


class _PointwiseSpectralModel(nn.Module):
    """Deterministic spectral model (1x1 conv) whose output is shift-invariant."""

    def __init__(self, bands: int = 8) -> None:
        super().__init__()
        self.proj = nn.Conv2d(bands, 1, kernel_size=1, bias=True)
        with torch.no_grad():
            self.proj.weight.fill_(1.0 / bands)
            self.proj.bias.zero_()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.sigmoid(self.proj(x))


class _SpatialSmoothingModel(nn.Module):
    """3x3 spatial conv model to verify Hann blending eliminates overlap seams."""

    def __init__(self, bands: int = 4) -> None:
        super().__init__()
        self.conv = nn.Conv2d(bands, 1, kernel_size=3, padding=1, bias=False)
        with torch.no_grad():
            self.conv.weight.fill_(1.0 / (bands * 9.0))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.conv(x)


def test_tiled_vs_full_inference_small_scene() -> None:
    """Invariant: tiled == full inference within 1e-3 on a small scene."""
    rng = np.random.RandomState(123)
    cube = rng.rand(8, 48, 48).astype(np.float32)
    model = _PointwiseSpectralModel(bands=8).eval()

    with torch.no_grad():
        full_out = model(torch.from_numpy(cube[None, ...])).numpy()[0]

    engine = TiledInferenceEngine(
        model,
        device="cpu",
        tiling_config=TilingConfig(tile_size=24, overlap=8),
        max_batch_size=4,
    )
    res = engine.run(cube, clip_range=None)
    assert res.prediction.shape == full_out.shape
    max_diff = float(np.max(np.abs(res.prediction - full_out)))
    assert max_diff < 1e-3


def test_seam_artifact_smoothness_across_tile_boundary() -> None:
    """Verify no step discontinuity appears along tile overlap boundaries."""
    yy, xx = np.meshgrid(np.linspace(0, 1, 64), np.linspace(0, 1, 64), indexing="ij")
    band = (0.5 + 0.3 * np.sin(4.0 * yy) * np.cos(4.0 * xx)).astype(np.float32)
    cube = np.repeat(band[None, :, :], 4, axis=0)

    model = _SpatialSmoothingModel(bands=4).eval()
    with torch.no_grad():
        full_out = model(torch.from_numpy(cube[None, ...])).numpy()[0, 0]

    engine = TiledInferenceEngine(
        model,
        device="cpu",
        tiling_config=TilingConfig(tile_size=32, overlap=8),
        max_batch_size=4,
    )
    tiled_out = engine.run(cube, clip_range=None).prediction[0]

    # Verify no seam discontinuity along tile boundaries (max diff & gradient smoothness)
    interior_diff = float(np.max(np.abs(tiled_out[4:-4, 4:-4] - full_out[4:-4, 4:-4])))
    assert interior_diff < 5e-3
    # Seam gradient across tile boundary row=24 should closely match full inference
    seam_jump = float(np.max(np.abs(np.diff(tiled_out[22:27, 8:-8], axis=0) - np.diff(full_out[22:27, 8:-8], axis=0))))
    assert seam_jump < 2e-3


def test_border_handling_and_non_square_scene() -> None:
    """Verify exact output shape and finite values on a non-square 53x97 scene."""
    cube = np.random.RandomState(9).rand(6, 53, 97).astype(np.float32)
    model = _PointwiseSpectralModel(bands=6).eval()

    engine = TiledInferenceEngine(
        model,
        device="cpu",
        tiling_config=TilingConfig(tile_size=32, overlap=8),
    )
    res = engine.run(cube)
    assert res.prediction.shape == (1, 53, 97)
    assert np.all(np.isfinite(res.prediction))


def test_single_tile_scene() -> None:
    """Verify scenes smaller than tile_size execute as a single padded tile."""
    cube = np.random.RandomState(11).rand(4, 20, 25).astype(np.float32)
    model = _PointwiseSpectralModel(bands=4).eval()

    engine = TiledInferenceEngine(
        model,
        device="cpu",
        tiling_config=TilingConfig(tile_size=32, overlap=8),
    )
    res = engine.run(cube)
    assert res.tile_count == 1
    assert res.prediction.shape == (1, 20, 25)


@pytest.mark.slow
def test_2048x2048_synthetic_scene_memmap() -> None:
    """Verify 2048x2048 synthetic scene runs end-to-end with memmap stitcher."""
    cube = np.full((2, 2048, 2048), 0.25, dtype=np.float32)
    model = _PointwiseSpectralModel(bands=2).eval()

    engine = TiledInferenceEngine(
        model,
        device="cpu",
        tiling_config=TilingConfig(tile_size=512, overlap=64),
        max_batch_size=4,
        use_memmap=True,
    )
    res = engine.run(cube)
    assert res.prediction.shape == (1, 2048, 2048)
    expected = float(torch.sigmoid(torch.tensor(0.25)).item())
    assert np.allclose(res.prediction, expected, atol=1e-4)


def test_randomized_tile_grid_full_pixel_coverage() -> None:
    """Property-style test across varied shapes, tile sizes, and overlaps."""
    rng = np.random.RandomState(2026)
    for _ in range(30):
        rows = int(rng.randint(1, 160))
        cols = int(rng.randint(1, 160))
        tile_size = int(rng.randint(16, 65))
        overlap = int(rng.randint(0, tile_size))
        grid = generate_tile_grid(rows, cols, tile_size=tile_size, overlap=overlap)
        stitcher = TileStitcher(rows=rows, cols=cols, channels=1, tile_size=tile_size)

        for spec in grid.tiles:
            stitcher.add_tile(spec, np.ones((1, tile_size, tile_size), dtype=np.float32))

        assert stitcher.coverage_mask().all()
        out = stitcher.finalize()
        assert np.allclose(out, 1.0, atol=1e-5)


def test_hypothesis_tile_grid_full_pixel_coverage() -> None:
    """Hypothesis property test: every pixel in (rows, cols) is covered with positive weight."""
    hypothesis = pytest.importorskip("hypothesis")
    st = pytest.importorskip("hypothesis.strategies")

    @hypothesis.given(
        rows=st.integers(min_value=1, max_value=160),
        cols=st.integers(min_value=1, max_value=160),
        tile_size=st.integers(min_value=16, max_value=64),
        overlap_ratio=st.floats(min_value=0.0, max_value=0.5),
    )
    @hypothesis.settings(max_examples=40, deadline=None)
    def _prop(rows: int, cols: int, tile_size: int, overlap_ratio: float) -> None:
        overlap = min(tile_size - 1, int(tile_size * overlap_ratio))
        grid = generate_tile_grid(rows, cols, tile_size=tile_size, overlap=overlap)
        stitcher = TileStitcher(rows=rows, cols=cols, channels=1, tile_size=tile_size)
        for spec in grid.tiles:
            stitcher.add_tile(spec, np.ones((1, tile_size, tile_size), dtype=np.float32))
        assert stitcher.coverage_mask().all()
        assert np.allclose(stitcher.finalize(), 1.0, atol=1e-5)

    _prop()
