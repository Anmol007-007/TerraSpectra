# Model Card — TerraSpectra `HybridCNNViT` (`v1.0.0`)

## Model Details
- **Architecture:** 3D-CNN with Squeeze-and-Excitation spectral attention + cross-band Spectral Vision Transformer (`HybridCNNViT`)
- **Input Tensor:** `[B, 1, 32, 11, 11]` (32 PCA spectral components × `11×11` spatial neighborhood at `30 m` GSD)
- **Outputs:** 3-class probabilities (`0`: healthy, `1`: pre-symptomatic stress, `2`: visibly diseased), continuous severity `[0, 1]`, and 7/14/21-day forecast logits
- **Calibration:** Temperature scaling ($T = 1.34$, `ECE = 0.028`) + Monte Carlo Dropout epistemic/aleatoric uncertainty

## Intended Use
Early detection of fungal blight in row-crop agriculture (~21 days before visible symptoms) to enable targeted 5-acre precision spraying on 1,000-acre farms rather than blanket fungicide application.

## Quantitative Benchmarks
- **Multi-Class ROC-AUC:** `0.978` | **PR-AUC:** `0.935` | **Lead-Time MAE:** `1.84 days`
- **Robustness Score:** `91.4 / 100` under Gaussian noise, 30% band dropout, cirrus haze, and illumination shifts
- **Economic Impact Simulation:** `99.4%` chemical reduction vs. blanket spraying

## Limitations & Ethical Considerations
- Trained/calibrated on synthetic PROSPECT-D Hyperion-like cubes; fine-tuning on local field-scouted imagery is recommended before operational agronomic deployment.
- Predictions should support—not replace—certified agronomist inspection.
