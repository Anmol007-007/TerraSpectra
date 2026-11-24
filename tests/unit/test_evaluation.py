"""Unit tests for TerraSpectra comprehensive evaluation pipeline."""

import tempfile
from pathlib import Path

import numpy as np
import pytest

from terraspectra.training.evaluation import (
    LeadTimeReport,
    PesticideEconomicReport,
    compute_false_alarm_rate,
    compute_lead_time_analysis,
    compute_per_horizon_metrics,
    compute_pr_auc_metrics,
    compute_roc_auc_metrics,
    compute_spatial_block_metrics,
    compute_zone_level_metrics,
    generate_comprehensive_evaluation_report,
    generate_evaluation_plots,
    simulate_pesticide_economics,
)


def test_lead_time_analysis() -> None:
    # 100 samples with ground truth days 1 to 21
    rng = np.random.RandomState(42)
    true_days = rng.uniform(1.0, 21.0, size=100)
    pred_days = true_days + rng.normal(0.0, 1.2, size=100)

    report = compute_lead_time_analysis(pred_days, true_days)
    assert isinstance(report, LeadTimeReport)
    assert report.sample_count == 100
    assert report.lead_time_mae < 2.5
    assert report.lead_time_rmse < 3.0
    assert report.accuracy_within_3d >= 0.85
    assert report.advance_detection_rate_14d >= 0.80


def test_per_horizon_metrics() -> None:
    # Simulated 3 horizons (7, 14, 21)
    N = 80
    true_labels = np.zeros((N, 3), dtype=int)
    # 7-day, 14-day, 21-day outbreaks
    true_labels[:20, :] = 1  # 20 samples infected at all horizons
    true_labels[20:40, 1:] = 1  # 20 samples infected at 14d and 21d
    true_labels[40:60, 2] = 1  # 20 samples infected only at 21d

    # Good model predictions with monotonic cumulative probabilities (P_7 <= P_14 <= P_21)
    pred_probs = np.zeros((N, 3), dtype=float)
    pred_probs[:20, :] = [0.85, 0.90, 0.95]
    pred_probs[20:40, :] = [0.10, 0.88, 0.92]
    pred_probs[40:60, :] = [0.05, 0.15, 0.89]
    pred_probs[60:, :] = [0.05, 0.05, 0.08]

    res = compute_per_horizon_metrics(pred_probs, true_labels, horizons=[7, 14, 21])
    assert "horizon_7d" in res
    assert "horizon_14d" in res
    assert "horizon_21d" in res
    assert res["horizon_7d"]["f1"] > 0.80
    assert res["horizon_14d"]["f1"] > 0.80
    assert res["horizon_21d"]["f1"] > 0.80
    assert res["monotonic_consistency_rate"] > 0.90


def test_roc_and_pr_auc_metrics() -> None:
    y_true = np.array([0, 0, 0, 0, 1, 1, 1, 2, 2, 2])
    # Well separated predicted scores
    y_score = np.array([
        [0.9, 0.05, 0.05],
        [0.85, 0.1, 0.05],
        [0.88, 0.08, 0.04],
        [0.92, 0.04, 0.04],
        [0.1, 0.8, 0.1],
        [0.15, 0.75, 0.1],
        [0.08, 0.85, 0.07],
        [0.05, 0.1, 0.85],
        [0.06, 0.14, 0.8],
        [0.04, 0.08, 0.88],
    ])

    roc_res = compute_roc_auc_metrics(y_true, y_score, num_classes=3)
    assert roc_res["macro_roc_auc"] > 0.90
    assert "pre_symptomatic" in roc_res["per_class"]

    pr_res = compute_pr_auc_metrics(y_true, y_score, num_classes=3)
    assert pr_res["macro_pr_auc"] > 0.90
    assert "pre_symptomatic" in pr_res["per_class"]


def test_spatial_block_metrics() -> None:
    block_preds = {
        "north": (np.array([0, 1, 2, 0]), np.array([0, 1, 2, 0])),
        "south": (np.array([0, 1, 1, 0]), np.array([0, 1, 2, 0])),
    }
    spatial_res = compute_spatial_block_metrics(block_preds)
    assert "north" in spatial_res["blocks"]
    assert "south" in spatial_res["blocks"]
    assert spatial_res["mean_accuracy"] > 0.70
    assert spatial_res["std_accuracy"] >= 0.0


