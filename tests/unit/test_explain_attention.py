"""Unit tests for attention rollout and explainability extraction."""

from __future__ import annotations

import tempfile
from pathlib import Path

import torch

from terraspectra.models.hybrid import HybridCNNViT, HybridConfig
from terraspectra.training.explain import (
    attention_rollout,
    compute_band_importance,
    extract_model_attentions,
    get_top_k_bands,
    plot_spectral_attention_heatmap,
    plot_wavelength_importance,
    save_importance_to_json,
)


def test_attention_rollout_properties() -> None:
    # 3 layers of attention matrices: [B=2, H=4, S=5, S=5]
    b, h, s = 2, 4, 5
    torch.manual_seed(42)
    attns = [torch.softmax(torch.randn(b, h, s, s), dim=-1) for _ in range(3)]

    rollout = attention_rollout(attns, discard_ratio=0.1, head_fusion="mean")
    assert rollout.shape == (b, s, s)

    # Each row of rollout should sum to approximately 1.0 (probability distribution)
    row_sums = rollout.sum(dim=-1)
    assert torch.allclose(row_sums, torch.ones_like(row_sums), atol=1e-3)


def test_compute_band_importance() -> None:
    b, s = 2, 9  # 1 CLS + 8 patch tokens
    rollout = torch.ones(b, s, s) / s

    band_records = compute_band_importance(
        rollout_matrix=rollout,
        total_bands=32,
        group_size=4,
    )

    assert len(band_records) == 32
    assert "wavelength_nm" in band_records[0]
    assert "importance" in band_records[0]
    assert "biomarker" in band_records[0]

    # Check top-k ranking
    top_3 = get_top_k_bands(band_records, k=3)
    assert len(top_3) == 3
    assert top_3[0]["importance"] >= top_3[1]["importance"]


def test_extract_model_attentions() -> None:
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

    attentions = extract_model_attentions(model, x)
    assert len(attentions) >= 1
    assert attentions[0].shape[0] == 2  # batch size


def test_save_and_plot_importance() -> None:
    records = [
        {"band_index": 0, "wavelength_nm": 680.0, "importance": 0.5, "biomarker": "chlorophyll_red_edge", "category": "Red Edge"},
        {"band_index": 1, "wavelength_nm": 705.0, "importance": 0.5, "biomarker": "chlorophyll_red_edge", "category": "Red Edge"},
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        json_file = Path(tmpdir) / "test_importance.json"
        save_importance_to_json(records, json_file)
        assert json_file.exists()

        fig_file = Path(tmpdir) / "test_wl.png"
        plot_wavelength_importance(records, fig_file)
        assert fig_file.exists() or fig_file.with_suffix(".json").exists()

        heat_file = Path(tmpdir) / "test_heat.png"
        plot_spectral_attention_heatmap(torch.eye(5), heat_file)
        assert heat_file.exists() or heat_file.with_suffix(".json").exists()
