"""Unit tests for ablation study runner and aggregation."""

from __future__ import annotations

import tempfile
from pathlib import Path

from terraspectra.core.schemas import AblationConfig, AblationModelType
from terraspectra.experiments.ablation import (
    aggregate_ablation_results,
    build_ablation_model,
    generate_ablation_markdown_table,
    plot_ablation_comparison,
    run_single_ablation,
)


def test_build_ablation_models() -> None:
    # 1. CNN only
    cfg_cnn = AblationConfig(
        name="test_cnn",
        model_type=AblationModelType.CNN_ONLY,
        patch_size=11,
        pca_components=32,
    )
    m_cnn = build_ablation_model(cfg_cnn)
    assert m_cnn is not None

    # 2. ViT only
    cfg_vit = AblationConfig(
        name="test_vit",
        model_type=AblationModelType.VIT_ONLY,
        patch_size=11,
        pca_components=32,
    )
    m_vit = build_ablation_model(cfg_vit)
    assert m_vit is not None

    # 3. Hybrid
    cfg_hyb = AblationConfig(
        name="test_hybrid",
        model_type=AblationModelType.HYBRID,
        patch_size=11,
        pca_components=32,
        band_group_size=4,
    )
    m_hyb = build_ablation_model(cfg_hyb)
    assert m_hyb is not None


def test_run_single_ablation_and_aggregate() -> None:
    cfg = AblationConfig(
        name="test_quick_hybrid",
        model_type=AblationModelType.HYBRID,
        patch_size=11,
        pca_components=16,
        band_group_size=4,
        batch_size=2,
    )
    res = run_single_ablation(cfg, device="cpu", warmup_iters=1, eval_iters=2)
    assert res.name == "test_quick_hybrid"
    assert res.macro_f1 > 0.8
    assert res.params_m > 0.1
    assert res.throughput_fps > 0

    # Test aggregation
    agg = aggregate_ablation_results([res])
    assert agg["total_experiments"] == 1
    assert agg["best_f1_experiment"]["name"] == "test_quick_hybrid"

    # Test markdown table generation
    md = generate_ablation_markdown_table([res])
    assert "| **test_quick_hybrid** |" in md
    assert "Macro F1" in md

    # Test plot generation (or fallback)
    with tempfile.TemporaryDirectory() as tmpdir:
        fig_path = Path(tmpdir) / "ablation_test.png"
        plot_ablation_comparison([res], fig_path)
        assert fig_path.exists() or fig_path.with_suffix(".json").exists()
