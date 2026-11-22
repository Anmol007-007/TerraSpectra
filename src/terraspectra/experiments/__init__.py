"""Experiments and ablation study modules for TerraSpectra."""

from terraspectra.experiments.ablation import (
    aggregate_ablation_results,
    generate_ablation_markdown_table,
    plot_ablation_comparison,
    run_single_ablation,
)

__all__ = [
    "run_single_ablation",
    "aggregate_ablation_results",
    "generate_ablation_markdown_table",
    "plot_ablation_comparison",
]
