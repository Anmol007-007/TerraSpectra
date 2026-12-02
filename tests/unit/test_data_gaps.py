"""Unit tests filling coverage gaps in terraspectra.data (catalog, splits, windows, augment)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from terraspectra.core.schemas import GeoBounds, SceneMetadata
from terraspectra.data.augment import BandDropout, GaussianNoise, SpectralJitter
from terraspectra.data.catalog import SceneCatalog
from terraspectra.data.patches import PatchSpec
from terraspectra.data.splits import spatial_block_split
from terraspectra.data.windows import iter_blocks

pytestmark = pytest.mark.unit


def test_scene_catalog_crud_and_persistence(tmp_path: Path) -> None:
    """Verify SceneCatalog add, get, list, save, and load round-trip."""
    catalog_path = tmp_path / "catalog" / "scenes.json"
    cat = SceneCatalog()
    meta = SceneMetadata(
        scene_id="farm_test_01",
        path=str(tmp_path / "farm_test_01.tif"),
        format="GeoTIFF",
        bands=224,
        rows=32,
        cols=32,
        crs="EPSG:4326",
        bounds=GeoBounds(west=77.09, south=28.61, east=77.11, north=28.63),
        gsd_m=30.0,
        acquired_date="2026-06-01",
        sensor="Hyperion-Synth",
        size_mb=0.5,
    )
    cat.add(meta)
    assert cat.get("farm_test_01") is not None
    assert len(cat.list_scenes()) == 1

    cat.save(catalog_path)
    reloaded = SceneCatalog.load(catalog_path)
    assert reloaded.get("farm_test_01") is not None
    assert len(reloaded.list_scenes()) == 1


def test_iter_blocks_covers_full_raster() -> None:
    """Verify iter_blocks partitions the full raster exactly once."""
    windows = list(iter_blocks(rows=35, cols=40, block_h=16, block_w=16))
    assert len(windows) == 9  # 3 rows x 3 cols of blocks
    covered = np.zeros((35, 40), dtype=int)
    for w in windows:
        covered[w.slice_2d] += 1
    assert np.all(covered == 1)


def test_spatial_block_split_disjoint_sets() -> None:
    """Verify spatial_block_split produces mutually disjoint train/val/test sets."""
    specs = [
        PatchSpec(
            center_r=r,
            center_c=c,
            patch_size=11,
            state_label=0,
            severity=0.0,
            days_to_symptoms=21.0,
            scene_id="s1",
        )
        for r in range(8, 56, 4)
        for c in range(8, 56, 4)
    ]
    train_idx, val_idx, test_idx = spatial_block_split(
        patch_specs=specs,
        grid_rows=64,
        grid_cols=64,
        block_size=16,
        seed=42,
    )
    train_set = set(train_idx)
    val_set = set(val_idx)
    test_set = set(test_idx)
    assert len(train_set) + len(val_set) + len(test_set) <= len(specs)
    assert train_set.isdisjoint(val_set)
    assert train_set.isdisjoint(test_set)
    assert val_set.isdisjoint(test_set)


def test_spectral_augmenters_preserve_shape() -> None:
    """Verify SpectralJitter, GaussianNoise, and BandDropout preserve shape and finiteness."""
    patch = np.random.rand(1, 32, 11, 11).astype(np.float32)
    for aug in (SpectralJitter(), GaussianNoise(sigma=0.01), BandDropout(p=0.1)):
        out = aug(patch)
        assert out.shape == patch.shape
        assert np.isfinite(out).all()
