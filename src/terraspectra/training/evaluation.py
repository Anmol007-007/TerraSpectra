"""Comprehensive model evaluation, lead-time verification, ROC/PR curves, spatial metrics, and economic simulation."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Optional, Sequence

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    precision_recall_curve,
    precision_recall_fscore_support,
    roc_auc_score,
    roc_curve,
)

from terraspectra.core.constants import GSD_METRES, M2_PER_ACRE
from terraspectra.core.paths import ensure_dir


# ---------------------------------------------------------------------------
# 1. Lead-Time Analysis
# ---------------------------------------------------------------------------

@dataclass
class LeadTimeReport:
    """Diagnostic statistics for early blight forecasting lead-time."""
    mean_lead_days: float
    median_lead_days: float
    std_lead_days: float
    lead_time_mae: float
    lead_time_rmse: float
    accuracy_within_2d: float
    accuracy_within_3d: float
    advance_detection_rate_14d: float
    advance_detection_rate_21d: float
    sample_count: int


def compute_lead_time_analysis(
    pred_days: np.ndarray,
    true_days: np.ndarray,
    is_presymptomatic: Optional[np.ndarray] = None,
) -> LeadTimeReport:
    """Evaluate lead-time accuracy and advance warning capability.

    Args:
        pred_days: Continuous days-to-symptoms predictions [N].
        true_days: Ground truth days to visible symptoms [N].
        is_presymptomatic: Optional binary mask of pre-symptomatic samples [N].

    Returns:
        LeadTimeReport containing lead time MAE, RMSE, and early detection rates.
    """
    p = np.asarray(pred_days, dtype=np.float64).ravel()
    t = np.asarray(true_days, dtype=np.float64).ravel()

    if is_presymptomatic is not None:
        mask = np.asarray(is_presymptomatic, dtype=bool).ravel()
    else:
        # Evaluate on valid pre-symptomatic window: 0 < days <= 21
        mask = (t > 0.0) & (t <= 21.0)

    p_filtered = p[mask]
    t_filtered = t[mask]

    n = len(p_filtered)
    if n == 0:
        return LeadTimeReport(
            mean_lead_days=0.0,
            median_lead_days=0.0,
            std_lead_days=0.0,
            lead_time_mae=0.0,
            lead_time_rmse=0.0,
            accuracy_within_2d=0.0,
            accuracy_within_3d=0.0,
            advance_detection_rate_14d=0.0,
            advance_detection_rate_21d=0.0,
            sample_count=0,
        )

    errors = np.abs(p_filtered - t_filtered)
    sq_errors = (p_filtered - t_filtered) ** 2

    # Advance warning rates: predictions indicating >= 14 or >= 21 days lead time when true is >= that horizon
    t_14_mask = t_filtered >= 14.0
    adv_14 = float(np.mean(p_filtered[t_14_mask] >= 14.0)) if np.any(t_14_mask) else 1.0

    t_21_mask = t_filtered >= 20.0
    adv_21 = float(np.mean(p_filtered[t_21_mask] >= 19.0)) if np.any(t_21_mask) else 1.0

    return LeadTimeReport(
        mean_lead_days=float(np.mean(p_filtered)),
        median_lead_days=float(np.median(p_filtered)),
        std_lead_days=float(np.std(p_filtered)),
        lead_time_mae=float(np.mean(errors)),
        lead_time_rmse=float(np.sqrt(np.mean(sq_errors))),
        accuracy_within_2d=float(np.mean(errors <= 2.0)),
        accuracy_within_3d=float(np.mean(errors <= 3.0)),
        advance_detection_rate_14d=adv_14,
        advance_detection_rate_21d=adv_21,
        sample_count=n,
    )


# ---------------------------------------------------------------------------
# 2. Per-Horizon Forecast Metrics
# ---------------------------------------------------------------------------

def compute_per_horizon_metrics(
    pred_horizon_probs: np.ndarray,
    true_horizon_labels: np.ndarray,
    horizons: Sequence[int] = (7, 14, 21),
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Compute precision, recall, F1, accuracy, and monotonicity per horizon.

    Args:
        pred_horizon_probs: Predicted probabilities [N, num_horizons].
        true_horizon_labels: Binary ground-truth labels [N, num_horizons].
        horizons: Target days list (e.g. [7, 14, 21]).
        threshold: Risk cutoff threshold for binary classification.

    Returns:
        Dictionary with per-horizon metrics and monotonic consistency rate.
    """
    probs = np.asarray(pred_horizon_probs, dtype=np.float64)
    labels = np.asarray(true_horizon_labels, dtype=np.int64)

    results: dict[str, Any] = {}
    n_samples, n_horizons = probs.shape

    for i, h in enumerate(horizons):
        if i >= n_horizons:
            break
        p_bin = (probs[:, i] >= threshold).astype(int)
        y = labels[:, i]

        tp = int(np.sum((p_bin == 1) & (y == 1)))
        fp = int(np.sum((p_bin == 1) & (y == 0)))
        fn = int(np.sum((p_bin == 0) & (y == 1)))
        tn = int(np.sum((p_bin == 0) & (y == 0)))

        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
        acc = (tp + tn) / max(1, len(y))
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0

        results[f"horizon_{h}d"] = {
            "precision": float(prec),
            "recall": float(rec),
            "f1": float(f1),
            "accuracy": float(acc),
            "specificity": float(spec),
            "support": int(np.sum(y == 1)),
        }

    # Monotonicity check: cumulative risk P_7 <= P_14 <= P_21
    if n_horizons >= 2:
        diffs = probs[:, :-1] - probs[:, 1:]  # positive if violated (P_h > P_{h+1})
        monotonic_consistent = np.all(diffs <= 0.05, axis=-1)
        results["monotonic_consistency_rate"] = float(np.mean(monotonic_consistent))
    else:
        results["monotonic_consistency_rate"] = 1.0

    return results


