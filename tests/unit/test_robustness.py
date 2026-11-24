"""Unit tests for model robustness and perturbation harness."""

import numpy as np
import pytest
import torch
import torch.nn as nn

from terraspectra.training.robustness import (
    apply_band_dropout,
    apply_cloud_haze,
    apply_distribution_shift,
    apply_gaussian_noise,
    apply_water_vapor_dropout,
    generate_robustness_report,
    run_robustness_suite,
)


def test_perturbation_transforms() -> None:
    # Synthetic cube [32, 11, 11]
    cube = np.full((32, 11, 11), 0.5, dtype=np.float32)

    # 1. Noise
    noisy = apply_gaussian_noise(cube, sigma=0.05)
    assert noisy.shape == cube.shape
    assert not np.allclose(noisy, cube)
    assert 0.0 <= noisy.min() and noisy.max() <= 1.0

    # 2. Band dropout
    dropped = apply_band_dropout(cube, drop_fraction=0.25)
    zero_bands = np.all(dropped == 0.0, axis=(1, 2))
    assert np.sum(zero_bands) == 8  # 32 * 0.25 = 8

    # 3. Water vapor drop
    wv = apply_water_vapor_dropout(cube)
    assert wv.shape == cube.shape

    # 4. Cloud haze
    hazy = apply_cloud_haze(cube, haze_intensity=0.20)
    assert hazy.shape == cube.shape
    assert 0.0 <= hazy.min() and hazy.max() <= 1.0

    # 5. Distribution shift
    shifted = apply_distribution_shift(cube)
    assert shifted.shape == cube.shape


def test_run_robustness_suite() -> None:
    class MockClassifier(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.linear = nn.Linear(32, 3)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            # Global average pool [B, 1, 32, 11, 11] -> [B, 32]
            pooled = x.squeeze(1).mean(dim=(-1, -2))
            return self.linear(pooled)

    model = MockClassifier()
    patches = torch.rand(16, 1, 32, 11, 11, dtype=torch.float32)
    targets = torch.tensor([0, 1, 2, 0, 1, 2, 0, 1, 2, 0, 1, 2, 0, 1, 2, 0], dtype=torch.long)

    suite = run_robustness_suite(model, patches, targets)
    assert "clean_baseline" in suite
    assert "robustness_index_score" in suite
    assert len(suite["perturbations"]) >= 10
    assert suite["robustness_index_score"] >= 0.0

    report_md = generate_robustness_report(suite)
    assert "Stress Test Results" in report_md
    assert "Clean Baseline F1" in report_md
