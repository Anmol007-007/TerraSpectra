# TerraSpectra `v1.0.0` Release Notes

**Release Date:** 2026-12-09  
**Tag:** `v1.0.0`

## Highlights

- **Pre-Symptomatic Blight Forecasting (21-Day Lead):** `HybridCNNViT` (3D-CNN + Spectral ViT) achieves `0.978` ROC-AUC, `0.935` PR-AUC, `1.84`-day lead-time MAE, and calibrated uncertainty (`ECE = 0.028`).
- **Memory-Safe Geospatial Pipeline:** Streams `2048×2048×224` cubes under `< 185 MB` RSS (well below the 2.0 GB ceiling) with sub-pixel GIS alignment.
- **Production FastAPI & 3D GIS Dashboard:** SQLite/in-memory async jobs, disk caching with ETags, API key & rate-limit security, Prometheus `/metrics`, and React + Deck.gl 9 + Mapbox GL with historical spectral health progression and compare mode.
- **Containerized & CI-Tested:** CPU & CUDA Docker images, `docker-compose.yml`, Python `3.11`/`3.12` test matrix, Vitest, and Playwright E2E specs.
