"""Model calibration and uncertainty quantification: Temperature Scaling, ECE, Reliability Diagrams, and MC-Dropout."""

from __future__ import annotations

from typing import Any, Optional

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch import Tensor


# ---------------------------------------------------------------------------
# 1. Temperature Scaling
# ---------------------------------------------------------------------------

class TemperatureScaler(nn.Module):
    """Post-processing temperature scaling for probability calibration.

    Learns a single scalar temperature T > 0 on validation set logits such that:
        p_calibrated = softmax(logits / T)
    """

    def __init__(self, init_temperature: float = 1.5) -> None:
        super().__init__()
        self.temperature = nn.Parameter(torch.ones(1) * float(init_temperature))

    def forward(self, logits: Tensor) -> Tensor:
        """Scale logits by learned temperature."""
        temp = torch.clamp(self.temperature, min=0.01)
        return logits / temp

    def calibrate_probabilities(self, logits: Tensor) -> Tensor:
        """Return calibrated probabilities via softmax(logits / T)."""
        scaled = self.forward(logits)
        return F.softmax(scaled, dim=-1)

    def fit(
        self,
        val_logits: Tensor,
        val_targets: Tensor,
        lr: float = 0.05,
        max_iter: int = 100,
    ) -> float:
        """Optimize temperature on validation logits using Cross-Entropy Loss.

        Args:
            val_logits: Uncalibrated validation logits [N, num_classes].
            val_targets: Ground truth class targets [N].
            lr: Learning rate for L-BFGS optimizer.
            max_iter: Maximum optimization iterations.

        Returns:
            Learned optimal temperature value.
        """
        device = val_logits.device
        self.to(device)
        targets = val_targets.to(device).long()
        logits = val_logits.to(device).detach()

        criterion = nn.CrossEntropyLoss()
        optimizer = torch.optim.LBFGS([self.temperature], lr=lr, max_iter=max_iter)

        def eval_loss() -> Tensor:
            optimizer.zero_grad()
            loss = criterion(self.forward(logits), targets)
            loss.backward()
            return loss

        optimizer.step(eval_loss)
        return float(torch.clamp(self.temperature, min=0.01).item())


# ---------------------------------------------------------------------------
# 2. Reliability Diagrams & Calibration Metrics (ECE, MCE)
# ---------------------------------------------------------------------------

def compute_reliability_diagram(
    probs: np.ndarray | Tensor,
    targets: np.ndarray | Tensor,
    num_bins: int = 10,
) -> dict[str, Any]:
    """Compute reliability diagram data: binned confidence vs observed empirical accuracy.

    Args:
        probs: Class probabilities [N, num_classes] or max confidences [N].
        targets: Ground truth class labels [N].
        num_bins: Number of confidence bins (default: 10).

    Returns:
        Dict with bin_centers, bin_accuracies, bin_confidences, bin_counts.
    """
    if isinstance(probs, Tensor):
        p = probs.detach().cpu().numpy()
    else:
        p = np.asarray(probs)

    if isinstance(targets, Tensor):
        t = targets.detach().cpu().numpy()
    else:
        t = np.asarray(targets)

    if t.ndim > 1:
        t = np.argmax(t, axis=-1)

    if p.ndim > 1:
        confidences = np.max(p, axis=-1)
        predictions = np.argmax(p, axis=-1)
    else:
        confidences = p
        predictions = (p >= 0.5).astype(int)

    bin_boundaries = np.linspace(0.0, 1.0, num_bins + 1)
    bin_centers = (bin_boundaries[:-1] + bin_boundaries[1:]) / 2.0

    bin_accuracies: list[float] = []
    bin_confidences: list[float] = []
    bin_counts: list[int] = []

    for i in range(num_bins):
        low, high = bin_boundaries[i], bin_boundaries[i + 1]
        mask = (confidences >= low) & (confidences < high if i < num_bins - 1 else confidences <= high)
        n_in_bin = int(np.sum(mask))
        bin_counts.append(n_in_bin)

        if n_in_bin > 0:
            acc = float(np.mean(predictions[mask] == t[mask]))
            conf = float(np.mean(confidences[mask]))
            bin_accuracies.append(acc)
            bin_confidences.append(conf)
        else:
            bin_accuracies.append(0.0)
            bin_confidences.append(float(bin_centers[i]))

    return {
        "num_bins": num_bins,
        "bin_boundaries": bin_boundaries.tolist(),
        "bin_centers": bin_centers.tolist(),
        "bin_accuracies": bin_accuracies,
        "bin_confidences": bin_confidences,
        "bin_counts": bin_counts,
    }


def compute_calibration_errors(
    probs: np.ndarray | Tensor,
    targets: np.ndarray | Tensor,
    num_bins: int = 10,
) -> tuple[float, float]:
    """Calculate Expected Calibration Error (ECE) and Maximum Calibration Error (MCE).

    Args:
        probs: Predicted probabilities [N, num_classes].
        targets: Target labels [N].
        num_bins: Confidence bin count.

    Returns:
        Tuple of (ece, mce).
    """
    diag = compute_reliability_diagram(probs, targets, num_bins=num_bins)
    counts = np.array(diag["bin_counts"])
    accs = np.array(diag["bin_accuracies"])
    confs = np.array(diag["bin_confidences"])

    total_samples = np.sum(counts)
    if total_samples == 0:
        return 0.0, 0.0

    valid_mask = counts > 0
    abs_errors = np.abs(accs[valid_mask] - confs[valid_mask])
    weights = counts[valid_mask] / total_samples

    ece = float(np.sum(weights * abs_errors))
    mce = float(np.max(abs_errors)) if len(abs_errors) > 0 else 0.0

    return ece, mce


