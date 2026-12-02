# TerraSpectra — Hyperspectral Crop Disease Forecasting

![Release](https://img.shields.io/badge/Release-v0.3.0-blue.svg)
![Python Tests](https://github.com/Anmol007-007/TerraSpectra/actions/workflows/python-tests.yml/badge.svg)
![Python Lint](https://github.com/Anmol007-007/TerraSpectra/actions/workflows/python-lint.yml/badge.svg)
![Web CI](https://github.com/Anmol007-007/TerraSpectra/actions/workflows/web-ci.yml/badge.svg)
![Coverage](https://codecov.io/gh/Anmol007-007/TerraSpectra/branch/main/graph/badge.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

TerraSpectra ingests hyperspectral satellite data cubes (200+ bands), runs a **3D-CNN + Vision Transformer hybrid** (PyTorch) that detects subtle chlorophyll and chemical changes, and **forecasts fungal blight ~3 weeks (21 days) before visible symptoms**. Results are served through a **FastAPI** inference API that tiles huge rasters on GPU and displayed in a **React + Deck.gl + Mapbox** 3D GIS dashboard with a red 5-acre risk zone on a 1,000-acre farm, analytics sidebar, and a historical timeline slider.

---

## Mid-Project Status (v0.1.0 Milestone)

- **Memory Extraction Audit**: Proven memory safety under the strict 2.0 GB RAM budget via out-of-core memory-mapped raster streaming ($2048 \times 2048 \times 224$ multi-gigabyte cubes operated with $< 185$ MB active RSS).
- **GIS Coordinate Precision**: Sub-pixel affine alignment ($\le 0.5$ pixel / $< 15$m ground distance) across 5 canonical Ground Control Points (GCPs).
- **Disease Forecasting Model**: 3D volumetric convolutions with Squeeze-and-Excitation (SE) spectral attention, residual skip connections, and Focal Loss class imbalance mitigation.
- **3D GIS Dashboard**: Deck.gl 9 + Mapbox GL interactive viewer with 30m GSD pixel inspection, real-time coordinate HUD, and 3D terrain pitch.

---

## Architecture Flow

```text
[Hyperspectral Cube: 224 Bands]
        │
        ▼ (Windowed I/O & Memory-Mapped Streaming)
[Preprocessing: Bad Band Removal + Welford Normalization + Incremental PCA-32]
        │
        ▼ (3D Volumetric Patch Extraction: 32 x 11 x 11)
[3D-CNN & SE Spectral Attention Backbone]
        │
        ▼ (21-Day Pre-Symptomatic Blight Probability)
[FastAPI GPU Tiling & Inference Service]
        │
        ▼ (Deck.gl 9 + Mapbox GL 3D Visualization)
[Farmer Action: Target 5-Acre Risk Zone on 1,000-Acre Farm]
```

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/Anmol007-007/TerraSpectra.git
cd TerraSpectra

# 2. Create virtual environment (Python 3.11 required)
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install all dependencies
make install

# 4. Generate synthetic data
make synth

# 5. Train the model
make train

# 6. Start the API server
make serve

# 7. In a separate terminal, start the web dashboard
make web-dev
```

---

## Modules

| # | Module | Stack | Location |
|---|--------|-------|----------|
| 1 | Geospatial Data Pipeline | Python, Rasterio, GDAL, h5py, scikit-learn (PCA) | `src/terraspectra/data/` |
| 2 | 3D-CNN & ViT Hybrid Model | PyTorch | `src/terraspectra/models/`, `training/` |
| 3 | Inference API with Tiling | FastAPI, uvicorn, pydantic v2 | `src/terraspectra/api/` |
| 4 | GIS Dashboard | React 18, TypeScript, Vite, Deck.gl 9, Mapbox GL | `web/` |

---

## Contributing

Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on code style, testing, and pull requests.

---

## License

[MIT](LICENSE) (c) 2026 TerraSpectra Contributors
