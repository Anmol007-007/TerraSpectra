"""Evaluation metrics for hyperspectral crop disease classification and multi-task learning.

Includes Confusion Matrix, Precision, Recall, Per-Class F1, Macro-F1,
Mean Intersection-over-Union (mIoU), RegressionMetrics (MAE, RMSE, R2), and MultiTaskMetricCollection.
"""

from __future__ import annotations

import math
from typing import Any, Optional

import torch
from torch import Tensor


class ConfusionMatrix:
    """Confusion matrix metric accumulating multiclass predictions and targets."""

    def __init__(self, num_classes: int = 3) -> None:
        self.num_classes = num_classes
        self.matrix = torch.zeros((num_classes, num_classes), dtype=torch.int64)

    def reset(self) -> None:
        """Reset accumulated confusion matrix."""
        self.matrix.zero_()

    def update(self, preds: Tensor, targets: Tensor) -> None:
        """Accumulate a batch of predictions and ground truth targets.

        Args:
            preds: Predicted class labels [B] or logits [B, C].
            targets: Target class labels [B].
        """
        if preds.ndim > 1:
            preds = preds.argmax(dim=-1)
        preds = preds.detach().cpu().to(torch.int64)
        targets = targets.detach().cpu().to(torch.int64)

        for t, p in zip(targets.view(-1), preds.view(-1)):
            if 0 <= t < self.num_classes and 0 <= p < self.num_classes:
                self.matrix[t, p] += 1

    def compute(self) -> Tensor:
        """Return the confusion matrix [num_classes, num_classes]."""
        return self.matrix.clone()


