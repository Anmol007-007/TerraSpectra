"""Loss functions for hyperspectral crop disease classification and multi-task learning.

Implements Weighted Cross-Entropy, Multiclass Focal Loss, Multiclass Dice Loss,
inverse frequency class weight computation, and MultiTaskLoss with optional Kendall
uncertainty weighting.
"""

from __future__ import annotations

from typing import Any, Optional, Sequence, Union

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch import Tensor


def compute_class_weights(
    counts: Union[Sequence[int], np.ndarray, Tensor],
    normalize: bool = True,
    device: Optional[torch.device] = None,
) -> Tensor:
    """Compute balanced class weights inversely proportional to class frequencies.

    Formula: W_c = N_total / (N_classes * N_c)

    Args:
        counts: Number of samples in each class.
        normalize: Whether to normalize weights so their mean is 1.0.
        device: Target torch device.

    Returns:
        1D Tensor of class weights of shape [num_classes].
    """
    if isinstance(counts, Tensor):
        counts_arr = counts.cpu().numpy().astype(np.float64)
    else:
        counts_arr = np.array(counts, dtype=np.float64)

    total_samples = np.sum(counts_arr)
    num_classes = len(counts_arr)

    # Avoid zero division
    counts_clipped = np.maximum(counts_arr, 1.0)
    weights = total_samples / (num_classes * counts_clipped)

    if normalize:
        weights = weights / np.mean(weights)

    out = torch.from_numpy(weights).to(dtype=torch.float32)
    if device is not None:
        out = out.to(device)
    return out


class WeightedCrossEntropyLoss(nn.Module):
    """Cross-entropy loss with explicit class weight balancing and label smoothing."""

    def __init__(
        self,
        weight: Optional[Tensor] = None,
        label_smoothing: float = 0.05,
    ) -> None:
        super().__init__()
        self.loss_fn = nn.CrossEntropyLoss(weight=weight, label_smoothing=label_smoothing)

    def forward(self, logits: Tensor, targets: Tensor) -> Tensor:
        return self.loss_fn(logits, targets)


class FocalLoss(nn.Module):
    """Multiclass Focal Loss addressing extreme foreground-background class imbalance.

    FL(p_t) = -alpha_t * (1 - p_t)^gamma * log(p_t)
    """

    def __init__(
        self,
        alpha: Optional[Tensor] = None,
        gamma: float = 2.0,
        reduction: str = "mean",
        label_smoothing: float = 0.0,
    ) -> None:
        super().__init__()
        self.alpha = alpha
        self.gamma = gamma
        self.reduction = reduction
        self.label_smoothing = label_smoothing

    def forward(self, logits: Tensor, targets: Tensor) -> Tensor:
        """Forward pass.

        Args:
            logits: Unnormalized network predictions [B, num_classes].
            targets: Integer class labels [B].
        """
        ce_loss = F.cross_entropy(
            logits, targets, reduction="none", label_smoothing=self.label_smoothing
        )  # [B]
        pt = torch.exp(-ce_loss)  # p_t
        focal_weight = (1.0 - pt) ** self.gamma

        if self.alpha is not None:
            alpha = self.alpha.to(logits.device)
            at = alpha[targets]
            focal_loss = at * focal_weight * ce_loss
        else:
            focal_loss = focal_weight * ce_loss

        if self.reduction == "mean":
            return focal_loss.mean()
        if self.reduction == "sum":
            return focal_loss.sum()
        return focal_loss


class DiceLoss(nn.Module):
    """Multiclass soft Dice loss for patch classification / region overlap."""

    def __init__(self, smooth: float = 1e-5, reduction: str = "mean") -> None:
        super().__init__()
        self.smooth = smooth
        self.reduction = reduction

    def forward(self, logits: Tensor, targets: Tensor) -> Tensor:
        """Forward pass.

        Args:
            logits: [B, num_classes] predictions.
            targets: [B] integer class targets.
        """
        num_classes = logits.shape[1]
        probs = F.softmax(logits, dim=1)
        targets_one_hot = F.one_hot(targets, num_classes=num_classes).float()

        dims = (0,)  # reduce over batch
        intersection = torch.sum(probs * targets_one_hot, dim=dims)
        cardinality = torch.sum(probs + targets_one_hot, dim=dims)

        dice_score = (2.0 * intersection + self.smooth) / (cardinality + self.smooth)
        dice_loss = 1.0 - dice_score

        if self.reduction == "mean":
            return dice_loss.mean()
        return dice_loss


