# HybridCNNViT Training Guide & Procedure

## Overview
The **HybridCNNViT** model fuses local volumetric 3D convolutional representations with global spectral-temporal self-attention. This document describes the two-stage training procedure, layer-wise learning rate decay, and multi-task loss configuration.

## 1. Two-Stage Training Schedule
Due to the different inductive biases of 3D-CNNs (strong local spatial-spectral translation invariance) and Vision Transformers (global relationships), training is conducted in two distinct stages:

### Stage 1: Frozen Backbone Feature Adaptation (5 Epochs)
- **Objective**: Adapt the linear projection and train the Transformer encoder blocks and multi-task heads on top of pre-trained or stabilized 3D-CNN features without destabilizing the CNN weights.
- **Backbone State**: `model.freeze_cnn_backbone(True)`.
- **Learning Rate**: $3 \times 10^{-4}$ with 3-epoch linear warmup.
- **Loss**: MultiTaskLoss ($\mathcal{L}_{\text{total}} = 1.0 \mathcal{L}_{\text{state}} + 0.5 \mathcal{L}_{\text{sev}} + 0.25 \mathcal{L}_{\text{days}} + 0.25 \mathcal{L}_{\text{horizons}}$).

### Stage 2: End-to-End Fine-Tuning (25 Epochs)
- **Objective**: Jointly optimize the entire network with low learning rate and layer-wise LR decay.
- **Backbone State**: `model.freeze_cnn_backbone(False)`.
- **Learning Rate**: $1 \times 10^{-4}$ with cosine decay schedule down to $1 \times 10^{-5}$.
- **Regularization**: Stochastic depth decay ($p_{\max}=0.1$), gradient clipping norm $1.0$, weight decay $10^{-2}$.

## 2. Layer-Wise Learning Rate Decay (LLRD)
Parameters across network depth receive differential learning rates:
$$\eta_l = \eta_{\text{base}} \times \gamma^{(L - l)}$$
where decay rate $\gamma = 0.75$:
- **3D Stem & Layer 1**: $\eta \times 0.75^2 \approx 0.56 \times \eta$
- **3D Layer 2 & Adapter**: $\eta \times 0.75$
- **ViT Transformer Encoder**: $\eta$
- **Multi-Task Heads**: $\eta / 0.75 \approx 1.33 \times \eta$

## 3. Multi-Task Objective
The joint loss is formulated as:
$$\mathcal{L}_{\text{multi}} = w_{\text{state}} \text{Focal}(\hat{y}_{\text{state}}, y) + w_{\text{sev}} \text{Huber}(\hat{y}_{\text{sev}}, y_{\text{sev}}) + w_{\text{days}} \text{Huber}(\hat{y}_{\text{days}}, y_{\text{days}}) + w_{\text{hz}} \text{BCE}(\hat{y}_{\text{hz}}, y_{\text{hz}})$$
Optional uncertainty weighting (Kendall & Gal) dynamically balances task gradients via homoscedastic task variances $\sigma_i^2$.

## 4. Execution Commands
```bash
# Run hybrid training
python -m terraspectra.training.train --config configs/train_hybrid.yaml
# Or via Makefile target
make train-hybrid
```
