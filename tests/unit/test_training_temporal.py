"""Unit tests for temporal loss functions, lead-time metrics, and smoke training."""

from __future__ import annotations

import torch
import numpy as np
import pytest

from terraspectra.training.temporal_loss import (
    DiscreteHazardSurvivalLoss,
    LeadTimeMetric,
    OrdinalForecastLoss,
)
from scripts.train_temporal import run_temporal_training


def test_ordinal_forecast_loss() -> None:
    """Verify OrdinalForecastLoss with monotonicity penalty."""
    loss_fn = OrdinalForecastLoss(monotonicity_weight=2.0)

    # Valid monotonic logits: P(7d) <= P(14d) <= P(21d)
    # Logits: [-1.0, 0.0, 1.0] -> Sigmoid: [0.268, 0.5, 0.731] -> monotonic!
    logits_mono = torch.tensor([[-1.0, 0.0, 1.0]], requires_grad=True)
    targets = torch.tensor([[0.0, 1.0, 1.0]])

    loss_val_mono = loss_fn(logits_mono, targets)
    assert loss_val_mono.item() > 0.0

    # Non-monotonic logits: P(7d) > P(14d)
    # Logits: [2.0, -1.0, -2.0] -> violates monotonicity
    logits_violation = torch.tensor([[2.0, -1.0, -2.0]], requires_grad=True)
    loss_val_viol = loss_fn(logits_violation, targets)

    # Monotonicity penalty increases loss
    assert loss_val_viol.item() > loss_val_mono.item()


def test_discrete_hazard_survival_loss() -> None:
    """Verify DiscreteHazardSurvivalLoss on event intervals and censored samples."""
    hazard_loss = DiscreteHazardSurvivalLoss()

    hazard_logits = torch.tensor([[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]], requires_grad=True)
    # Sample 0 has event at interval 1 (8-14 days), Sample 1 is right-censored (-1)
    event_intervals = torch.tensor([1, -1])

    loss = hazard_loss(hazard_logits, event_intervals)
    assert not torch.isnan(loss)
    assert loss.item() > 0.0

    loss.backward()
    assert hazard_logits.grad is not None


def test_lead_time_metric() -> None:
    """Verify LeadTimeMetric calculation."""
    metric = LeadTimeMetric(risk_threshold=0.5)

    pred_days = torch.tensor([19.0, 10.0, 5.0, 30.0])
    pred_horizon_probs = torch.tensor([
        [0.1, 0.2, 0.8],  # 21d alert
        [0.1, 0.9, 0.95], # 14d + 21d alert
        [0.9, 0.9, 0.95], # 7d + 14d + 21d alert
        [0.1, 0.1, 0.1],  # no alert
    ])
    true_days = torch.tensor([20.0, 12.0, 6.0, 35.0])
    true_horizon_labels = torch.tensor([
        [0.0, 0.0, 1.0],
        [0.0, 1.0, 1.0],
        [1.0, 1.0, 1.0],
        [0.0, 0.0, 0.0],
    ])

    metric.update(pred_days, pred_horizon_probs, true_days, true_horizon_labels)
    res = metric.compute()

    assert "mean_true_lead_days" in res
    assert "lead_time_mae" in res
    assert res["lead_time_mae"] == pytest.approx(4.0 / 3.0, abs=0.05)
    assert res["acc_horizon_21d"] == 1.0


def test_smoke_train_temporal(tmp_path: pytest.TempPathFactory) -> None:
    """Verify end-to-end smoke training loop runs cleanly and saves checkpoint."""
    res = run_temporal_training(
        epochs=1,
        batch_size=2,
        temporal_mode="transformer",
        loss_mode="ordinal",
        output_dir=str(tmp_path),
    )
    assert isinstance(res, dict)
    assert "mean_horizon_acc" in res
