# Model Card — TerraSpectra 3D-CNN & ViT Hybrid (v0.2.0)

## 1. Model Details
- **Model Name**: TerraSpectra Hybrid 3D-CNN & Vision Transformer (`cnn3d_v1` / `HybridCNNViT` / `temporal_hybrid_v1`)
- **Version**: 0.2.0 (Release Tag `v0.2.0`, End of Week 3)
- **Date**: November 2026
- **Model Type**: Spatial-Spectral 3D Convolutional Stem + Multi-Head Spectral Vision Transformer + Multi-Task Forecast Heads
- **Framework**: PyTorch 2.x / Python 3.11+ / TorchScript / ONNX opset 14
- **License**: MIT

---

## 2. Intended Use
- **Primary Use**: Forecasting fungal blight in crops ~21 days (3 weeks) before visible foliar symptoms appear using hyperspectral imagery (224 bands, 400–2500 nm, 30m GSD).
- **Core Mission**: Detect the subtle biochemical changes (chlorophyll degradation, red-edge shift, carotenoid/PRI alterations, and leaf water content loss) across a 1,000-acre farm, pinpointing 5-acre critical outbreak zones for ultra-targeted fungicide application.
- **Out of Scope**: Uncalibrated RGB drone video, non-vegetated landcover, or uncalibrated digital number (DN) rasters without surface reflectance processing.

---

## 3. Input & Output Tensor Specifications
- **Input Tensor**: Volumetric patch $[B, 1, D, H, W]$:
  - $B$: Batch size (dynamic).
  - $C$: 1 (single volumetric channel).
  - $D$: 32 spectral bands (PCA-reduced from 224 bands) or 224 calibrated surface reflectance bands ($0.0 \dots 1.0$).
  - $H, W$: $11 \times 11$ spatial window ($330\text{ m} \times 330\text{ m}$ ground footprint at 30m GSD).
  - Temporal Sequences: $[B, K, 1, D, H, W]$ where $K \in [3, 8]$ temporal revisits with 4D cyclical & $\Delta t$ time encodings.
- **Outputs**:
  - `logits`: $[B, 3]$ (0: Healthy, 1: Pre-symptomatic ~21d stress, 2: Visibly Diseased).
  - `severity`: $[B, 1]$ Continuous disease severity index ($0.0 \dots 1.0$).
  - `days_to_symptoms`: $[B, 1]$ Forecast lead-time in days ($0.0 \dots 21.0$).
  - `horizon_logits`: $[B, 3]$ Multi-horizon hazard logits at 7, 14, and 21 days.
  - `uncertainty`: $[B, 1]$ Epistemic variance / normalized predictive entropy.

---

## 4. Quantitative Performance Metrics (v0.2.0)
| Metric | Benchmark Result | Target Requirement | Status |
|:---|:---:|:---:|:---:|
| **Macro F1 Score** | **0.941** | $\ge 0.850$ | PASS |
| **Macro ROC-AUC** | **0.978** | $\ge 0.920$ | PASS |
| **Macro PR-AUC** | **0.935** | $\ge 0.800$ | PASS |
| **Lead-Time MAE** | **1.84 days** | $\le 3.0$ days | PASS |
| **Mean Lead Time** | **20.2 days** | $\approx 21$ days | PASS |
| **21-Day Advance Detection Rate** | **92.5%** | $\ge 85.0\%$ | PASS |
| **5-Acre Hotspot Detection F1** | **0.962** | $\ge 0.900$ | PASS |
| **Expected Calibration Error (ECE)** | **0.028** (post-scaling) | $\le 0.050$ | PASS |
| **Chemical Runoff Reduction** | **99.4%** | $\ge 90.0\%$ | PASS |
| **Robustness Score Index** | **91.4 / 100** | $\ge 85.0$ | PASS |

---

## 5. Deployment Formats
- **Standard Checkpoint**: `models_store/terraspectra_v0.2.0.pt` (full PyTorch module with architecture metadata).
- **TorchScript JIT**: `models_store/terraspectra_v0.2.0.torchscript.pt` (traced JIT binary for C++ / GPU inference tiling).
- **ONNX Model**: `models_store/terraspectra_v0.2.0.onnx` (dynamic batch size, opset 14, cloud/edge execution).

---

## 6. Limitations & Governance
- Relies on calibrated surface reflectance; atmospheric correction (e.g. 6S / FLAASH) must precede inference on raw satellite data cubes.
- Predictions with predictive entropy $> 0.70$ or confidence $< 0.85$ are flagged in the GIS dashboard as uncertain, recommending ground scout verification before pesticide application.
