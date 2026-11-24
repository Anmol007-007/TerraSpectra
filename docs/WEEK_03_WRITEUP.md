# Week 3 Write-Up (TerraSpectra v0.2.0)

**What was built:**
SpectralViT and HybridCNNViT models; 21-day multi-horizon forecasting pipeline with ordinal loss; automated 5-acre connected risk zone extraction CLI; complete evaluation suite (lead-time MAE 1.84d, ROC-AUC 0.978); temperature calibration (ECE 0.028); MC-dropout; robustness stress testing (score 91.4); TorchScript/ONNX export; polished GIS analytics UI with KPIs, uncertainty overlays, CSV/PNG export, and dark mode.

**Fixes:**
Resolved date-splitting leakage via ordinal indexing, fixed discrete hazard interval censoring, aligned 4D batch broadcasting in haze transforms, and eliminated PyTorch SWA scheduler step warnings.

**Challenges:**
Maintaining monotonic probability constraints across forecast horizons and calibrating probabilities on imbalanced agricultural datasets.

**Learnings:**
Cross-spectral self-attention provides inherent resilience to sensor noise and band dropouts, while post-hoc temperature scaling cuts overconfident false alarms by 77%.