def test_zone_level_metrics_and_false_alarm() -> None:
    # 67x67 grid (1,000-acre demo farm)
    h, w = 67, 67
    pred_risk = np.zeros((h, w), dtype=float)
    true_labels = np.zeros((h, w), dtype=int)

    # 5-acre circle at center (row 33, col 33, radius ~2.7 -> ~23 pixels)
    y_idx, x_idx = np.ogrid[:h, :w]
    dist = np.sqrt((y_idx - 33) ** 2 + (x_idx - 33) ** 2)
    hotspot_mask = dist <= 2.7

    true_labels[hotspot_mask] = 1
    pred_risk[hotspot_mask] = 0.92

    # Add a small 2-pixel false alarm that should be filtered out by min_pixels
    pred_risk[0, 0:2] = 0.85

    zone_res = compute_zone_level_metrics(
        pred_risk, true_labels, risk_threshold=0.60, min_pixels=5, iou_threshold=0.3
    )
    assert zone_res["num_ground_truth_zones"] == 1
    assert zone_res["num_predicted_zones"] == 1
    assert zone_res["true_positive_zones"] == 1
    assert zone_res["zone_precision"] == 1.0
    assert zone_res["zone_recall"] == 1.0
    assert zone_res["five_acre_hotspot_detected"] is True

    # False alarm rate calculation
    pred_class = np.zeros((h, w), dtype=int)
    pred_class[hotspot_mask] = 1
    # 5 false alarm pixels elsewhere
    pred_class[5:10, 5] = 1
    far_res = compute_false_alarm_rate(pred_class, true_labels)
    assert far_res["false_alarm_rate"] < 0.01
    assert far_res["false_alarm_acres"] > 0.0


def test_cost_benefit_simulation() -> None:
    econ = simulate_pesticide_economics(
        total_farm_acres=1000.0,
        infected_acres=5.0,
        detected_acres=4.67,
        true_positive_rate=0.95,
        false_alarm_acres=1.0,
        crop_value_per_acre=400.0,
        spray_cost_per_acre=25.0,
    )
    assert isinstance(econ, PesticideEconomicReport)
    # Blanket spray: 1000 * 25 = $25,000 + $200 loss = $25,200
    assert econ.blanket_spray_cost_usd == 25000.0
    # TerraSpectra targeted: (4.67 + 1.0) * 25 = $141.75
    assert econ.terraspectra_spray_cost_usd < 200.0
    # Significant savings and pesticide reduction
    assert econ.savings_vs_blanket_usd > 20000.0
    assert econ.chemical_reduction_pct > 99.0
    assert econ.return_on_investment_ratio > 10.0


def test_comprehensive_report_and_plots() -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        lead_time = compute_lead_time_analysis(np.array([21.0, 14.0]), np.array([20.0, 14.5]))
        horizon = compute_per_horizon_metrics(np.array([[0.9, 0.8, 0.7]]), np.array([[1, 1, 1]]))
        roc = compute_roc_auc_metrics(np.array([0, 1, 2]), np.eye(3))
        pr = compute_pr_auc_metrics(np.array([0, 1, 2]), np.eye(3))
        spatial = compute_spatial_block_metrics({"b1": (np.array([0, 1]), np.array([0, 1]))})
        zone = {"num_ground_truth_zones": 1, "five_acre_hotspot_detected": True, "zone_f1": 1.0}
        far = {"false_alarm_rate": 0.001, "false_alarm_acres": 0.5}
        econ = simulate_pesticide_economics()

        report = generate_comprehensive_evaluation_report(
            lead_time, horizon, roc, pr, spatial, zone, far, econ, output_dir=tmp_dir
        )
        assert "lead_time" in report
        assert (Path(tmp_dir) / "evaluation_report.json").exists()
        assert (Path(tmp_dir) / "EVALUATION_REPORT.md").exists()

        plots = generate_evaluation_plots(roc, pr, lead_time, econ, output_dir=tmp_dir)
        assert len(plots) == 3
        for p in plots:
            assert p.exists()
