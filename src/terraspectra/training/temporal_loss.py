"""Temporal losses and evaluation metrics for multi-horizon blight forecasting.

Provides:
- OrdinalForecastLoss: Enforces cumulative horizon consistency (7d risk <= 14d risk <= 21d risk).
- DiscreteHazardSurvivalLoss: Discrete-time survival analysis loss modeling conditional hazard.
- LeadTimeMetric: Evaluates pre-symptomatic warning lead time and prediction accuracy.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch import Tensor


class OrdinalForecastLoss(nn.Module):
    """Ordinal multi-horizon forecast loss with monotonicity constraint.

    For horizons [7, 14, 21] days:
    If symptoms will occur within 7 days, they inherently occur within 14 and 21 days.
    Therefore, risk probabilities should satisfy monotonicity:
    P(risk <= 7d) <= P(risk <= 14d) <= P(risk <= 21d).

    Loss combines:
    1. Binary Cross-Entropy per horizon: L_bce
    2. Monotonicity violation penalty: L_mono = ReLU(P_7 - P_14) + ReLU(P_14 - P_21)
    """

    def __init__(
        self,
        horizon_weights: Sequence[float] | None = None,
        monotonicity_weight: float = 1.0,
    ) -> None:
        super().__init__()
        self.horizon_weights = horizon_weights
        self.monotonicity_weight = monotonicity_weight

    def forward(self, horizon_logits: Tensor, targets: Tensor) -> Tensor:
        """Compute ordinal loss.

        Args:
            horizon_logits: Logits of shape [B, n_horizons].
            targets: Binary multi-horizon targets of shape [B, n_horizons] in {0, 1}.

        Returns:
            Scalar loss tensor.
        """
        targets = targets.float()
        bce = F.binary_cross_entropy_with_logits(
            horizon_logits,
            targets,
            reduction="none",
        )

        if self.horizon_weights is not None:
            weights = torch.as_tensor(
                self.horizon_weights,
                dtype=horizon_logits.dtype,
                device=horizon_logits.device,
            )
            bce = bce * weights

        loss_bce = bce.mean()

        # Monotonicity penalty on sigmoid probabilities
        if self.monotonicity_weight > 0.0 and horizon_logits.shape[1] > 1:
            probs = torch.sigmoid(horizon_logits)
            # P_h should be <= P_{h+1}
            diff = probs[:, :-1] - probs[:, 1:]  # positive if monotonicity is violated
            penalty = torch.relu(diff).mean()
            return loss_bce + self.monotonicity_weight * penalty

        return loss_bce


class DiscreteHazardSurvivalLoss(nn.Module):
    """Discrete-time survival analysis loss for blight symptom onset.

    Divides timeline into discrete horizon intervals:
    - Interval 0: [0, 7] days
    - Interval 1: [8, 14] days
    - Interval 2: [15, 21] days
    - Censored (>21 days or healthy)

    Predicts conditional hazard h_j = P(onset in interval j | survived to interval j).
    """

    def __init__(self, eps: float = 1e-6) -> None:
        super().__init__()
        self.eps = eps

    def forward(self, hazard_logits: Tensor, event_intervals: Tensor) -> Tensor:
        """Compute negative log-likelihood under discrete hazard model.

        Args:
            hazard_logits: [B, J] conditional hazard logits for each interval.
            event_intervals: [B] integer tensor indicating the interval index where
                symptoms occurred (0 <= j < J), or -1 if censored (healthy / survived > 21d).

        Returns:
            Scalar survival loss.
        """
        hazards = torch.sigmoid(hazard_logits)  # [B, J]
        survivals = 1.0 - hazards + self.eps  # P(surviving interval j)

        log_hazards = torch.log(hazards + self.eps)
        log_survivals = torch.log(survivals)

        b, j_total = hazard_logits.shape
        loss = torch.tensor(0.0, device=hazard_logits.device)

        for i in range(b):
            event_j = int(event_intervals[i].item())
            if event_j >= 0 and event_j < j_total:
                # Survived until interval event_j, then failed in interval event_j
                # Log-likelihood = sum_{k=0}^{event_j - 1} log(S_k) + log(h_{event_j})
                surv_term = log_survivals[i, :event_j].sum() if event_j > 0 else 0.0
                hazard_term = log_hazards[i, event_j]
                loss = loss - (surv_term + hazard_term)
            else:
                # Right-censored: survived all intervals without symptoms
                loss = loss - log_survivals[i, :].sum()

        return loss / max(1, b)


class LeadTimeMetric:
    """Evaluates the timeliness and precision of pre-symptomatic blight forecasts.

    Calculates:
    - Mean lead time (days) for true pre-symptomatic alerts (target: 21 days).
    - Horizon accuracies at 7, 14, 21 days.
    - Mean Absolute Error (MAE) of days-to-symptoms on diseased/stressed crops.
    """

    def __init__(self, risk_threshold: float = 0.5) -> None:
        self.risk_threshold = risk_threshold
        self.reset()

    def reset(self) -> None:
        """Reset internal accumulator buffers."""
        self.true_lead_days: list[float] = []
        self.pred_lead_days: list[float] = []
        self.mae_errors: list[float] = []
        self.horizon_correct: list[np.ndarray] = []

    def update(
        self,
        pred_days: Tensor,
        pred_horizon_probs: Tensor,
        true_days: Tensor,
        true_horizon_labels: Tensor,
    ) -> None:
        """Update metrics with a batch of predictions.

        Args:
            pred_days: Predicted days to symptoms [B, 1] or [B].
            pred_horizon_probs: Predicted horizon probabilities [B, n_horizons].
            true_days: Ground truth days to symptoms [B, 1] or [B].
            true_horizon_labels: Ground truth binary horizon labels [B, n_horizons].
        """
        p_days = pred_days.detach().cpu().squeeze().numpy()
        t_days = true_days.detach().cpu().squeeze().numpy()
        p_probs = np.atleast_2d(pred_horizon_probs.detach().cpu().numpy())
        t_labels = np.atleast_2d(true_horizon_labels.detach().cpu().numpy())

        p_days = np.atleast_1d(p_days)
        t_days = np.atleast_1d(t_days)

        for i in range(len(p_days)):
            # Only evaluate lead time error on pre-symptomatic samples (e.g. 0 < true_days <= 21)
            if 0.0 < t_days[i] <= 21.0:
                self.true_lead_days.append(float(t_days[i]))
                self.pred_lead_days.append(float(p_days[i]))
                self.mae_errors.append(abs(float(p_days[i]) - float(t_days[i])))

        # Horizon classification accuracy
        preds_bin = (p_probs >= self.risk_threshold).astype(int)
        correct = (preds_bin == t_labels.astype(int)).astype(float)
        self.horizon_correct.append(correct)

    def compute(self) -> dict[str, float]:
        """Compute aggregated metrics.

        Returns:
            Dictionary with mean_lead_time_days, lead_time_mae, and per-horizon accuracies.
        """
        import numpy as np

        metrics: dict[str, float] = {}

        if self.true_lead_days:
            metrics["mean_true_lead_days"] = float(np.mean(self.true_lead_days))
            metrics["mean_pred_lead_days"] = float(np.mean(self.pred_lead_days))
            metrics["lead_time_mae"] = float(np.mean(self.mae_errors))
        else:
            metrics["mean_true_lead_days"] = 0.0
            metrics["mean_pred_lead_days"] = 0.0
            metrics["lead_time_mae"] = 0.0

        if self.horizon_correct:
            all_correct = np.concatenate(self.horizon_correct, axis=0)
            accs = np.mean(all_correct, axis=0)
            if len(accs) >= 1:
                metrics["acc_horizon_7d"] = float(accs[0])
            if len(accs) >= 2:
                metrics["acc_horizon_14d"] = float(accs[1])
            if len(accs) >= 3:
                metrics["acc_horizon_21d"] = float(accs[2])
            metrics["mean_horizon_acc"] = float(np.mean(accs))
        else:
            metrics["mean_horizon_acc"] = 0.0

        return metrics
