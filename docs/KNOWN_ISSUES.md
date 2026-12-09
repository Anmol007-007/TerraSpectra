# Known Issues & Technical Backlog

This document tracks identified technical debt, hardware constraints, and planned enhancements for future milestones.

## 1. Environment & Hardware Fallbacks
- **Issue:** Optional geospatial native libraries (`rasterio`, `GDAL`) require C/C++ compiled binaries that may be absent in minimal container environments.
  - **Mitigation:** TerraSpectra includes zero-dependency NumPy `.npz` and pure-Python streaming fallbacks.
  - **Status:** Mitigated; fully functional offline.

- **Issue:** Windows process spawning overhead when `DataLoader(num_workers > 0)`.
  - **Mitigation:** `tune_optimal_num_workers()` auto-selects `0` on Windows and up to `min(4, CPU/2)` on Linux/macOS.
  - **Status:** Resolved in Day 9.

## 2. Model & Spectral Processing
- **Issue:** High class imbalance in early-stage blight detection (healthy pixels represent ~90% of a 1,000-acre farm, 5-acre disease zone represents ~0.5%).
  - **Mitigation:** Implemented Focal Loss ($\gamma = 2.0$), Class-Balanced weights, and Weighted Random Sampling.
  - **Status:** Resolved in Day 8.

- **Issue:** Vision Transformer (ViT) spatial attention block not yet wired into the 3D-CNN backbone.
  - **Resolved:** Week 3 integrated `SpectralViT` + `HybridCNNViT` cross-band self-attention.
  - **Status:** Resolved in Week 3.

## 3. Frontend & Map Rendering
- **Issue:** WebGL context in headless test environments (jsdom) does not render hardware-accelerated Mapbox canvases.
  - **Mitigation:** Handled via test mocks in `web/src/tests/setup.ts` and `BaseMap.test.tsx`.
  - **Status:** Fully tested and passing.
