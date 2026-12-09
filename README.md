# TerraSpectra — Hyperspectral Crop Disease Forecasting (`v1.0.0`)

![Release](https://img.shields.io/badge/Release-v1.0.0-blue.svg)
![Python Tests](https://github.com/Anmol007-007/TerraSpectra/actions/workflows/python-tests.yml/badge.svg)
![Python Lint](https://github.com/Anmol007-007/TerraSpectra/actions/workflows/python-lint.yml/badge.svg)
![Web CI](https://github.com/Anmol007-007/TerraSpectra/actions/workflows/web-ci.yml/badge.svg)
![Coverage](https://codecov.io/gh/Anmol007-007/TerraSpectra/branch/main/graph/badge.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

**TerraSpectra** ingests 224-band hyperspectral satellite data cubes (`400–2500 nm`), runs a **3D-CNN + Vision Transformer (`HybridCNNViT`)** in PyTorch to detect subtle chlorophyll, PRI, and leaf-water changes, and **forecasts fungal blight 21 days before visible symptoms**. Predictions are served via an async **FastAPI** raster-tiling API and visualized on a **React 18 + Deck.gl 9 + Mapbox GL** 3D GIS dashboard highlighting a 5-acre risk hotspot on a 1,000-acre farm.

---

## Key Capabilities

- **Geospatial Data Pipeline (`src/terraspectra/data/`)**: Out-of-core windowed GeoTIFF/HDF5/`memmap` streaming (`< 185 MB` RSS on `2048×2048×224` cubes), atmospheric water-vapor band removal, Welford online normalization, and Incremental PCA (`224 → 32` channels).
- **3D-CNN & ViT Hybrid (`src/terraspectra/models/`)**: Volumetric 3D convolutions with Squeeze-and-Excitation spectral attention + cross-band Vision Transformer self-attention, temperature-scaled calibration (`ECE = 0.028`), and Monte Carlo Dropout uncertainty.
- **Production FastAPI Inference (`src/terraspectra/api/`)**: Overlapping Hann-windowed raster tiling with GPU OOM backoff, `InMemoryJobStore`/`SQLiteJobStore`, `DiskResultCache` with TTL & ETag (`304`), HTTP `Range` (`206`) raster streaming, API key auth, rate limiting, and `/metrics` Prometheus exposition.
- **3D GIS Dashboard (`web/`)**: Deck.gl 9 + Mapbox GL 3D terrain, 30 m GSD pixel inspector, Risk Zones GeoJSON overlay, Spectral Health Progression chart, and Side-by-Side / Swipe compare mode.

---

## Architecture

```text
[Hyperspectral Cube: 224 Bands (400-2500 nm)]
        │
        ▼  Windowed I/O + Bad-Band Removal + Welford + PCA-32
[3D Volumetric Patches: 1 × 32 × 11 × 11]
        │
        ▼  HybridCNNViT (3D-CNN + Spectral ViT + MC Dropout)
[Tiled Hann-Windowed Inference + Risk Zone Extraction]
        │
        ▼  FastAPI (/v1/predict, /v1/jobs/{id}, /v1/scenes/{id}/timeline)
[React + Deck.gl 9 + Mapbox GL 3D GIS Dashboard]
```

---

## Quick Start

```bash
# 1. Clone & enter repository
git clone https://github.com/Anmol007-007/TerraSpectra.git
cd TerraSpectra

# 2. Install Python package (Python 3.11+)
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
make install

# 3. Run offline 1,000-acre demo (generates scene, extracts 5-acre hotspot, verifies API)
make demo

# 4. Start API & Web Dashboard
make serve    # http://localhost:8000 (docs at /docs)
make web-dev  # http://localhost:5173
```

---

## Documentation Index

| Guide | Description |
|---|---|
| [Quickstart](docs/QUICKSTART.md) | 5-minute offline setup and demo verification |
| [Architecture & Specs](docs/02_ARCHITECTURE.md) | System diagrams, data flow, and module specs (`docs/01`–`10`) |
| [API Reference](docs/07_API_SPEC.md) & [Job Lifecycle](docs/JOB_LIFECYCLE.md) | REST endpoints, result contract, async job state machine |
| [Compare Mode](docs/COMPARE_MODE.md) | Side-by-side and before/after swipe timeline analysis |
| [Testing Guide](docs/TESTING_GUIDE.md) | Pytest markers, Vitest, and Playwright E2E |
| [Deployment Guide](docs/DEPLOYMENT_GUIDE.md) | Docker CPU/CUDA, Compose, Nginx, and CI/CD |
| [Troubleshooting](docs/TROUBLESHOOTING.md) & [FAQ](docs/FAQ.md) | Common issues, WebGL/GDAL fallbacks, and answers |
| [Glossary](docs/GLOSSARY.md), [References](docs/REFERENCES.md), [Licenses](docs/LICENSES.md) | Hyperspectral terminology, citations, and dependency licenses |
| [Final Review](docs/FINAL_REVIEW.md) & [Model Card](docs/MODEL_CARD.md) | Infotact deliverable sign-off, benchmarks, and model card |

---

## License

[MIT](LICENSE) © 2026 TerraSpectra Contributors. See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute.
