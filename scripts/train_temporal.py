"""Train and evaluate Spatial-Spectral-Temporal Hybrid model for 21-day blight forecasting."""

from __future__ import annotations

import argparse
import logging
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

from terraspectra.data.dataset import custom_collate_fn
from terraspectra.data.temporal import (
    DEFAULT_HORIZONS,
    TemporalHyperspectralDataset,
    TemporalPatchSpec,
    temporal_split_by_dates,
)
from terraspectra.models.hybrid import HybridConfig
from terraspectra.models.temporal import SpatialSpectralTemporalHybrid, TemporalConfig
from terraspectra.training.temporal_loss import (
    DiscreteHazardSurvivalLoss,
    LeadTimeMetric,
    OrdinalForecastLoss,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("train_temporal")


def create_synthetic_temporal_data(
    n_samples: int = 40,
    k_timesteps: int = 3,
    depth: int = 16,
    height: int = 32,
    width: int = 32,
    patch_size: int = 7,
) -> tuple[list[np.ndarray], list[TemporalPatchSpec]]:
    """Generate synthetic multitemporal cubes and temporal patch specifications."""
    rng = np.random.default_rng(42)

    # Generate sequence of K cubes
    cubes = []
    for t in range(k_timesteps):
        base_reflectance = 0.4 - 0.05 * t  # declining reflectance
        cube = rng.normal(base_reflectance, 0.05, size=(depth, height, width)).astype(np.float32)
        cube = np.clip(cube, 0.01, 0.99)
        cubes.append(cube)

    dates = [date(2026, 6, 1 + t * 7) for t in range(k_timesteps)]

    specs = []
    for i in range(n_samples):
        # Varying days to symptoms: 0 to 30 days
        days = float(rng.uniform(1.0, 30.0))
        state = 1 if days <= 21.0 else 0
        sev = max(0.0, 1.0 - days / 25.0)

        r = int(rng.integers(patch_size, height - patch_size))
        c = int(rng.integers(patch_size, width - patch_size))

        specs.append(
            TemporalPatchSpec(
                center_r=r,
                center_c=c,
                patch_size=patch_size,
                dates=dates,
                state_label=state,
                severity=sev,
                days_to_symptoms=days,
            )
        )

    return cubes, specs


def run_temporal_training(
    epochs: int = 3,
    batch_size: int = 4,
    temporal_mode: str = "transformer",
    loss_mode: str = "ordinal",
    output_dir: str | Path = "reports/temporal_runs",
) -> dict[str, float]:
    """Execute smoke / benchmark training of the temporal model."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    cubes, specs = create_synthetic_temporal_data(n_samples=24, k_timesteps=3, depth=16, patch_size=7)

    # Train / Val split (80% / 20%)
    split_cut = len(specs) * 4 // 5
    train_specs = specs[:split_cut]
    val_specs = specs[split_cut:]

    train_ds = TemporalHyperspectralDataset(cubes, train_specs, horizons=[7, 14, 21])
    val_ds = TemporalHyperspectralDataset(cubes, val_specs, horizons=[7, 14, 21])

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    hybrid_cfg = HybridConfig(
        depth=16,
        patch_size=7,
        cnn_base_channels=8,
        d_model=64,
        n_layers=2,
        n_heads=2,
        adapter_group_size=4,
    )

    temporal_cfg = TemporalConfig(
        temporal_mode=temporal_mode,  # type: ignore[arg-type]
        d_model=64,
        d_temporal=64,
        n_temporal_layers=1,
        n_temporal_heads=2,
        time_dim=4,
        hybrid_config=hybrid_cfg,
    )

    model = SpatialSpectralTemporalHybrid(temporal_cfg)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    crit_ce = nn.CrossEntropyLoss()
    crit_ordinal = OrdinalForecastLoss(monotonicity_weight=1.0)
    crit_hazard = DiscreteHazardSurvivalLoss()

    logger.info("Starting temporal model training (%s, %s loss)...", temporal_mode, loss_mode)

    for epoch in range(1, epochs + 1):
        model.train()
        epoch_loss = 0.0

        for batch in train_loader:
            optimizer.zero_grad()
            patches = batch["patch"]  # [B, K, 1, D, H, W]
            time_enc = batch["time_encodings"]  # [B, K, 4]
            targets_state = batch["state"]  # [B]
            targets_horizons = batch["horizon_labels"]  # [B, 3]

            outputs = model(patches, time_enc)
            loss_cls = crit_ce(outputs["logits"], targets_state)

            if loss_mode == "survival":
                # Convert days to discrete intervals: 0: <=7, 1: 8-14, 2: 15-21, -1: >21 or uninfected
                days = batch["days_to_symptoms"]
                intervals = torch.full_like(days, -1, dtype=torch.long)
                valid_mask = (days >= 0.0) & (days <= 21.0)
                intervals[valid_mask & (days <= 21.0)] = 2
                intervals[valid_mask & (days <= 14.0)] = 1
                intervals[valid_mask & (days <= 7.0)] = 0
                loss_forecast = crit_hazard(outputs["horizon_logits"], intervals)
            else:
                loss_forecast = crit_ordinal(outputs["horizon_logits"], targets_horizons)

            total_loss = loss_cls + loss_forecast
            total_loss.backward()
            optimizer.step()
            epoch_loss += total_loss.item()

        logger.info("Epoch %d/%d - loss: %.4f", epoch, epochs, epoch_loss / max(1, len(train_loader)))

    # Validation evaluation
    model.eval()
    metric = LeadTimeMetric()

    with torch.no_grad():
        for batch in val_loader:
            patches = batch["patch"]
            time_enc = batch["time_encodings"]
            outputs = model(patches, time_enc)
            metric.update(
                pred_days=outputs["forecast_days"],
                pred_horizon_probs=outputs["horizon_probs"],
                true_days=batch["days_to_symptoms"],
                true_horizon_labels=batch["horizon_labels"],
            )

    eval_results = metric.compute()
    logger.info("Validation metrics: %s", eval_results)

    # Save model checkpoint
    ckpt_file = out_path / f"temporal_{temporal_mode}.pt"
    torch.save(model.state_dict(), ckpt_file)
    logger.info("Saved checkpoint to %s", ckpt_file)

    return eval_results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Temporal Hybrid Model")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--mode", type=str, choices=["transformer", "gru"], default="transformer")
    parser.add_argument("--loss", type=str, choices=["ordinal", "survival"], default="ordinal")
    args = parser.parse_args()

    run_temporal_training(
        epochs=args.epochs,
        batch_size=args.batch_size,
        temporal_mode=args.mode,
        loss_mode=args.loss,
    )