class MultiTaskLoss(nn.Module):
    """Multi-task loss function for HybridCNNViT joint optimization.

    Combines:
    - State classification loss (Focal or CrossEntropy)
    - Severity regression loss (Smooth L1 / Huber)
    - Days-to-symptoms forecast regression loss (Smooth L1 / Huber)
    - Binary lead-time horizon prediction loss (BCEWithLogits)

    Supports Kendall & Gal homoscedastic uncertainty weighting across tasks.
    """

    def __init__(
        self,
        weight_state: float = 1.0,
        weight_severity: float = 0.5,
        weight_days: float = 0.25,
        weight_horizons: float = 0.25,
        focal_gamma: float = 2.0,
        class_weights: Optional[Tensor] = None,
        use_uncertainty_weighting: bool = False,
    ) -> None:
        super().__init__()
        self.weight_state = weight_state
        self.weight_severity = weight_severity
        self.weight_days = weight_days
        self.weight_horizons = weight_horizons
        self.use_uncertainty = use_uncertainty_weighting

        # Task specific loss heads
        self.state_loss_fn = FocalLoss(alpha=class_weights, gamma=focal_gamma)
        self.severity_loss_fn = nn.SmoothL1Loss()
        self.days_loss_fn = nn.SmoothL1Loss()
        self.horizons_loss_fn = nn.BCEWithLogitsLoss()

        # Uncertainty weighting log-variance parameters: [state, severity, days, horizons]
        if use_uncertainty_weighting:
            self.log_vars = nn.Parameter(torch.zeros(4))
        else:
            self.register_parameter("log_vars", None)

        self.last_components: dict[str, float] = {}

    def forward(
        self,
        outputs: dict[str, Tensor],
        targets: Union[Tensor, dict[str, Tensor]],
    ) -> Tensor:
        """Compute consolidated multi-task loss.

        Args:
            outputs: Model outputs dict containing 'logits', 'severity', 'days_to_symptoms', 'horizon_logits'.
            targets: Target tensor [B] for state class, or dictionary containing:
                - 'state': integer class labels [B]
                - 'severity': float [B, 1] or [B] (optional)
                - 'days_to_symptoms': float [B, 1] or [B] (optional)
                - 'horizons': float binary indicators [B, 3] (optional)

        Returns:
            Scalar tensor representing total weighted loss.
        """
        device = outputs["logits"].device
        batch_size = outputs["logits"].size(0)

        # Unpack targets with robust defaults if passed as single tensor
        if isinstance(targets, Tensor):
            state_targets = targets
            # Synthesize approximate targets if only state is provided
            # state 0: sev ~0.0, days ~30d
            # state 1: sev ~0.35, days ~21d
            # state 2: sev ~0.85, days ~0d
            sev_targets = torch.zeros(batch_size, 1, device=device)
            sev_targets[state_targets == 1] = 0.35
            sev_targets[state_targets == 2] = 0.85

            days_targets = torch.full((batch_size, 1), 30.0, device=device)
            days_targets[state_targets == 1] = 21.0
            days_targets[state_targets == 2] = 0.0

            horizon_targets = torch.zeros(batch_size, 3, device=device)
            # 7d horizon: active if state 1 or 2
            horizon_targets[state_targets >= 1, 0] = 1.0
            # 14d horizon: active if state 1 or 2
            horizon_targets[state_targets >= 1, 1] = 1.0
            # 21d horizon: active if state 1
            horizon_targets[state_targets == 1, 2] = 1.0
        else:
            state_targets = targets["state"]
            sev_targets = targets.get("severity", torch.zeros(batch_size, 1, device=device))
            days_targets = targets.get("days_to_symptoms", torch.zeros(batch_size, 1, device=device))
            horizon_targets = targets.get("horizons", torch.zeros(batch_size, 3, device=device))

        if sev_targets.ndim == 1:
            sev_targets = sev_targets.unsqueeze(-1)
        if days_targets.ndim == 1:
            days_targets = days_targets.unsqueeze(-1)

        # 1. Compute individual losses
        loss_state = self.state_loss_fn(outputs["logits"], state_targets)
        loss_sev = self.severity_loss_fn(outputs["severity"], sev_targets)
        loss_days = self.days_loss_fn(outputs["days_to_symptoms"], days_targets)
        loss_horizons = self.horizons_loss_fn(outputs["horizon_logits"], horizon_targets)

        # 2. Weight aggregation
        if self.use_uncertainty and self.log_vars is not None:
            # Kendall & Gal: L_total = sum( 0.5 * exp(-s_i) * L_i + 0.5 * s_i )
            prec_state = torch.exp(-self.log_vars[0])
            prec_sev = torch.exp(-self.log_vars[1])
            prec_days = torch.exp(-self.log_vars[2])
            prec_horizons = torch.exp(-self.log_vars[3])

            total_loss = (
                prec_state * loss_state + 0.5 * self.log_vars[0]
                + 0.5 * prec_sev * loss_sev + 0.5 * self.log_vars[1]
                + 0.5 * prec_days * loss_days + 0.5 * self.log_vars[2]
                + 0.5 * prec_horizons * loss_horizons + 0.5 * self.log_vars[3]
            )
        else:
            total_loss = (
                self.weight_state * loss_state
                + self.weight_severity * loss_sev
                + self.weight_days * loss_days
                + self.weight_horizons * loss_horizons
            )

        self.last_components = {
            "loss_total": float(total_loss.detach().item()),
            "loss_state": float(loss_state.detach().item()),
            "loss_severity": float(loss_sev.detach().item()),
            "loss_days": float(loss_days.detach().item()),
            "loss_horizons": float(loss_horizons.detach().item()),
        }

        return total_loss
