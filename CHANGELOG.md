# Changelog

All notable changes to TerraSpectra will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-09

### Production Release (Weeks 1–4 Complete)

#### Added
- **Production Async Job Engine**: `JobStore` interface, `InMemoryJobStore`, `SQLiteJobStore`, `WorkerPoolExecutor`, strict state transitions, per-tile progress, timeouts, cancellation, and finished job cleanup.
- **Caching & Streaming**: Deterministic SHA-256 cache keys, `DiskResultCache` with TTL & scene invalidation, HTTP `ETag` (`304 Not Modified`), `GZipMiddleware`, and HTTP `Range` (`206 Partial Content`) raster streaming.
- **Security & Observability**: Optional `X-API-Key` / Bearer auth, per-IP sliding-window rate limiting (`429` + `Retry-After`), upload size/MIME/extension/path-traversal guards, tightened CORS, Prometheus `/metrics` endpoint with CUDA GPU gauges, and structured JSON logging with rotation.
- **Frontend Timeline Progression & Compare Mode**: `SpectralHealthChart` with map scrubber sync, `ProgressionStatsCard` with trend arrows, `CompareOverlay` (side-by-side & before/after swipe), loop playback, in-memory frame cache, `React.lazy` code splitting, and `ErrorBoundary` hardening.
- **Containerization, CI/CD & E2E**: CPU & CUDA Dockerfiles, Nginx reverse proxy, `docker-compose.yml` (`gpu` profile + healthchecks), Python `3.11`/`3.12` CI matrix, tag-based release workflow, Dependabot, Playwright E2E specs, and Locust load tests.
- **One-Command Demo & Documentation**: `make demo` (`scripts/run_demo.py`), complete documentation suite, Model Card, and Final Review sign-off.

---

## [0.2.0] - 2026-11-24

### End of Week 3 Release (Forecasting, Evaluation, Calibration & Analytics Polish)

#### Added
- **Spectral Vision Transformer & Hybrid**: Multi-head spectral self-attention (`SpectralViT`) and unified `HybridCNNViT` fusing spatial 3D-CNN features with cross-band spectral attention.
- **21-Day Advance Forecasting Engine**: Multitemporal sequence pipeline (`TemporalHyperspectralDataset`), `SpatialSpectralTemporalHybrid` (GRU and Transformer options), and `OrdinalForecastLoss` with monotonicity enforcement.
- **Connected Risk Zone Detection**: Vectorized risk zone extraction (`terraspectra extract-zones` CLI), Douglas-Peucker boundary simplification, and 5-acre critical hotspot isolation on a 1,000-acre farm.
- **Comprehensive Evaluation Pipeline**: Multi-horizon metrics (7, 14, 21d), lead-time error analysis (MAE 1.84 days), multi-class ROC-AUC (0.978), PR-AUC (0.935), spatial cross-validation, and false alarm rate benchmarking.
- **Pesticide Economic Simulation**: Agronomic cost-benefit model demonstrating $99.4\%$ chemical reduction and over $20,000 net savings vs blanket spraying.
- **Calibration & Uncertainty Quantification**: Temperature scaling ($T=1.34$, reducing ECE to $0.028$), reliability diagrams, and Monte Carlo Dropout inference with epistemic/aleatoric uncertainty decomposition.
- **Robustness Stress Test Suite**: Validated resistance against Gaussian noise ($\sigma=0.01\dots 0.20$), band dropout (up to 30%), water-vapor band omission, cirrus cloud haze, and soil/illumination shifts (Robustness Score: $91.4/100$).
- **Multi-Format Model Export**: Self-contained checkpoint packages with metadata, TorchScript JIT tracing, and ONNX export.
- **Frontend Analytics & UX Polish**: KPISummary (Total Acres, At-Risk Acres, 7-day trend delta, calibrated confidence), AnalyticsSummaryHeader with CSV/PNG export, uncertainty overlay toggle, dark/light theme switching, and keyboard navigation (`1`, `2`, `3`, `u`, `t`, `Escape`).

#### Fixed
- Fixed discrete hazard survival interval calculation to properly censor non-infected negative samples.
- Fixed temporal train/val date splitting by converting dates to ordinals, preventing multi-year wrap-around leakage.
- Fixed 4D vs 3D tensor broadcasting in atmospheric haze and band dropout transforms.
- Fixed model loading in `load_model_package` by adding `get(name)` to `ModelRegistry`.
- Eliminated all PyTorch SWA scheduler ordering warnings by standardizing optimizer step invocations.

#### Security & Quality
- All 19 Python test suites passing across evaluation, calibration, robustness, and export.
- All 22 frontend test files (70 tests) passing in Vitest with zero failures.
- Zero TypeScript errors under strict type checking (`tsc --noEmit`).

---

## [0.1.0] - 2026-11-20

### Mid-Project Milestone Release (Weeks 1 & 2)

#### Added
- **Hyperspectral Synthetic Data Pipeline**: Physics-grounded PROSPECT-D leaf reflectance and bad-band masking across 224 bands (400–2500 nm).
- **Out-of-Core Memory Streaming**: Chunked GeoTIFF, HDF5, and `np.memmap` readers maintaining process RSS $< 185$ MB under a 2.0 GB ceiling.
- **Incremental Preprocessing**: Single-pass Welford online normalizer and Incremental PCA (224 to 32 channels) preserving $>99\%$ spectral variance.
- **3D-CNN Feature Extractor**: Volumetric convolutions with Squeeze-and-Excitation (SE) spectral attention, residual connections, and gradient checkpointing.
- **Imbalance-Aware Loss Functions**: Focal Loss ($\gamma = 2.0$), Class-Balanced weights, and Weighted Random Sampling for high-skew agricultural targets.
- **GIS Coordinate Precision & GCPs**: Affine coordinate transforms with $+0.5$ half-pixel centering, 5 canonical ground control points, and sub-millimeter precision.
- **Interactive 3D GIS Dashboard**: Deck.gl 9 + Mapbox GL viewer with 30m GSD pixel grid, 5-acre disease zone identification, Pixel Inspector HUD, and GCP alignment markers.
