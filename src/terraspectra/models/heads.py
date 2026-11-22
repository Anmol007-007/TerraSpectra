"""Multi-task prediction heads for HybridCNNViT.

Provides modular heads for:
- StateClassificationHead: 3-class disease state (0: healthy, 1: pre-symptomatic ~21d, 2: diseased).
- SeverityRegressionHead: continuous severity score [0, 1] with sigmoid activation.
- ForecastHead: forecast days-to-symptoms (softplus) and lead-time horizon logits (7, 14, 21 days).
- MultiTaskHeads: consolidated multi-task container.
"""

from __future__ import annotations

from typing import Any, Sequence

import torch
import torch.nn as nn
from torch import Tensor


class StateClassificationHead(nn.Module):
    """Classification head predicting disease state logits across num_classes."""

    def __init__(
        self,
        in_features: int = 128,
        num_classes: int = 3,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.LayerNorm(in_features),
            nn.Dropout(dropout) if dropout > 0.0 else nn.Identity(),
            nn.Linear(in_features, num_classes),
        )

    def forward(self, x: Tensor) -> Tensor:
        """Returns logits [B, num_classes]."""
        return self.net(x)


class SeverityRegressionHead(nn.Module):
    """Regression head predicting continuous disease severity in range [0, 1]."""

    def __init__(
        self,
        in_features: int = 128,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.LayerNorm(in_features),
            nn.Dropout(dropout) if dropout > 0.0 else nn.Identity(),
            nn.Linear(in_features, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: Tensor) -> Tensor:
        """Returns severity tensor [B, 1] in [0, 1]."""
        return self.net(x)


class ForecastHead(nn.Module):
    """Forecast head predicting days until visible symptoms and binary horizon logits."""

    def __init__(
        self,
        in_features: int = 128,
        horizons: Sequence[int] = (7, 14, 21),
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.horizons = list(horizons)
        num_horizons = len(self.horizons)

        self.norm = nn.LayerNorm(in_features)
        self.drop = nn.Dropout(dropout) if dropout > 0.0 else nn.Identity()

        # Days to symptoms (always non-negative via Softplus)
        self.days_fc = nn.Linear(in_features, 1)
        self.softplus = nn.Softplus()

        # Binary logits for lead-time horizons (e.g. 7d, 14d, 21d)
        self.horizons_fc = nn.Linear(in_features, num_horizons)

    def forward(self, x: Tensor) -> tuple[Tensor, Tensor]:
        """Returns (days_to_symptoms [B, 1], horizon_logits [B, num_horizons])."""
        h = self.drop(self.norm(x))
        days = self.softplus(self.days_fc(h))
        horizon_logits = self.horizons_fc(h)
        return days, horizon_logits


class MultiTaskHeads(nn.Module):
    """Consolidated container for multi-task heads on latent representations."""

    def __init__(
        self,
        in_features: int = 128,
        num_classes: int = 3,
        horizons: Sequence[int] = (7, 14, 21),
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.state_head = StateClassificationHead(
            in_features=in_features, num_classes=num_classes, dropout=dropout
        )
        self.severity_head = SeverityRegressionHead(
            in_features=in_features, dropout=dropout
        )
        self.forecast_head = ForecastHead(
            in_features=in_features, horizons=horizons, dropout=dropout
        )

    def forward(self, features: Tensor) -> dict[str, Tensor]:
        """Runs all multi-task prediction heads on input feature vectors.

        Args:
            features: Latent representation tensor [B, in_features].

        Returns:
            Dictionary with 'logits', 'severity', 'days_to_symptoms', 'horizon_logits'.
        """
        logits = self.state_head(features)
        severity = self.severity_head(features)
        days, horizon_logits = self.forecast_head(features)

        return {
            "logits": logits,
            "severity": severity,
            "days_to_symptoms": days,
            "horizon_logits": horizon_logits,
        }
