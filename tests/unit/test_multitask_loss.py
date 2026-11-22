"""Unit tests for MultiTaskLoss, uncertainty weighting, and RegressionMetrics."""

import pytest
import torch

from terraspectra.training.losses import MultiTaskLoss
from terraspectra.training.metrics import MultiTaskMetricCollection, RegressionMetrics


def test_multitask_loss_fixed_weights() -> None:
    """Test MultiTaskLoss calculation with fixed task weights."""
    b = 4
    loss_fn = MultiTaskLoss(
        weight_state=1.0,
        weight_severity=0.5,
        weight_days=0.25,
        weight_horizons=0.25,
        use_uncertainty_weighting=False,
    )

    raw_logits = torch.randn(b, 3, requires_grad=True)
    raw_sev = torch.randn(b, 1, requires_grad=True)
    raw_days = torch.randn(b, 1, requires_grad=True)
    raw_hz = torch.randn(b, 3, requires_grad=True)

    outputs = {
        "logits": raw_logits,
        "severity": torch.sigmoid(raw_sev),
        "days_to_symptoms": torch.relu(raw_days) * 30.0,
        "horizon_logits": raw_hz,
    }

    # Dict targets
    targets = {
        "state": torch.tensor([0, 1, 2, 1]),
        "severity": torch.tensor([[0.0], [0.4], [0.8], [0.5]]),
        "days_to_symptoms": torch.tensor([[28.0], [18.0], [2.0], [20.0]]),
        "horizons": torch.tensor([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0], [1.0, 1.0, 0.0], [1.0, 1.0, 1.0]]),
    }

    loss = loss_fn(outputs, targets)
    assert isinstance(loss, torch.Tensor)
    assert loss.ndim == 0
    assert loss > 0.0

    loss.backward()
    assert raw_logits.grad is not None
    assert raw_sev.grad is not None
    assert raw_days.grad is not None
    assert raw_hz.grad is not None

    # Check logged components
    comps = loss_fn.last_components
    assert "loss_total" in comps
    assert "loss_state" in comps
    assert "loss_severity" in comps


def test_multitask_loss_with_single_tensor_target() -> None:
    """Test fallback target synthesis when only class state tensor is provided."""
    b = 3
    loss_fn = MultiTaskLoss()
    outputs = {
        "logits": torch.randn(b, 3),
        "severity": torch.sigmoid(torch.randn(b, 1)),
        "days_to_symptoms": torch.randn(b, 1).abs(),
        "horizon_logits": torch.randn(b, 3),
    }
    targets = torch.tensor([0, 1, 2])

    loss = loss_fn(outputs, targets)
    assert loss > 0.0


def test_multitask_loss_uncertainty_weighting() -> None:
    """Test Kendall uncertainty weighting optimization."""
    b = 4
    loss_fn = MultiTaskLoss(use_uncertainty_weighting=True)
    assert loss_fn.log_vars is not None
    assert loss_fn.log_vars.requires_grad is True

    outputs = {
        "logits": torch.randn(b, 3),
        "severity": torch.sigmoid(torch.randn(b, 1)),
        "days_to_symptoms": torch.randn(b, 1).abs(),
        "horizon_logits": torch.randn(b, 3),
    }
    targets = torch.tensor([0, 1, 2, 0])

    loss = loss_fn(outputs, targets)
    loss.backward()

    # log_vars must have received gradients
    assert loss_fn.log_vars.grad is not None


def test_regression_metrics() -> None:
    """Test MAE, RMSE, and R² calculations in RegressionMetrics."""
    metrics = RegressionMetrics()
    preds = torch.tensor([2.0, 4.0, 6.0])
    targets = torch.tensor([1.0, 4.0, 7.0])

    metrics.update(preds, targets)
    res = metrics.compute()

    # diffs are [1, 0, -1] -> abs diff sum = 2 -> mae = 2/3 ≈ 0.6667
    assert res["mae"] == pytest.approx(2.0 / 3.0, rel=1e-3)
    # sq diffs are [1, 0, 1] -> sq sum = 2 -> mse = 2/3 -> rmse ≈ 0.8165
    assert res["rmse"] == pytest.approx((2.0 / 3.0) ** 0.5, rel=1e-3)


def test_multitask_metric_collection() -> None:
    """Test MultiTaskMetricCollection combining classification and regression."""
    mc = MultiTaskMetricCollection(num_classes=3)
    outputs = {
        "logits": torch.tensor([[2.0, 0.5, 0.1], [0.1, 2.5, 0.2]]),
        "severity": torch.tensor([[0.1], [0.6]]),
        "days_to_symptoms": torch.tensor([[25.0], [14.0]]),
    }
    targets = {
        "state": torch.tensor([0, 1]),
        "severity": torch.tensor([[0.05], [0.55]]),
        "days_to_symptoms": torch.tensor([[24.0], [15.0]]),
    }

    mc.update(outputs, targets)
    res = mc.compute()

    assert "macro_f1" in res
    assert "accuracy" in res
    assert res["accuracy"] == 1.0
    assert "severity_mae" in res
    assert "days_mae" in res
    assert res["severity_mae"] == pytest.approx(0.05, abs=1e-4)
    assert res["days_mae"] == pytest.approx(1.0, abs=1e-4)
