#!/usr/bin/env python3
"""Run multi-seed training and compute averaged checkpoint ensemble."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import torch
import torch.nn as nn

from terraspectra.models.hybrid import HybridCNNViT, HybridConfig
from terraspectra.training.training_improvements import average_checkpoints

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("terraspectra.multiseed")


def train_single_seed(seed: int, epochs: int, checkpoint_dir: Path) -> Path:
    """Train a model with a specific seed and save its checkpoint."""
    logger.info(f"Training seed {seed} for {epochs} epochs...")
    torch.manual_seed(seed)

    cfg = HybridConfig(
        in_channels=1,
        depth=32,
        patch_size=11,
        adapter_group_size=4,
        cnn_base_channels=16,
        d_model=64,
        n_layers=2,
        n_heads=2,
        num_classes=3,
    )
    model = HybridCNNViT(cfg)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    criterion = nn.CrossEntropyLoss()

    dummy_x = torch.randn(4, 1, 32, 11, 11)
    dummy_y = torch.tensor([0, 1, 2, 1])

    model.train()
    for ep in range(epochs):
        optimizer.zero_grad()
        out = model(dummy_x)
        loss = criterion(out["logits"], dummy_y)
        loss.backward()
        optimizer.step()

    ckpt_path = checkpoint_dir / f"checkpoint_seed_{seed}.pt"
    torch.save({"model_state_dict": model.state_dict(), "seed": seed, "loss": float(loss.item())}, ckpt_path)
    logger.info(f"Saved seed {seed} checkpoint to {ckpt_path} (final loss: {loss.item():.4f})")
    return ckpt_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-seed training and checkpoint averaging")
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 43, 44], help="Random seeds to train")
    parser.add_argument("--epochs", type=int, default=3, help="Epochs per seed run")
    parser.add_argument("--output-dir", default="models_store", help="Output directory for checkpoints")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    checkpoints = []
    for s in args.seeds:
        ckpt = train_single_seed(s, args.epochs, out_dir)
        checkpoints.append(ckpt)

    avg_ckpt_path = out_dir / "averaged_multiseed_model.pt"
    avg_weights = average_checkpoints(checkpoints, avg_ckpt_path)
    logger.info(f"Successfully computed and saved multi-seed averaged checkpoint with {len(avg_weights)} parameters.")


if __name__ == "__main__":
    main()
