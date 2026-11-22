"""Unit tests for Hybrid 3D-CNN + ViT (HybridCNNViT) architecture."""

import pytest
import torch

from terraspectra.models.cnn3d import CNN3DClassifier, CNN3DConfig
from terraspectra.models.hybrid import HybridCNNViT, HybridConfig
from terraspectra.models.registry import model_registry


def test_hybrid_config_defaults() -> None:
    """Test default parameters of HybridConfig."""
    config = HybridConfig()
    assert config.depth == 32
    assert config.patch_size == 11
    assert config.cnn_base_channels == 16
    assert config.d_model == 128
    assert config.num_classes == 3
    assert config.forecast_horizons == [7, 14, 21]
    assert config.fuse_cnn_features is True


def test_hybrid_forward_shapes() -> None:
    """Test output shapes of HybridCNNViT forward pass."""
    b, c, d, h, w = 2, 1, 32, 11, 11
    config = HybridConfig(
        depth=32,
        patch_size=11,
        cnn_base_channels=16,
        d_model=64,
        n_layers=2,
        n_heads=2,
        num_classes=3,
        forecast_horizons=[7, 14, 21],
    )
    model = HybridCNNViT(config=config)
    x = torch.randn(b, c, d, h, w)

    out = model(x, return_attention_weights=True, return_auxiliary=True)

    assert "logits" in out
    assert out["logits"].shape == (b, 3)

    assert "severity" in out
    assert out["severity"].shape == (b, 1)
    assert (out["severity"] >= 0.0).all() and (out["severity"] <= 1.0).all()

    assert "days_to_symptoms" in out
    assert out["days_to_symptoms"].shape == (b, 1)
    assert (out["days_to_symptoms"] >= 0.0).all()

    assert "horizon_logits" in out
    assert out["horizon_logits"].shape == (b, 3)

    assert "features" in out
    assert out["features"].shape == (b, 64 * 2)  # d_model * 2 (fused concat)

    assert "cnn_features" in out
    assert out["cnn_features"].shape == (b, 64, 16, 11, 11)

    assert "attention_weights" in out
    # 2 layers, batch 2, 2 heads, seq len 5 (1 CLS + 4 groups)
    assert out["attention_weights"].shape == (2, b, 2, 5, 5)


def test_hybrid_backward_gradients() -> None:
    """Test end-to-end backpropagation and gradient flow across hybrid model."""
    b, c, d, h, w = 2, 1, 32, 11, 11
    config = HybridConfig(
        depth=32,
        patch_size=11,
        cnn_base_channels=16,
        d_model=64,
        n_layers=2,
        n_heads=2,
        num_classes=3,
    )
    model = HybridCNNViT(config=config)
    x = torch.randn(b, c, d, h, w, requires_grad=True)

    out = model(x)
    total_loss = (
        out["logits"].sum()
        + out["severity"].sum()
        + out["days_to_symptoms"].sum()
        + out["horizon_logits"].sum()
    )
    total_loss.backward()

    # Input gradient
    assert x.grad is not None
    assert not torch.isnan(x.grad).any()
    assert x.grad.abs().sum() > 0

    # CNN and ViT parameter gradients
    assert model.stem.conv.conv.weight.grad is not None
    assert model.encoder.blocks[0].attn.qkv.weight.grad is not None
    assert model.heads.state_head.net[2].weight.grad is not None


def test_hybrid_freeze_cnn() -> None:
    """Test freeze CNN backbone option."""
    config = HybridConfig(
        depth=32,
        d_model=64,
        n_layers=2,
        freeze_cnn=True,
    )
    model = HybridCNNViT(config=config)

    # Check CNN parameters have requires_grad=False
    for param in model.stem.parameters():
        assert not param.requires_grad
    for param in model.layer1.parameters():
        assert not param.requires_grad

    # ViT and heads parameters have requires_grad=True
    for param in model.encoder.parameters():
        assert param.requires_grad
    for param in model.heads.parameters():
        assert param.requires_grad


def test_hybrid_load_pretrained_cnn() -> None:
    """Test loading pretrained CNN3DClassifier weights into Hybrid model."""
    cnn = CNN3DClassifier(CNN3DConfig(in_channels=1, depth=32, base_channels=16))
    state_dict = cnn.state_dict()

    hybrid = HybridCNNViT(HybridConfig(depth=32, cnn_base_channels=16, d_model=64))
    hybrid.load_cnn_pretrained(state_dict)

    # Stem weights should match
    assert torch.allclose(hybrid.stem.conv.conv.weight, cnn.stem.conv.conv.weight)


def test_hybrid_parameter_count_report() -> None:
    """Test parameter count reporting."""
    model = HybridCNNViT(HybridConfig(depth=32, cnn_base_channels=16, d_model=64, n_layers=2))
    report = model.parameter_count_report()

    assert "cnn_backbone" in report
    assert "adapter" in report
    assert "vit_backbone" in report
    assert "heads" in report
    assert "total" in report
    assert report["total"] > 10000


def test_hybrid_model_registry() -> None:
    """Test that HybridCNNViT is registered in global model registry."""
    assert "hybrid_cnn_vit_v1" in model_registry.list_models()
    assert "HybridCNNViT" in model_registry.list_models()

    instance = model_registry.build("hybrid_cnn_vit_v1", depth=32, d_model=64, n_layers=1)
    assert isinstance(instance, HybridCNNViT)