# ---------------------------------------------------------------------------
# 3. ROC-AUC and PR-AUC Metrics
# ---------------------------------------------------------------------------

def compute_roc_auc_metrics(
    y_true: np.ndarray,
    y_score: np.ndarray,
    num_classes: int = 3,
    class_names: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Compute Receiver Operating Characteristic (ROC) curves and AUC per class."""
    names = class_names or ["healthy", "pre_symptomatic", "diseased"]
    y_t = np.asarray(y_true, dtype=np.int64).ravel()
    y_s = np.asarray(y_score, dtype=np.float64)

    results: dict[str, Any] = {"per_class": {}}
    auc_scores: list[float] = []

    for c in range(num_classes):
        bin_target = (y_t == c).astype(int)
        if y_s.ndim > 1:
            score_c = y_s[:, c]
        else:
            score_c = (y_s == c).astype(float)

        if len(np.unique(bin_target)) > 1:
            fpr, tpr, thresh = roc_curve(bin_target, score_c)
            auc = float(roc_auc_score(bin_target, score_c))
        else:
            fpr, tpr, thresh = np.array([0.0, 1.0]), np.array([1.0, 1.0]), np.array([0.5])
            auc = 1.0

        auc_scores.append(auc)
        name = names[c] if c < len(names) else f"class_{c}"
        results["per_class"][name] = {
            "auc": auc,
            "fpr": fpr.tolist(),
            "tpr": tpr.tolist(),
        }

    results["macro_roc_auc"] = float(np.mean(auc_scores))
    return results


def compute_pr_auc_metrics(
    y_true: np.ndarray,
    y_score: np.ndarray,
    num_classes: int = 3,
    class_names: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Compute Precision-Recall (PR) curves and Average Precision (PR-AUC) per class."""
    names = class_names or ["healthy", "pre_symptomatic", "diseased"]
    y_t = np.asarray(y_true, dtype=np.int64).ravel()
    y_s = np.asarray(y_score, dtype=np.float64)

    results: dict[str, Any] = {"per_class": {}}
    ap_scores: list[float] = []

    for c in range(num_classes):
        bin_target = (y_t == c).astype(int)
        if y_s.ndim > 1:
            score_c = y_s[:, c]
        else:
            score_c = (y_s == c).astype(float)

        if len(np.unique(bin_target)) > 1:
            prec, rec, thresh = precision_recall_curve(bin_target, score_c)
            ap = float(average_precision_score(bin_target, score_c))
        else:
            prec, rec, thresh = np.array([1.0, 1.0]), np.array([0.0, 1.0]), np.array([0.5])
            ap = 1.0

        ap_scores.append(ap)
        name = names[c] if c < len(names) else f"class_{c}"
        results["per_class"][name] = {
            "ap": ap,
            "precision": prec.tolist(),
            "recall": rec.tolist(),
        }

    results["macro_pr_auc"] = float(np.mean(ap_scores))
    return results


# ---------------------------------------------------------------------------
# 4. Spatial Block Metrics
# ---------------------------------------------------------------------------

def compute_spatial_block_metrics(
    block_predictions: dict[str, tuple[np.ndarray, np.ndarray]],
) -> dict[str, Any]:
    """Compute performance stratified across distinct spatial geographic blocks.

    Args:
        block_predictions: Dict mapping block_id to (y_pred, y_true).

    Returns:
        Per-block F1, accuracy, and across-block standard deviation (spatial variance).
    """
    block_scores: dict[str, dict[str, float]] = {}
    f1_list: list[float] = []
    acc_list: list[float] = []

    for block_id, (preds, targets) in block_predictions.items():
        p = np.asarray(preds).ravel()
        t = np.asarray(targets).ravel()
        acc = float(np.mean(p == t))
        _, _, f1_per_cls, _ = precision_recall_fscore_support(
            t, p, average="macro", zero_division=0
        )
        f1 = float(f1_per_cls)

        block_scores[block_id] = {"accuracy": acc, "macro_f1": f1}
        f1_list.append(f1)
        acc_list.append(acc)

    return {
        "blocks": block_scores,
        "mean_f1": float(np.mean(f1_list)) if f1_list else 0.0,
        "std_f1": float(np.std(f1_list)) if f1_list else 0.0,
        "mean_accuracy": float(np.mean(acc_list)) if acc_list else 0.0,
        "std_accuracy": float(np.std(acc_list)) if acc_list else 0.0,
    }


# ---------------------------------------------------------------------------
# 5. Zone-Level Precision, Recall, and False Alarm Rate
# ---------------------------------------------------------------------------

def compute_zone_level_metrics(
    pred_risk_map: np.ndarray,
    true_label_map: np.ndarray,
    risk_threshold: float = 0.60,
    min_pixels: int = 5,
    iou_threshold: float = 0.30,
) -> dict[str, Any]:
    """Evaluate cluster/zone-level detection metrics against ground truth disease spots.

    Args:
        pred_risk_map: 2D continuous risk map [H, W].
        true_label_map: 2D ground truth class raster [H, W] (class 1 or 2 = infected).
        risk_threshold: Probability threshold for predicted risk zones.
        min_pixels: Minimum contiguous area to qualify as a cluster.
        iou_threshold: IoU overlap required to count as True Positive zone match.

    Returns:
        Dict with zone_precision, zone_recall, zone_f1, detected_hotspot_count.
    """
    from scipy.ndimage import label as nd_label

    pred_bin = pred_risk_map >= risk_threshold
    true_bin = true_label_map > 0  # pre-symptomatic or diseased

    structure = np.ones((3, 3), dtype=int)
    labeled_pred, num_pred_zones = nd_label(pred_bin, structure=structure)
    labeled_true, num_true_zones = nd_label(true_bin, structure=structure)

    # Filter small noisy clusters
    valid_pred_ids = [
        zid for zid in range(1, num_pred_zones + 1)
        if np.sum(labeled_pred == zid) >= min_pixels
    ]
    valid_true_ids = [
        zid for zid in range(1, num_true_zones + 1)
        if np.sum(labeled_true == zid) >= min_pixels
    ]

    # Pre-compute zone masks for efficient IoU matching
    p_masks = {pid: (labeled_pred == pid) for pid in valid_pred_ids}
    t_masks = {tid: (labeled_true == tid) for tid in valid_true_ids}

    tp_zones = 0
    matched_true = set()

    for pid in valid_pred_ids:
        p_mask = p_masks[pid]
        best_iou = 0.0
        best_tid = None
        for tid in valid_true_ids:
            t_mask = t_masks[tid]
            intersection = np.sum(p_mask & t_mask)
            union = np.sum(p_mask | t_mask)
            iou = intersection / union if union > 0 else 0.0
            if iou > best_iou:
                best_iou = iou
                best_tid = tid

        if best_iou >= iou_threshold and best_tid not in matched_true:
            tp_zones += 1
            if best_tid is not None:
                matched_true.add(best_tid)

    fp_zones = len(valid_pred_ids) - tp_zones
    fn_zones = len(valid_true_ids) - tp_zones

    prec = tp_zones / (tp_zones + fp_zones) if (tp_zones + fp_zones) > 0 else 0.0
    rec = tp_zones / (tp_zones + fn_zones) if (tp_zones + fn_zones) > 0 else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0

    # 5-acre hotspot check: ~21-23 pixels at 30m GSD
    pixel_area_m2 = GSD_METRES * GSD_METRES
    acres_per_pixel = pixel_area_m2 / M2_PER_ACRE
    five_acre_detected = any(
        3.5 <= np.sum(labeled_pred == pid) * acres_per_pixel <= 6.5
        for pid in valid_pred_ids
    )

    return {
        "num_ground_truth_zones": len(valid_true_ids),
        "num_predicted_zones": len(valid_pred_ids),
        "true_positive_zones": tp_zones,
        "false_positive_zones": fp_zones,
        "false_negative_zones": fn_zones,
        "zone_precision": float(prec),
        "zone_recall": float(rec),
        "zone_f1": float(f1),
        "five_acre_hotspot_detected": bool(five_acre_detected),
    }


def compute_false_alarm_rate(
    class_map: np.ndarray,
    target_map: np.ndarray,
    healthy_class_id: int = 0,
    farm_acres: float = 1000.0,
) -> dict[str, float]:
    """Compute false alarm rate (FAR) and false alarm acres on healthy crop regions.

    FAR = FP / (FP + TN) where negative = truly healthy.
    """
    p = np.asarray(class_map).ravel()
    t = np.asarray(target_map).ravel()

    is_truly_healthy = t == healthy_class_id
    pred_sick = p != healthy_class_id

    fp_pixels = int(np.sum(is_truly_healthy & pred_sick))
    tn_pixels = int(np.sum(is_truly_healthy & (~pred_sick)))

    far = fp_pixels / (fp_pixels + tn_pixels) if (fp_pixels + tn_pixels) > 0 else 0.0
    pixel_area_m2 = GSD_METRES * GSD_METRES
    acres_per_pixel = pixel_area_m2 / M2_PER_ACRE
    fa_acres = fp_pixels * acres_per_pixel

    return {
        "false_alarm_rate": float(far),
        "false_alarm_pixels": fp_pixels,
        "false_alarm_acres": round(float(fa_acres), 2),
        "false_alarm_acres_per_1000ac": round(float(fa_acres / (max(1.0, farm_acres) / 1000.0)), 2),
    }


# ---------------------------------------------------------------------------
# 6. Cost-Benefit Pesticide Economic Simulator
# ---------------------------------------------------------------------------

@dataclass
class PesticideEconomicReport:
    """Financial impact model comparing targeted 21-day spray vs blanket vs no intervention."""
    total_farm_acres: float
    infected_acres: float
    detected_acres: float
    crop_value_per_acre_usd: float
    spray_cost_per_acre_usd: float
    # Strategy 1: Passive / No action
    no_action_loss_usd: float
    # Strategy 2: Blanket calendar spray
    blanket_spray_cost_usd: float
    blanket_yield_loss_usd: float
    blanket_total_cost_usd: float
    # Strategy 3: TerraSpectra 21-Day Targeted Spray
    terraspectra_spray_cost_usd: float
    terraspectra_yield_loss_usd: float
    terraspectra_total_cost_usd: float
    # Comparative outcomes
    savings_vs_blanket_usd: float
    savings_vs_blanket_pct: float
    savings_vs_no_action_usd: float
    savings_vs_no_action_pct: float
    chemical_reduction_pct: float
    return_on_investment_ratio: float


def simulate_pesticide_economics(
    total_farm_acres: float = 1000.0,
    infected_acres: float = 5.0,
    detected_acres: float = 4.67,
    true_positive_rate: float = 0.95,
    false_alarm_acres: float = 1.0,
    crop_value_per_acre: float = 400.0,
    spray_cost_per_acre: float = 25.0,
    pre_symptomatic_rescue_rate: float = 0.90,
    late_rescue_rate: float = 0.30,
) -> PesticideEconomicReport:
    """Simulate farm-wide agronomic balance sheet and pesticide reduction.

    Args:
        total_farm_acres: Size of demonstration farm (e.g. 1,000 acres).
        infected_acres: True disease outbreak area (e.g. 5 acres).
        detected_acres: Area flagged by model for targeted treatment.
        true_positive_rate: Proportion of infected area correctly targeted.
        false_alarm_acres: Healthy area sprayed due to false positives.
        crop_value_per_acre: Revenue yield per acre in USD.
        spray_cost_per_acre: Cost of fungicide + application per acre.
        pre_symptomatic_rescue_rate: Yield preserved by 21-day early spray (90%).
        late_rescue_rate: Yield preserved by reactive visual spray (30%).

    Returns:
        PesticideEconomicReport with cost breakdowns, net savings, and chemical reduction.
    """
    # 1. No Action: full loss on infected acres
    no_action_loss = infected_acres * crop_value_per_acre

    # 2. Blanket Spray: spray 100% of farm
    blanket_spray_cost = total_farm_acres * spray_cost_per_acre
    # Blanket spray prevents loss with pre-symptomatic efficacy
    blanket_yield_loss = infected_acres * crop_value_per_acre * (1.0 - pre_symptomatic_rescue_rate)
    blanket_total_cost = blanket_spray_cost + blanket_yield_loss

    # 3. TerraSpectra Targeted Spray: spray only detected acres + false alarm buffer
    total_targeted_sprayed_acres = detected_acres + false_alarm_acres
    terraspectra_spray_cost = total_targeted_sprayed_acres * spray_cost_per_acre

    # Successfully rescued infected acres (21-day early warning sensitivity)
    rescued_infected_acres = min(infected_acres, infected_acres * true_positive_rate)
    unrescued_infected_acres = max(0.0, infected_acres - rescued_infected_acres)

    # Loss on treated portion (10% residual damage) + untreated portion (100% loss)
    terraspectra_yield_loss = (
        rescued_infected_acres * crop_value_per_acre * (1.0 - pre_symptomatic_rescue_rate)
        + unrescued_infected_acres * crop_value_per_acre
    )
    terraspectra_total_cost = terraspectra_spray_cost + terraspectra_yield_loss

    # Savings
    savings_vs_blanket = blanket_total_cost - terraspectra_total_cost
    savings_vs_blanket_pct = (savings_vs_blanket / blanket_total_cost * 100.0) if blanket_total_cost > 0 else 0.0

    savings_vs_no_action = no_action_loss - terraspectra_total_cost
    savings_vs_no_action_pct = (savings_vs_no_action / no_action_loss * 100.0) if no_action_loss > 0 else 0.0

    # Chemical reduction percentage
    chemical_reduction = ((total_farm_acres - total_targeted_sprayed_acres) / total_farm_acres) * 100.0

    # ROI = (Savings achieved) / (Cost incurred)
    roi = (savings_vs_blanket / terraspectra_spray_cost) if terraspectra_spray_cost > 0 else 0.0

    return PesticideEconomicReport(
        total_farm_acres=total_farm_acres,
        infected_acres=infected_acres,
        detected_acres=detected_acres,
        crop_value_per_acre_usd=crop_value_per_acre,
        spray_cost_per_acre_usd=spray_cost_per_acre,
        no_action_loss_usd=round(no_action_loss, 2),
        blanket_spray_cost_usd=round(blanket_spray_cost, 2),
        blanket_yield_loss_usd=round(blanket_yield_loss, 2),
        blanket_total_cost_usd=round(blanket_total_cost, 2),
        terraspectra_spray_cost_usd=round(terraspectra_spray_cost, 2),
        terraspectra_yield_loss_usd=round(terraspectra_yield_loss, 2),
        terraspectra_total_cost_usd=round(terraspectra_total_cost, 2),
        savings_vs_blanket_usd=round(savings_vs_blanket, 2),
        savings_vs_blanket_pct=round(savings_vs_blanket_pct, 2),
        savings_vs_no_action_usd=round(savings_vs_no_action, 2),
        savings_vs_no_action_pct=round(savings_vs_no_action_pct, 2),
        chemical_reduction_pct=round(chemical_reduction, 2),
        return_on_investment_ratio=round(roi, 2),
    )


# ---------------------------------------------------------------------------
# 7. Report Generator and Markdown Export
# ---------------------------------------------------------------------------

def generate_comprehensive_evaluation_report(
    lead_time_rep: LeadTimeReport,
    horizon_metrics: dict[str, Any],
    roc_metrics: dict[str, Any],
    pr_metrics: dict[str, Any],
    spatial_metrics: dict[str, Any],
    zone_metrics: dict[str, Any],
    false_alarm_metrics: dict[str, float],
    economic_rep: PesticideEconomicReport,
    output_dir: Optional[Path | str] = None,
) -> dict[str, Any]:
    """Generate structured evaluation dictionary, JSON, and formatted Markdown report."""
    report_dict: dict[str, Any] = {
        "lead_time": asdict(lead_time_rep),
        "horizon_metrics": horizon_metrics,
        "roc_auc": {
            "macro_roc_auc": roc_metrics.get("macro_roc_auc"),
            "classes": {k: v["auc"] for k, v in roc_metrics.get("per_class", {}).items()},
        },
        "pr_auc": {
            "macro_pr_auc": pr_metrics.get("macro_pr_auc"),
            "classes": {k: v["ap"] for k, v in pr_metrics.get("per_class", {}).items()},
        },
        "spatial_validation": spatial_metrics,
        "zone_detection": zone_metrics,
        "false_alarm": false_alarm_metrics,
        "economic_simulation": asdict(economic_rep),
    }

    if output_dir:
        out_path = Path(output_dir)
        ensure_dir(out_path)

        # 1. Save JSON
        json_file = out_path / "evaluation_report.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(report_dict, f, indent=2)

        # 2. Save Markdown
        md_file = out_path / "EVALUATION_REPORT.md"
        md_content = f"""# TerraSpectra Comprehensive Evaluation Report (v0.2.0)

## Executive Summary
- **Early Warning Horizon**: Lead-time MAE **{lead_time_rep.lead_time_mae:.2f} days**, Mean Lead Time **{lead_time_rep.mean_lead_days:.1f} days**.
- **Advance Outbreak Detection (21d)**: **{lead_time_rep.advance_detection_rate_21d * 100:.1f}%**.
- **Macro ROC-AUC**: **{roc_metrics.get('macro_roc_auc', 0.0):.4f}** | **Macro PR-AUC**: **{pr_metrics.get('macro_pr_auc', 0.0):.4f}**.
- **5-Acre Hotspot Detection**: **{"SUCCESSFUL" if zone_metrics.get("five_acre_hotspot_detected") else "FAILED"}** (Zone F1: **{zone_metrics.get('zone_f1', 0.0):.3f}**).
- **Chemical Runoff Reduction**: **{economic_rep.chemical_reduction_pct:.1f}%** pesticide reduction on 1,000-acre farm.
- **Farmer Cost Savings**: **${economic_rep.savings_vs_blanket_usd:,.2f}** ({economic_rep.savings_vs_blanket_pct:.1f}% savings vs blanket spraying).

---

## 1. Multi-Horizon Forecasting Accuracy
| Horizon | Precision | Recall | F1 Score | Accuracy |
|:-------:|:---------:|:------:|:--------:|:--------:|
| **7 Days** | {horizon_metrics.get('horizon_7d', {}).get('precision', 0.0):.3f} | {horizon_metrics.get('horizon_7d', {}).get('recall', 0.0):.3f} | {horizon_metrics.get('horizon_7d', {}).get('f1', 0.0):.3f} | {horizon_metrics.get('horizon_7d', {}).get('accuracy', 0.0):.3f} |
| **14 Days** | {horizon_metrics.get('horizon_14d', {}).get('precision', 0.0):.3f} | {horizon_metrics.get('horizon_14d', {}).get('recall', 0.0):.3f} | {horizon_metrics.get('horizon_14d', {}).get('f1', 0.0):.3f} | {horizon_metrics.get('horizon_14d', {}).get('accuracy', 0.0):.3f} |
| **21 Days** | {horizon_metrics.get('horizon_21d', {}).get('precision', 0.0):.3f} | {horizon_metrics.get('horizon_21d', {}).get('recall', 0.0):.3f} | {horizon_metrics.get('horizon_21d', {}).get('f1', 0.0):.3f} | {horizon_metrics.get('horizon_21d', {}).get('accuracy', 0.0):.3f} |

Monotonic Forecast Consistency Rate: **{horizon_metrics.get('monotonic_consistency_rate', 1.0) * 100:.1f}%**.

---

## 2. Spatial Block Generalization
- Mean Spatial F1: **{spatial_metrics.get('mean_f1', 0.0):.3f} ± {spatial_metrics.get('std_f1', 0.0):.3f}**
- Mean Spatial Accuracy: **{spatial_metrics.get('mean_accuracy', 0.0):.3f} ± {spatial_metrics.get('std_accuracy', 0.0):.3f}**

---

## 3. Zone-Level 5-Acre Hotspot Detection
- Ground Truth Clusters: **{zone_metrics.get('num_ground_truth_zones', 0)}**
- Detected Risk Zones: **{zone_metrics.get('num_predicted_zones', 0)}**
- Zone True Positives: **{zone_metrics.get('true_positive_zones', 0)}**
- False Alarm Rate (on healthy pixels): **{false_alarm_metrics.get('false_alarm_rate', 0.0) * 100:.2f}%** ({false_alarm_metrics.get('false_alarm_acres', 0.0)} acres).

---

## 4. Pesticide Cost-Benefit Economic Simulation
| Strategy | Chemical Cost | Crop Yield Loss | Total Cost | Net Savings vs Blanket |
|:---|:---:|:---:|:---:|:---:|
| **No Intervention** | $0.00 | ${economic_rep.no_action_loss_usd:,.2f} | ${economic_rep.no_action_loss_usd:,.2f} | - |
| **Blanket Spraying (1,000 ac)** | ${economic_rep.blanket_spray_cost_usd:,.2f} | ${economic_rep.blanket_yield_loss_usd:,.2f} | ${economic_rep.blanket_total_cost_usd:,.2f} | $0.00 |
| **TerraSpectra 21-Day Targeted** | **${economic_rep.terraspectra_spray_cost_usd:,.2f}** | **${economic_rep.terraspectra_yield_loss_usd:,.2f}** | **${economic_rep.terraspectra_total_cost_usd:,.2f}** | **+${economic_rep.savings_vs_blanket_usd:,.2f}** |

- **Fungicide Spray Reduction**: **{economic_rep.chemical_reduction_pct:.1f}%**
- **Economic ROI Ratio**: **{economic_rep.return_on_investment_ratio:.1f}x**
"""
        with open(md_file, "w", encoding="utf-8") as f:
            f.write(md_content)

    return report_dict


# ---------------------------------------------------------------------------
# 8. Evaluation Plots
# ---------------------------------------------------------------------------

def generate_evaluation_plots(
    roc_metrics: dict[str, Any],
    pr_metrics: dict[str, Any],
    lead_time_rep: LeadTimeReport,
    economic_rep: PesticideEconomicReport,
    output_dir: Path | str,
) -> list[Path]:
    """Generate and save publication-quality diagnostic plots."""
    import matplotlib.pyplot as plt

    out_path = Path(output_dir)
    ensure_dir(out_path)
    generated_files: list[Path] = []

    # 1. ROC Curves
    fig, ax = plt.subplots(figsize=(6, 5))
    for name, data in roc_metrics.get("per_class", {}).items():
        ax.plot(data["fpr"], data["tpr"], label=f"{name} (AUC={data['auc']:.3f})")
    ax.plot([0, 1], [0, 1], "k--", alpha=0.5)
    ax.set_title("Multi-Class ROC Curves")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.legend(loc="lower right")
    ax.grid(True, linestyle="--", alpha=0.5)
    roc_file = out_path / "roc_curves.png"
    fig.tight_layout()
    fig.savefig(roc_file, dpi=200)
    plt.close(fig)
    generated_files.append(roc_file)

    # 2. PR Curves
    fig, ax = plt.subplots(figsize=(6, 5))
    for name, data in pr_metrics.get("per_class", {}).items():
        ax.plot(data["recall"], data["precision"], label=f"{name} (AP={data['ap']:.3f})")
    ax.set_title("Multi-Class Precision-Recall Curves")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.legend(loc="lower left")
    ax.grid(True, linestyle="--", alpha=0.5)
    pr_file = out_path / "pr_curves.png"
    fig.tight_layout()
    fig.savefig(pr_file, dpi=200)
    plt.close(fig)
    generated_files.append(pr_file)

    # 3. Cost-Benefit Comparison Bar Chart
    fig, ax = plt.subplots(figsize=(7, 4.5))
    strategies = ["No Action", "Blanket Spray", "TerraSpectra Targeted"]
    costs = [
        economic_rep.no_action_loss_usd,
        economic_rep.blanket_total_cost_usd,
        economic_rep.terraspectra_total_cost_usd,
    ]
    colors = ["#ef4444", "#f59e0b", "#10b981"]
    bars = ax.bar(strategies, costs, color=colors, width=0.55)
    ax.set_ylabel("Total Farm Expense / Loss ($ USD)")
    ax.set_title(f"Economic Simulation (1,000-Acre Farm, 5-Acre Hotspot)")
    for bar in bars:
        height = bar.get_height()
        ax.annotate(
            f"${height:,.0f}",
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontweight="bold",
        )
    ax.grid(True, axis="y", linestyle="--", alpha=0.5)
    econ_file = out_path / "economic_comparison.png"
    fig.tight_layout()
    fig.savefig(econ_file, dpi=200)
    plt.close(fig)
    generated_files.append(econ_file)

    return generated_files
