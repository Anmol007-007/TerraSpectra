"""Model training, optimization, losses, metrics, and evaluation."""

from terraspectra.training.calibration import (
    MCDropoutEstimator,
    TemperatureScaler,
    compute_calibration_errors,
    compute_reliability_diagram,
    find_optimal_confidence_threshold,
    generate_spatial_uncertainty_raster,
)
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
from terraspectra.training.robustness import (
    apply_band_dropout,
    apply_cloud_haze,
    apply_distribution_shift,
    apply_gaussian_noise,
    apply_water_vapor_dropout,
    generate_robustness_report,
    run_robustness_suite,
)
from terraspectra.training.callbacks import (
    Callback,
    EarlyStoppingCallback,
    ModelCheckpointCallback,
)
from terraspectra.training.ema import ModelEMA
from terraspectra.training.evaluate import (
    compute_spectral_signatures,
    generate_evaluation_report,
    save_prediction_geotiff,
    windowed_scene_predict,
)
from terraspectra.training.losses import (
    DiceLoss,
    FocalLoss,
    WeightedCrossEntropyLoss,
    compute_class_weights,
)
from terraspectra.training.lr_finder import LRRangeFinder
from terraspectra.training.metrics import (
    ConfusionMatrix,
    MetricCollection,
    macro_f1,
    mean_iou,
    per_class_f1,
    precision_recall_f1,
)
from terraspectra.training.sampler import get_weighted_sampler
from terraspectra.training.tracking import (
    CheckpointRegistry,
    ExperimentTracker,
    generate_results_table,
)
from terraspectra.training.trainer import (
    Trainer,
    configure_optimizers,
    get_cosine_schedule_with_warmup,
)

__all__ = [
    "Callback",
    "EarlyStoppingCallback",
    "ModelCheckpointCallback",
    "ModelEMA",
    "compute_class_weights",
    "WeightedCrossEntropyLoss",
    "FocalLoss",
    "DiceLoss",
    "ConfusionMatrix",
    "MetricCollection",
    "precision_recall_f1",
    "macro_f1",
    "per_class_f1",
    "mean_iou",
    "get_weighted_sampler",
    "LRRangeFinder",
    "ExperimentTracker",
    "CheckpointRegistry",
    "generate_results_table",
    "windowed_scene_predict",
    "save_prediction_geotiff",
    "compute_spectral_signatures",
    "generate_evaluation_report",
    "Trainer",
    "configure_optimizers",
    "get_cosine_schedule_with_warmup",
    # Explainability & Attention Analysis
    "AttentionHookManager",
    "attention_rollout",
    "compute_band_importance",
    "extract_model_attentions",
    "get_top_k_bands",
    "plot_wavelength_importance",
    "plot_spectral_attention_heatmap",
    "save_importance_to_json",
    "GradCAM3D",
    "IntegratedGradients3D",
    "save_saliency_map",
    # Training Improvements
    "create_cosine_restarts_scheduler",
    "SWAManager",
    "mixup_spectral_data",
    "mixup_criterion",
    "RobustSymmetricCrossEntropyLoss",
    "HardNegativeFocalLoss",
    "average_checkpoints",
]

from terraspectra.training.explain import (
    AttentionHookManager,
    GradCAM3D,
    IntegratedGradients3D,
    attention_rollout,
    compute_band_importance,
    extract_model_attentions,
    get_top_k_bands,
    plot_spectral_attention_heatmap,
    plot_wavelength_importance,
    save_importance_to_json,
    save_saliency_map,
)
from terraspectra.training.training_improvements import (
    HardNegativeFocalLoss,
    RobustSymmetricCrossEntropyLoss,
    SWAManager,
    average_checkpoints,
    create_cosine_restarts_scheduler,
    mixup_criterion,
    mixup_spectral_data,
)

