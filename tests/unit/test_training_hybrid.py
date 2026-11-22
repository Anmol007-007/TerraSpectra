"""Smoke tests for HybridCNNViT training loop and two-stage schedule."""

import pytest
import torch
from torch.utils.data import DataLoader, TensorDataset

from terraspectra.models.hybrid import HybridCNNViT, HybridConfig
from terraspectra.training.losses import MultiTaskLoss
from terraspectra.training.trainer import (
    Trainer,
    compute_attention_statistics,
    configure_hybrid_optimizers,
    train_two_stage,
)


def test_hybrid_smoke_train_step() -> None:
    """Smoke test running 2 training steps on synthetic volumetric patches."""
    b, c, d, h, w = 4, 1, 32, 11, 11
    x = torch.randn(8, c, d, h, w)
    y = torch.tensor([0, 1, 2, 0, 1, 2, 0, 1], dtype=torch.int64)
    dataset = TensorDataset(x, y)
    loader = DataLoader(dataset, batch_size=4)

    config = HybridConfig(
        depth=32,
        cnn_base_channels=16,
        d_model=64,
        n_layers=2,
        n_heads=2,
    )
    model = HybridCNNViT(config=config)
    optimizer = configure_hybrid_optimizers(model, lr=1e-3, layer_decay=0.8)
    loss_fn = MultiTaskLoss()

    trainer = Trainer(
        model=model,
        loss_fn=loss_fn,
        optimizer=optimizer,
        device="cpu",
        use_amp=False,
    )

    history = trainer.fit(train_loader=loader, val_loader=loader, epochs=2)

    assert len(history) == 2
    assert "train_loss" in history[0]
    assert "val_macro_f1" in history[0]
    # Check loss is finite
    assert not torch.isnan(torch.tensor(history[-1]["train_loss"]))


def test_hybrid_two_stage_schedule() -> None:
    """Test two-stage training schedule with freeze/unfreeze lifecycle."""
    b, c, d, h, w = 4, 1, 32, 11, 11
    x = torch.randn(8, c, d, h, w)
    y = torch.tensor([0, 1, 2, 0, 1, 2, 0, 1])
    dataset = TensorDataset(x, y)
    loader = DataLoader(dataset, batch_size=4)

    config = HybridConfig(
        depth=32,
        cnn_base_channels=16,
        d_model=64,
        n_layers=1,
        n_heads=2,
    )
    model = HybridCNNViT(config=config)
    trainer = Trainer(
        model=model,
        loss_fn=MultiTaskLoss(),
        device="cpu",
        use_amp=False,
    )

    combined_history = train_two_stage(
        trainer=trainer,
        train_loader=loader,
        val_loader=loader,
        stage1_epochs=1,
        stage2_epochs=1,
    )

    assert len(combined_history) == 2


def test_attention_statistics_computation() -> None:
    """Test computation of attention entropy and sparsity metrics."""
    # Synthetic attention weights [n_layers=2, B=2, n_heads=4, S=5, S=5]
    raw = torch.randn(2, 2, 4, 5, 5)
    attn = torch.softmax(raw, dim=-1)

    stats = compute_attention_statistics(attn)
    assert "attn_mean_entropy" in stats
    assert "attn_sparsity" in stats
    assert stats["attn_mean_entropy"] > 0.0
    assert 0.0 <= stats["attn_sparsity"] <= 1.0
