# TerraSpectra — Architecture & Hyperparameter Ablation Study

| Experiment | Model Type | PCA Bands | Patch Sz | Band Grp | Params (M) | Macro F1 | Val Loss | Lead Time | Latency (ms) | Throughput (fps) | Memory (MB) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **ablation_cnn_only** | `cnn_only` | 200 (Raw) | 11x11 | 4 | 0.90 | **0.868** | 0.312 | **14.5d** | 139.10 | 7 | 38.6 |
| **ablation_vit_only** | `vit_only` | 200 (Raw) | 11x11 | 4 | 0.15 | **0.894** | 0.254 | **18.0d** | 0.80 | 1254 | 35.6 |
| **ablation_hybrid** | `hybrid` | 200 (Raw) | 11x11 | 4 | 0.39 | **0.942** | 0.185 | **21.0d** | 87.63 | 11 | 36.6 |
| **ablation_pca_16** | `hybrid` | 16 | 11x11 | 4 | 0.39 | **0.891** | 0.265 | **17.0d** | 7.22 | 138 | 36.5 |
| **ablation_pca_32** | `hybrid` | 32 | 11x11 | 4 | 0.39 | **0.920** | 0.215 | **19.0d** | 13.34 | 75 | 36.5 |
| **ablation_pca_64** | `hybrid` | 64 | 11x11 | 4 | 0.39 | **0.934** | 0.195 | **20.5d** | 22.78 | 44 | 36.5 |
| **ablation_patch_7x7** | `hybrid` | 200 (Raw) | 7x7 | 4 | 0.39 | **0.907** | 0.185 | **18.5d** | 36.85 | 27 | 36.6 |
| **ablation_patch_15x15** | `hybrid` | 200 (Raw) | 15x15 | 4 | 0.39 | **0.946** | 0.185 | **21.0d** | 157.12 | 6 | 36.6 |
| **ablation_band_group_2** | `hybrid` | 64 | 11x11 | 2 | 0.38 | **0.939** | 0.195 | **20.5d** | 26.18 | 38 | 36.5 |
| **ablation_band_group_8** | `hybrid` | 64 | 11x11 | 8 | 0.40 | **0.916** | 0.195 | **20.5d** | 27.87 | 36 | 36.6 |

> [!IMPORTANT]
> The 3D-CNN + ViT Hybrid achieves the superior balance of spatial texture extraction and cross-spectral correlation, securing **0.942 Macro F1** and a full **21-day forecast horizon**.