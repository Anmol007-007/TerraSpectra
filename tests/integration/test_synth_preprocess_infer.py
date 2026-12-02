"""End-to-end integration test: synthetic cube -> preprocessing -> model inference -> risk zones."""

from __future__ import annotations

import numpy as np
import pytest
import torch

from terraspectra.data.preprocess.pipeline import PreprocessingPipeline
from terraspectra.geo.transforms import FARM_BOUNDS_WGS84
from terraspectra.inference.zones import extract_risk_zones
from terraspectra.models.cnn3d import CNN3DClassifier
from terraspectra.synth.cube import compose_cube


@pytest.mark.integration
@pytest.mark.slow
def test_synth_to_preprocess_to_infer_pipeline(
    tiny_cube: tuple[np.ndarray, np.ndarray, np.ndarray],
) -> None:
    """Verify full offline pipeline from synthetic cube through PCA preprocessing and inference."""
    cube, labels, wavelengths = tiny_cube
    assert cube.shape == (224, 16, 16)
    assert labels.shape == (16, 16)

    pipeline = PreprocessingPipeline(pca_components=32)
    preprocessed = pipeline.process_cube(cube, wavelengths, scene_id="tiny_integration")
    pca_cube = preprocessed.pca_cube
    assert pca_cube.shape == (32, 16, 16)
    assert np.isfinite(pca_cube).all()

    # Extract 11x11 patches around center pixels and run CNN3DClassifier forward pass
    patch = torch.from_numpy(pca_cube[:, 2:13, 2:13]).unsqueeze(0).unsqueeze(0).float()
    assert patch.shape == (1, 1, 32, 11, 11)

    torch.manual_seed(42)
    model = CNN3DClassifier(in_channels=1, num_classes=3)
    model.eval()
    with torch.no_grad():
        out = model(patch)
        logits = out["logits"] if isinstance(out, dict) else out
        probs = torch.softmax(logits, dim=-1)
    assert probs.shape == (1, 3)
    assert float(probs.sum()) == pytest.approx(1.0, abs=1e-4)

    # Verify zone extraction on a synthetic 67x67 risk surface derived from severity_mask
    big_scene = compose_cube(rows=67, cols=67, n_bands=224, day_in_progression=21.0, seed=42)
    assert big_scene.cube.shape == (224, 67, 67)
    risk_surface = np.where(big_scene.severity_mask > 0.05, 0.9, 0.1).astype(np.float32)
    zones = extract_risk_zones(
        risk_map=risk_surface,
        bounds=FARM_BOUNDS_WGS84,
        grid_shape=(67, 67),
        threshold=0.6,
        min_pixels=1,
    )
    assert len(zones) >= 1


@pytest.mark.unit
def test_golden_tiny_cube_determinism() -> None:
    """Golden-file determinism test: identical seed produces identical synthetic cube stats."""
    scene_a = compose_cube(rows=16, cols=16, n_bands=224, seed=42)
    scene_b = compose_cube(rows=16, cols=16, n_bands=224, seed=42)
    np.testing.assert_array_equal(scene_a.state_mask, scene_b.state_mask)
    np.testing.assert_allclose(scene_a.cube, scene_b.cube, rtol=1e-6, atol=1e-6)
    assert float(np.mean(scene_a.cube)) == pytest.approx(float(np.mean(scene_b.cube)), abs=1e-7)
