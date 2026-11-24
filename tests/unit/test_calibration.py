"""Unit tests for calibration and uncertainty quantification."""

import numpy as np
import pytest
import torch
import torch.nn as nn

from terraspectra.training.calibration import (
    MCDropoutEstimator,
    TemperatureScaler,
    compute_calibration_errors,
    compute_reliability_diagram,
    find_optimal_confidence_threshold,
    generate_spatial_uncertainty_raster,
)


def test_temperature_scaler() -> None:
    scaler = TemperatureScaler(init_temperature=1.5)
    logits = torch.tensor([[2.0, 1.0, 0.1], [0.5, 3.0, 0.2]], dtype=torch.float32)
    targets = torch.tensor([0, 1], dtype=torch.long)

    # Initial scaling
    scaled = scaler(logits)
    assert scaled.shape == logits.shape

    # Optimize temperature
    learned_t = scaler.fit(logits, targets, max_iter=20)
    assert learned_t > 0.0
    cal_probs = scaler.calibrate_probabilities(logits)
    assert cal_probs.shape == (2, 3)
    assert torch.allclose(cal_probs.sum(dim=-1), torch.ones(2))


def test_reliability_diagram_and_ece() -> None:
    # 100 well-calibrated synthetic predictions
    rng = np.random.RandomState(42)
    confidences = rng.uniform(0.5, 0.95, size=100)
    # Target matches prediction with probability equal to confidence
    targets = (rng.uniform(0, 1, size=100) <= confidences).astype(int)

    probs = np.stack([1.0 - confidences, confidences], axis=1)

    diag = compute_reliability_diagram(probs, targets, num_bins=10)
    assert len(diag["bin_centers"]) == 10
    assert len(diag["bin_accuracies"]) == 10
    assert sum(diag["bin_counts"]) == 100

    ece, mce = compute_calibration_errors(probs, targets, num_bins=10)
    assert 0.0 <= ece <= 0.25
    assert 0.0 <= mce <= 1.0


def test_mc_dropout_inference() -> None:
    class DummyModel(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.linear = nn.Linear(10, 3)
            self.dropout = nn.Dropout(p=0.5)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.linear(self.dropout(x))

    model = DummyModel()
    estimator = MCDropoutEstimator(model, num_samples=15)
    x = torch.randn(4, 10)

    res = estimator.predict(x)
    assert "mean_probs" in res
    assert "epistemic_variance" in res
    assert "predictive_entropy" in res
    assert "mutual_information" in res

    assert res["mean_probs"].shape == (4, 3)
    assert res["epistemic_variance"].shape == (4, 3)
    assert res["predictive_entropy"].shape == (4,)
    assert (res["predictive_entropy"] >= 0.0).all()


def test_spatial_uncertainty_raster_and_confidence_thresholds() -> None:
    entropy = np.array([0.1, 0.5, 0.8, 0.2])
    raster = generate_spatial_uncertainty_raster(entropy, height=2, width=2)
    assert raster.shape == (2, 2)
    assert raster.min() == 0.0
    assert raster.max() == 1.0

    # Selective classification threshold
    probs = np.array([
        [0.98, 0.01, 0.01],
        [0.95, 0.03, 0.02],
        [0.60, 0.25, 0.15],
        [0.55, 0.35, 0.10],
    ])
    targets = np.array([0, 0, 1, 2])
    thresh_info = find_optimal_confidence_threshold(probs, targets, target_precision=0.90)
    assert thresh_info["confidence_threshold"] >= 0.60
    assert thresh_info["achieved_precision"] >= 0.90
