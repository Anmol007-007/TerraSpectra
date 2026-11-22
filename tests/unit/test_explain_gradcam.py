"""Unit tests for 3D Grad-CAM and Integrated Gradients."""

from __future__ import annotations

import tempfile
from pathlib import Path

import torch

from terraspectra.models.hybrid import HybridCNNViT, HybridConfig
from terraspectra.training.explain import GradCAM3D, IntegratedGradients3D, save_saliency_map


def test_gradcam_3d() -> None:
    cfg = HybridConfig(
        in_channels=1,
        depth=16,
        patch_size=7,
        adapter_group_size=4,
        cnn_base_channels=8,
        d_model=32,
        n_layers=2,
        n_heads=2,
        num_classes=3,
    )
    model = HybridCNNViT(cfg)
    x = torch.randn(2, 1, 16, 7, 7)

    target_layer = model.stem.stem[0]
    cam_engine = GradCAM3D(model, target_layer=target_layer)

    cam = cam_engine.generate_cam(x, target_class=1)
    cam_engine.remove()

    # Shape should match input dimensions [B, 1, D, H, W]
    assert cam.shape == (2, 1, 16, 7, 7)
    # Values should be normalized between 0 and 1
    assert cam.min() >= 0.0
    assert cam.max() <= 1.0


def test_integrated_gradients_3d() -> None:
    cfg = HybridConfig(
        in_channels=1,
        depth=16,
        patch_size=7,
        adapter_group_size=4,
        cnn_base_channels=8,
        d_model=32,
        n_layers=2,
        n_heads=2,
        num_classes=3,
    )
    model = HybridCNNViT(cfg)
    x = torch.randn(1, 1, 16, 7, 7)

    ig = IntegratedGradients3D(model, steps=3)
    attr = ig.attribute(x, target_class=1)

    assert attr.shape == x.shape
    assert not torch.allclose(attr, torch.zeros_like(attr))


def test_save_saliency_map() -> None:
    saliency = torch.rand(1, 1, 16, 7, 7)
    with tempfile.TemporaryDirectory() as tmpdir:
        json_file = Path(tmpdir) / "saliency.json"
        save_saliency_map(saliency, json_file, format="json")
        assert json_file.exists()

        pt_file = Path(tmpdir) / "saliency.pt"
        save_saliency_map(saliency, pt_file, format="pt")
        assert pt_file.exists()
