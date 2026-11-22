"""Training improvements: Cosine restarts, SWA, Mixup, label-noise robustness, hard negative mining."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable, Sequence

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch import Tensor
from torch.optim.lr_scheduler import CosineAnnealingWarmRestarts
from torch.optim.swa_utils import AveragedModel, SWALR

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Cosine Annealing with Warm Restarts
# ---------------------------------------------------------------------------

def create_cosine_restarts_scheduler(
    optimizer: torch.optim.Optimizer,
    t_0: int = 10,
    t_mult: int = 2,
    eta_min: float = 1e-6,
) -> CosineAnnealingWarmRestarts:
    """Create a CosineAnnealingWarmRestarts scheduler."""
    return CosineAnnealingWarmRestarts(
        optimizer,
        T_0=t_0,
        T_mult=t_mult,
        eta_min=eta_min,
    )


# ---------------------------------------------------------------------------
# Stochastic Weight Averaging (SWA)
# ---------------------------------------------------------------------------

class SWAManager:
    """Manages Stochastic Weight Averaging (SWA) during model training."""

    def __init__(
        self,
        model: nn.Module,
        swa_start_epoch: int = 15,
        swa_lr: float = 1e-4,
        device: str | torch.device = "cpu",
    ) -> None:
        self.swa_start_epoch = swa_start_epoch
        self.swa_lr = swa_lr
        self.device = device
        self.swa_model = AveragedModel(model).to(device)
        self.swa_scheduler: SWALR | None = None

    def setup_scheduler(self, optimizer: torch.optim.Optimizer) -> SWALR:
        """Initialize SWA learning rate scheduler."""
        self.swa_scheduler = SWALR(optimizer, swa_lr=self.swa_lr)
        return self.swa_scheduler

    def on_epoch_end(self, epoch: int, model: nn.Module) -> bool:
        """Update SWA weights if past swa_start_epoch. Return True if SWA was updated."""
        if epoch >= self.swa_start_epoch:
            self.swa_model.update_parameters(model)
            if self.swa_scheduler is not None:
                self.swa_scheduler.step()
            return True
        return False

    def update_bn(self, loader: Any) -> None:
        """Update batch normalization statistics for the averaged model."""
        from torch.optim.swa_utils import update_bn
        update_bn(loader, self.swa_model, device=self.device)

    def get_averaged_model(self) -> nn.Module:
        """Return the underlying module with averaged weights."""
        return self.swa_model.module


# ---------------------------------------------------------------------------
# Mixup Augmentation for 3D Hyperspectral Cubes
# ---------------------------------------------------------------------------

def mixup_spectral_data(
    x: Tensor,
    y: Tensor,
    alpha: float = 0.2,
) -> tuple[Tensor, Tensor, Tensor, float]:
    """Perform 3D spectral Mixup data augmentation.

    Args:
        x: Input tensor [B, C, D, H, W].
        y: Target label tensor [B].
        alpha: Beta distribution parameter.

    Returns:
        Tuple of (mixed_x, y_a, y_b, lam).
    """
    if alpha > 0.0:
        lam = float(torch.distributions.Beta(alpha, alpha).sample().item())
    else:
        lam = 1.0

    b = x.size(0)
    index = torch.randperm(b, device=x.device)

    mixed_x = lam * x + (1.0 - lam) * x[index]
    y_a, y_b = y, y[index]
    return mixed_x, y_a, y_b, lam


def mixup_criterion(
    criterion: Callable[[Tensor, Tensor], Tensor],
    pred: Tensor,
    y_a: Tensor,
    y_b: Tensor,
    lam: float,
) -> Tensor:
    """Evaluate loss on mixed targets."""
    return lam * criterion(pred, y_a) + (1.0 - lam) * criterion(pred, y_b)


# ---------------------------------------------------------------------------
# Label-Noise Robustness
# ---------------------------------------------------------------------------

class RobustSymmetricCrossEntropyLoss(nn.Module):
    r"""Symmetric Cross-Entropy (SL) for robustness against noisy field annotations.

    SL = alpha * CE(pred, target) + beta * RCE(pred, target)
    where RCE is Reverse Cross-Entropy: - \sum_c p(c) * log(q(c)).
    """

    def __init__(
        self,
        alpha: float = 1.0,
        beta: float = 0.5,
        num_classes: int = 3,
        label_smoothing: float = 0.05,
    ) -> None:
        super().__init__()
        self.alpha = alpha
        self.beta = beta
        self.num_classes = num_classes
        self.label_smoothing = label_smoothing

    def forward(self, logits: Tensor, targets: Tensor) -> Tensor:
        # 1. Forward CE with optional label smoothing
        ce = F.cross_entropy(logits, targets, label_smoothing=self.label_smoothing)

        # 2. Reverse CE
        probs = F.softmax(logits, dim=-1)
        probs = torch.clamp(probs, min=1e-7, max=1.0)

        one_hot = F.one_hot(targets, num_classes=self.num_classes).float()
        one_hot = torch.clamp(one_hot, min=1e-4, max=1.0)

        rce = (-1.0 * torch.sum(probs * torch.log(one_hot), dim=-1)).mean()

        return self.alpha * ce + self.beta * rce


# ---------------------------------------------------------------------------
# Hard Negative Mining Loss
# ---------------------------------------------------------------------------

class HardNegativeFocalLoss(nn.Module):
    """Focal Loss with online hard negative mining.

    Focuses gradient updates on difficult borderline pre-symptomatic / healthy pixels.
    """

    def __init__(
        self,
        gamma: float = 2.0,
        alpha: Sequence[float] | None = None,
        top_k_ratio: float = 0.7,
    ) -> None:
        super().__init__()
        self.gamma = gamma
        self.top_k_ratio = top_k_ratio
        if alpha is not None:
            self.register_buffer("alpha_tensor", torch.tensor(alpha, dtype=torch.float32))
        else:
            self.alpha_tensor = None

    def forward(self, logits: Tensor, targets: Tensor) -> Tensor:
        ce_loss = F.cross_entropy(logits, targets, reduction="none")  # [B]
        p_t = torch.exp(-ce_loss)  # probability of true class

        focal_loss = ((1.0 - p_t) ** self.gamma) * ce_loss

        if self.alpha_tensor is not None:
            alpha_t = self.alpha_tensor[targets]
            focal_loss = alpha_t * focal_loss

        # Online hard example mining: keep top_k highest loss samples
        k = max(1, int(focal_loss.size(0) * self.top_k_ratio))
        top_k_losses, _ = torch.topk(focal_loss, k)
        return top_k_losses.mean()


# ---------------------------------------------------------------------------
# Checkpoint & Multi-Seed Averaging
# ---------------------------------------------------------------------------

def average_checkpoints(
    checkpoint_paths: Sequence[str | Path],
    output_path: str | Path | None = None,
) -> dict[str, Tensor]:
    """Average the weights across multiple model checkpoints.

    Args:
        checkpoint_paths: Sequence of filepaths to model checkpoints (.pt/.pth).
        output_path: Optional path to save the averaged checkpoint.

    Returns:
        Dictionary of averaged weights.
    """
    if not checkpoint_paths:
        raise ValueError("Must provide at least one checkpoint to average.")

    logger.info(f"Averaging {len(checkpoint_paths)} checkpoints...")
    base_state: dict[str, Tensor] = {}

    for i, path in enumerate(checkpoint_paths):
        state = torch.load(path, map_location="cpu", weights_only=True)
        if "model_state_dict" in state:
            state = state["model_state_dict"]
        elif "state_dict" in state:
            state = state["state_dict"]

        if i == 0:
            for k, v in state.items():
                base_state[k] = v.clone().float()
        else:
            for k, v in state.items():
                if k in base_state:
                    base_state[k] += v.float()

    n = float(len(checkpoint_paths))
    for k, v in base_state.items():
        if torch.is_floating_point(v):
            base_state[k] = v / n
        else:
            base_state[k] = torch.round(v / n).to(v.dtype)

    if output_path is not None:
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"model_state_dict": base_state}, out_p)
        logger.info(f"Saved averaged checkpoint to {out_p}")

    return base_state
