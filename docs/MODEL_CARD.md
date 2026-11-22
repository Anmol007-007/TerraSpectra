# Model Card — TerraSpectra 3D-CNN & ViT Hybrid

## Model Details
- **Model Name**: TerraSpectra 3D-CNN Classifier (`cnn3d_v1` / `HybridCNNViT`)
- **Version**: 0.1.0-alpha
- **Date**: November 2026
- **Model Type**: Deep 3D Convolutional Network with Spectral Attention & Vision Transformer
- **Framework**: PyTorch 2.1+ / Python 3.11+
- **License**: MIT

## Intended Use
- **Primary Use**: Early forecasting of fungal blight disease in agricultural fields from hyperspectral imagery (NASA Hyperion-like 224 bands, 400–2500 nm, 30m GSD).
- **Forecast Horizon**: ~21 days (3 weeks) before visual foliar symptoms appear.
- **Out of Scope**: Real-time video drone feeds without calibrated reflectance preprocessing or non-agricultural terrain.

## Input & Output Specifications
- **Input Tensor**: Volumetric patch tensor $[B, 1, D, H, W]$:
  - Channels ($C$): 1
  - Depth ($D$): 32 spectral bands (post-PCA) or 224 raw calibrated reflectance bands.
  - Spatial Dimensions ($H, W$): $11 \times 11$ pixels ($330\text{m} \times 330\text{m}$ ground footprint).
- **Outputs**:
  - Class Logits: $[B, 3]$ (0: Healthy, 1: Pre-symptomatic ~21d incubation stress, 2: Visibly Diseased necrosis).
  - Risk Probability: Scaled sigmoid/softmax disease likelihood.
  - Uncertainty: Monte Carlo Dropout variance / predictive entropy.

## Training Data & Imbalance Strategy
- **Synthetic Cube Generator**: Physics-based radiative leaf transfer model with 21-day sigmoidal stress progression curves and 5-acre disease cluster injection on a 1,000-acre farm parcel.
- **Imbalance Handling**:
  - Inverse-frequency class weights: $W_c = \frac{N_{\text{total}}}{K \cdot N_c}$
  - Focal Loss ($\gamma = 2.0$, label smoothing $\epsilon = 0.05$)
  - `WeightedRandomSampler` mini-batch balancing
  - Exponential Moving Average (`ModelEMA`, $\beta = 0.999$)

## Evaluation & Metrics
- Primary Metric: **Macro-averaged F1 Score** ($\ge 0.85$ target)
- Secondary Metric: **mIoU** ($\ge 0.75$) and 5-Acre Hotspot Localization Recall
