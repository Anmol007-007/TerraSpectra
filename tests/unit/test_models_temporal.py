"""Unit tests for TemporalGRU, TemporalTransformer, and SpatialSpectralTemporalHybrid."""

from __future__ import annotations

import torch
import pytest

from terraspectra.models.hybrid import HybridConfig
from terraspectra.models.temporal import (
    SpatialSpectralTemporalHybrid,
    TemporalConfig,
    TemporalGRU,
    TemporalTransformer,
)


def test_temporal_gru_forward() -> None:
    """Verify TemporalGRU sequence output and pooled representation shapes."""
    gru = TemporalGRU(in_features=32, hidden_dim=64, num_layers=2, bidirectional=True)
    x = torch.randn(4, 5, 32)  # [B=4, K=5, in_features=32]

    seq_out, pooled = gru(x)
    assert seq_out.shape == (4, 5, 64)
    assert pooled.shape == (4, 64)


def test_temporal_transformer_forward() -> None:
    """Verify TemporalTransformer self-attention and CLS pooling shapes."""
    trans = TemporalTransformer(in_features=32, d_model=64, n_heads=4, num_layers=2)
    x = torch.randn(4, 5, 32)  # [B=4, K=5, in_features=32]

    seq_out, pooled = trans(x)
    assert seq_out.shape == (4, 5, 64)
    assert pooled.shape == (4, 64)


def test_spatial_spectral_temporal_hybrid_shapes() -> None:
    """Verify end-to-end forward pass shapes across both GRU and Transformer modes."""
    for mode in ["transformer", "gru"]:
        hybrid_cfg = HybridConfig(
            depth=16,
            patch_size=7,
            cnn_base_channels=8,
            d_model=32,
            n_layers=1,
            n_heads=2,
            adapter_group_size=4,
        )
        temp_cfg = TemporalConfig(
            temporal_mode=mode,  # type: ignore[arg-type]
            d_model=32,
            d_temporal=32,
            n_temporal_layers=1,
            n_temporal_heads=2,
            time_dim=4,
            fusion_mode="concat",
            forecast_horizons=[7, 14, 21],
            hybrid_config=hybrid_cfg,
        )

        model = SpatialSpectralTemporalHybrid(temp_cfg)
        model.eval()

        # Batch of sequences: [B=2, K=3, 1, D=16, H=7, W=7]
        patches = torch.randn(2, 3, 1, 16, 7, 7)
        time_enc = torch.randn(2, 3, 4)

        with torch.no_grad():
            out = model(patches, time_enc)

        assert "logits" in out
        assert out["logits"].shape == (2, 3)  # 3 disease states
        assert out["severity"].shape == (2, 1)  # continuous [0, 1]
        assert out["forecast_days"].shape == (2, 1)  # continuous days to symptoms
        assert out["horizon_logits"].shape == (2, 3)  # 7, 14, 21 days
        assert out["horizon_probs"].shape == (2, 3)

        # Probabilities bounded in [0, 1]
        assert torch.all(out["horizon_probs"] >= 0.0)
        assert torch.all(out["horizon_probs"] <= 1.0)
        assert torch.all(out["severity"] >= 0.0)
        assert torch.all(out["severity"] <= 1.0)
