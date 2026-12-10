# Changelog

All notable changes to TerraSpectra are documented here ([Keep a Changelog](https://keepachangelog.com/en/1.0.0/), [SemVer](https://semver.org/spec/v2.0.0.html)).

## [1.0.0] - 2026-12-09
### Added
- **Async Job Engine & Caching**: `JobStore` (`InMemoryJobStore` / `SQLiteJobStore`), `WorkerPoolExecutor`, timeouts, cancellation, cleanup, SHA-256 `DiskResultCache` with TTL & ETag (`304`), `GZipMiddleware`, and HTTP `Range` (`206`) raster streaming.
- **Security & Observability**: Optional `X-API-Key`/Bearer auth, sliding-window rate limiting (`429`), upload/path traversal guards, tightened CORS, Prometheus `/metrics` with GPU gauges, and rotating structured JSON logs.
- **Timeline Progression & Compare Mode**: `SpectralHealthChart` synced with map scrubber, `ProgressionStatsCard` with trend arrows, side-by-side & swipe `CompareOverlay`, loop playback, frame cache, `React.lazy` splitting, and hardened `ErrorBoundary`.
- **Containerization, CI/CD & Demo**: CPU/CUDA Dockerfiles, Nginx reverse proxy, `docker-compose.yml` (`gpu` profile), Python `3.11`/`3.12` CI matrix, tag-based release workflow, Playwright E2E, Locust load tests, and `make demo`.

## [0.2.0] - 2026-11-24
### Added
- `HybridCNNViT` (3D-CNN + Spectral ViT), `SpatialSpectralTemporalHybrid` 21-day forecasting, `extract-zones` CLI, temperature scaling (`ECE = 0.028`), MC Dropout uncertainty, robustness suite (`91.4/100`), TorchScript/ONNX export, and dashboard analytics/export UI.

## [0.1.0] - 2026-11-20
### Added
- PROSPECT-D synthetic 224-band cube generator, windowed GeoTIFF/HDF5/`memmap` I/O (`< 185 MB` RSS), Welford + Incremental PCA-32, 3D-CNN with SE attention, Focal Loss, sub-pixel GIS transforms/GCPs, and Deck.gl 9 + Mapbox GL 3D viewer.
