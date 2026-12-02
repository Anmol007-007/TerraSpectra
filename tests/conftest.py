"""Shared pytest fixtures for TerraSpectra unit, integration, and API tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from terraspectra.api.main import create_app
from terraspectra.core.schemas import GeoBounds, SceneMetadata
from terraspectra.synth.cube import compose_cube
from terraspectra.synth.wavelengths import make_wavelengths


@pytest.fixture(scope="session")
def tiny_wavelengths() -> np.ndarray:
    """Return canonical 224-band synthetic Hyperion wavelength grid."""
    return make_wavelengths(224)


@pytest.fixture(scope="session")
def tiny_cube(tiny_wavelengths: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return a deterministic tiny synthetic hyperspectral cube (224, 16, 16)."""
    scene = compose_cube(
        rows=16,
        cols=16,
        n_bands=len(tiny_wavelengths),
        seed=42,
    )
    return scene.cube, scene.state_mask, scene.wavelengths_nm


@pytest.fixture
def sample_scene_metadata(tmp_path: Path) -> SceneMetadata:
    """Return a sample SceneMetadata pointing to a temporary path."""
    return SceneMetadata(
        scene_id="farm_fixture",
        path=str(tmp_path / "farm_fixture.tif"),
        format="GeoTIFF",
        bands=224,
        rows=67,
        cols=67,
        crs="EPSG:4326",
        bounds=GeoBounds(west=77.09, south=28.61, east=77.1105, north=28.6285),
        gsd_m=30.0,
        acquired_date="2026-06-01",
        sensor="Hyperion-Synth",
        size_mb=1.2,
    )


@pytest.fixture
def api_client() -> Iterator[TestClient]:
    """Yield a FastAPI TestClient with lifespan startup/shutdown."""
    app = create_app()
    with TestClient(app) as client:
        yield client