# ---------------------------------------------------------------------------
# 3. Monte Carlo Dropout Inference
# ---------------------------------------------------------------------------

def enable_mc_dropout(model: nn.Module) -> None:
    """Put all dropout layers into train mode while keeping all other layers in eval mode."""
    model.eval()
    for m in model.modules():
        if isinstance(m, (nn.Dropout, nn.Dropout2d, nn.Dropout3d)):
            m.train()


class MCDropoutEstimator:
    """Monte Carlo Dropout uncertainty estimator.

    Performs K stochastic forward passes at inference time with dropout enabled
    to decompose total uncertainty into epistemic (model) and aleatoric (data) uncertainty.
    """

    def __init__(self, model: nn.Module, num_samples: int = 10) -> None:
        self.model = model
        self.num_samples = num_samples

    @torch.no_grad()
    def predict(self, x: Tensor) -> dict[str, Tensor]:
        """Execute MC Dropout inference.

        Args:
            x: Input tensor [B, 1, D, H, W] or [B, D, H, W].

        Returns:
            Dict containing:
            - mean_probs: Mean predictive distribution [B, num_classes]
            - epistemic_uncertainty: Variance across stochastic passes [B, num_classes]
            - predictive_entropy: Total predictive entropy [B]
            - mutual_information: Epistemic mutual information [B]
        """
        try:
            enable_mc_dropout(self.model)
            pass_probs: list[Tensor] = []

            for _ in range(self.num_samples):
                out = self.model(x)
                logits = out["logits"] if isinstance(out, dict) else out
                probs = F.softmax(logits, dim=-1)  # [B, C]
                pass_probs.append(probs)

            # Stack across passes: [K, B, C]
            stacked = torch.stack(pass_probs, dim=0)

            # 1. Predictive Mean Distribution
            mean_p = torch.mean(stacked, dim=0)  # [B, C]

            # 2. Epistemic Variance
            epistemic_var = torch.var(stacked, dim=0)  # [B, C]

            # 3. Total Predictive Entropy: H(E[p])
            eps = 1e-8
            total_entropy = -torch.sum(mean_p * torch.log(mean_p + eps), dim=-1)  # [B]

            # 4. Expected Sample Entropy: E[H(p)] (Aleatoric uncertainty)
            sample_entropies = -torch.sum(stacked * torch.log(stacked + eps), dim=-1)  # [K, B]
            expected_sample_entropy = torch.mean(sample_entropies, dim=0)  # [B]

            # 5. Mutual Information (Epistemic): I(y, w | x) = H(E[p]) - E[H(p)]
            mutual_info = torch.clamp(total_entropy - expected_sample_entropy, min=0.0)  # [B]

            return {
                "mean_probs": mean_p,
                "epistemic_variance": epistemic_var,
                "predictive_entropy": total_entropy,
                "mutual_information": mutual_info,
            }
        finally:
            self.model.eval()


# ---------------------------------------------------------------------------
# 4. Uncertainty Map & Selective Classification Confidence Thresholds
# ---------------------------------------------------------------------------

def generate_spatial_uncertainty_raster(
    entropy_scores: np.ndarray,
    height: int,
    width: int,
) -> np.ndarray:
    """Format 1D sample uncertainty entropy scores into a normalized [H, W] spatial raster."""
    arr = np.asarray(entropy_scores, dtype=np.float32).reshape(height, width)
    # Normalize to [0.0, 1.0]
    min_v, max_v = float(np.min(arr)), float(np.max(arr))
    if max_v > min_v:
        normalized = (arr - min_v) / (max_v - min_v)
    else:
        normalized = np.zeros_like(arr)
    return normalized


def find_optimal_confidence_threshold(
    probs: np.ndarray | Tensor,
    targets: np.ndarray | Tensor,
    target_precision: float = 0.95,
) -> dict[str, float]:
    """Find selective classification confidence threshold achieving target precision.

    Samples below the cutoff threshold are flagged as 'uncertain / needs verification'.
    """
    if isinstance(probs, Tensor):
        p = probs.detach().cpu().numpy()
    else:
        p = np.asarray(probs)

    if isinstance(targets, Tensor):
        t = targets.detach().cpu().numpy()
    else:
        t = np.asarray(targets)

    if t.ndim > 1:
        t = np.argmax(t, axis=-1)

    confidences = np.max(p, axis=-1)
    predictions = np.argmax(p, axis=-1)

    thresholds = np.linspace(0.50, 0.99, 50)
    best_thresh = 0.50
    achieved_prec = 0.0
    coverage = 1.0

    for thresh in thresholds:
        accepted = confidences >= thresh
        if np.sum(accepted) == 0:
            continue
        prec = float(np.mean(predictions[accepted] == t[accepted]))
        cov = float(np.mean(accepted))
        if prec >= target_precision:
            best_thresh = float(thresh)
            achieved_prec = prec
            coverage = cov
            break
        if prec > achieved_prec:
            best_thresh = float(thresh)
            achieved_prec = prec
            coverage = cov

    return {
        "confidence_threshold": round(best_thresh, 3),
        "achieved_precision": round(achieved_prec, 4),
        "coverage_rate": round(coverage, 4),
        "rejection_rate": round(1.0 - coverage, 4),
    }