class RegressionMetrics:
    """Computes Mean Absolute Error (MAE), Root Mean Squared Error (RMSE), and R²."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.total_abs_error = 0.0
        self.total_sq_error = 0.0
        self.total_samples = 0
        self.sum_targets = 0.0
        self.sum_targets_sq = 0.0

    def update(self, preds: Tensor, targets: Tensor) -> None:
        """Update regression errors with new batch."""
        p = preds.detach().cpu().view(-1).to(torch.float64)
        t = targets.detach().cpu().view(-1).to(torch.float64)
        n = p.numel()
        if n == 0:
            return

        diff = p - t
        self.total_abs_error += float(torch.sum(torch.abs(diff)).item())
        self.total_sq_error += float(torch.sum(diff ** 2).item())
        self.sum_targets += float(torch.sum(t).item())
        self.sum_targets_sq += float(torch.sum(t ** 2).item())
        self.total_samples += n

    def compute(self) -> dict[str, float]:
        if self.total_samples == 0:
            return {"mae": 0.0, "rmse": 0.0, "r2": 0.0}

        mae = self.total_abs_error / self.total_samples
        rmse = math.sqrt(self.total_sq_error / self.total_samples)

        # R² score calculation
        mean_t = self.sum_targets / self.total_samples
        ss_tot = self.sum_targets_sq - (self.total_samples * (mean_t ** 2))
        ss_res = self.total_sq_error
        r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-8 else 0.0

        return {"mae": float(mae), "rmse": float(rmse), "r2": float(r2)}


class MetricCollection:
    """Aggregates and computes complete multiclass diagnostic metrics."""

    def __init__(self, num_classes: int = 3, class_names: Optional[list[str]] = None) -> None:
        self.num_classes = num_classes
        self.class_names = class_names or [f"class_{i}" for i in range(num_classes)]
        self.cm = ConfusionMatrix(num_classes=num_classes)
        self.total_samples = 0
        self.correct_samples = 0

    def reset(self) -> None:
        """Reset all metric states."""
        self.cm.reset()
        self.total_samples = 0
        self.correct_samples = 0

    def update(self, preds: Tensor, targets: Tensor) -> None:
        """Update metrics with new batch."""
        if preds.ndim > 1:
            preds = preds.argmax(dim=-1)
        preds_cpu = preds.detach().cpu()
        targets_cpu = targets.detach().cpu()

        self.cm.update(preds_cpu, targets_cpu)
        self.total_samples += targets_cpu.numel()
        self.correct_samples += int((preds_cpu == targets_cpu).sum().item())

    def compute(self) -> dict[str, Any]:
        """Compute all classification metrics from accumulated predictions."""
        cm = self.cm.compute()
        precisions: list[float] = []
        recalls: list[float] = []
        f1_scores: list[float] = []
        ious: list[float] = []

        for i in range(self.num_classes):
            tp = float(cm[i, i].item())
            fp = float(cm[:, i].sum().item() - tp)
            fn = float(cm[i, :].sum().item() - tp)

            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = (
                2.0 * precision * recall / (precision + recall)
                if (precision + recall) > 0
                else 0.0
            )
            iou = tp / (tp + fp + fn) if (tp + fp + fn) > 0 else 0.0

            precisions.append(precision)
            recalls.append(recall)
            f1_scores.append(f1)
            ious.append(iou)

        acc = (
            float(self.correct_samples) / float(self.total_samples)
            if self.total_samples > 0
            else 0.0
        )
        macro_prec = sum(precisions) / self.num_classes
        macro_rec = sum(recalls) / self.num_classes
        macro_f1_val = sum(f1_scores) / self.num_classes
        miou = sum(ious) / self.num_classes

        res: dict[str, Any] = {
            "accuracy": acc,
            "macro_precision": macro_prec,
            "macro_recall": macro_rec,
            "macro_f1": macro_f1_val,
            "mIoU": miou,
            "confusion_matrix": cm.numpy(),
        }

        for i, name in enumerate(self.class_names):
            res[f"precision_{name}"] = precisions[i]
            res[f"recall_{name}"] = recalls[i]
            res[f"f1_{name}"] = f1_scores[i]
            res[f"iou_{name}"] = ious[i]

        return res


class MultiTaskMetricCollection:
    """Aggregates multi-task classification and regression metrics for HybridCNNViT."""

    def __init__(self, num_classes: int = 3) -> None:
        self.classification_metrics = MetricCollection(num_classes=num_classes)
        self.severity_metrics = RegressionMetrics()
        self.days_metrics = RegressionMetrics()

    def reset(self) -> None:
        self.classification_metrics.reset()
        self.severity_metrics.reset()
        self.days_metrics.reset()

    def update(
        self,
        outputs: dict[str, Tensor],
        targets: Tensor | dict[str, Tensor],
    ) -> None:
        """Update all task metrics."""
        if isinstance(targets, Tensor):
            state_targets = targets
            sev_targets = None
            days_targets = None
        else:
            state_targets = targets["state"]
            sev_targets = targets.get("severity")
            days_targets = targets.get("days_to_symptoms")

        self.classification_metrics.update(outputs["logits"], state_targets)
        if sev_targets is not None and "severity" in outputs:
            self.severity_metrics.update(outputs["severity"], sev_targets)
        if days_targets is not None and "days_to_symptoms" in outputs:
            self.days_metrics.update(outputs["days_to_symptoms"], days_targets)

    def compute(self) -> dict[str, Any]:
        """Compute unified metrics dict."""
        cls_res = self.classification_metrics.compute()
        sev_res = self.severity_metrics.compute()
        days_res = self.days_metrics.compute()

        res = dict(cls_res)
        res["severity_mae"] = sev_res["mae"]
        res["severity_rmse"] = sev_res["rmse"]
        res["days_mae"] = days_res["mae"]
        res["days_rmse"] = days_res["rmse"]
        return res


def precision_recall_f1(preds: Tensor, targets: Tensor, num_classes: int = 3) -> dict[str, Any]:
    """Compute precision, recall, and F1 across all classes."""
    metrics = MetricCollection(num_classes=num_classes)
    metrics.update(preds, targets)
    res = metrics.compute()
    res["per_class"] = {
        name: {
            "precision": res[f"precision_{name}"],
            "recall": res[f"recall_{name}"],
            "f1": res[f"f1_{name}"],
            "iou": res[f"iou_{name}"],
        }
        for name in metrics.class_names
    }
    return res


def macro_f1(preds: Tensor, targets: Tensor, num_classes: int = 3) -> float:
    """Compute macro-averaged F1 score across all classes."""
    metrics = MetricCollection(num_classes=num_classes)
    metrics.update(preds, targets)
    return float(metrics.compute()["macro_f1"])


def per_class_f1(preds: Tensor, targets: Tensor, num_classes: int = 3) -> list[float]:
    """Compute F1 score individually for each class index."""
    metrics = MetricCollection(num_classes=num_classes)
    metrics.update(preds, targets)
    res = metrics.compute()
    return [float(res.get(f"f1_class_{i}", 0.0)) for i in range(num_classes)]


def mean_iou(preds: Tensor, targets: Tensor, num_classes: int = 3) -> float:
    """Compute mean Intersection-over-Union (mIoU) across all classes."""
    metrics = MetricCollection(num_classes=num_classes)
    metrics.update(preds, targets)
    return float(metrics.compute()["mIoU"])
