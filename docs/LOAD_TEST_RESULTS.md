# TerraSpectra Load & Profiling Results

## Profiling & Load Test Setup

- **Endpoint Profiler**: `python scripts/profile_api.py` (in-process `TestClient` latency benchmark)
- **Locust Load Test**: `locust -f tests/perf/locustfile.py --headless -u 20 -r 5 -t 60s --host http://localhost:8000`

## Endpoint Profiler Baseline (`scripts/profile_api.py`, 10 iterations)

| Endpoint | p50 (ms) | p95 (ms) |
|---|---|---|
| `GET /health` | 6.64 | 8.15 |
| `GET /v1/models` | 7.64 | 9.92 |
| `GET /v1/scenes` | 9.35 | 10.50 |
| `GET /v1/scenes/farm_001/timeline` | 8.85 | 12.11 |
| `POST /v1/predict/tile` | 103.02 | 107.35 |

## Applied Optimizations (Day 19)

1. **Model Registry Caching across Lifespans**: `ModelRegistryService.startup()` (`src/terraspectra/api/services/registry.py`) skips redundant model instantiation and warmup when models are already loaded for the active compute device, eliminating repeated startup overhead.
2. **Vectorized Risk Surface Generation**: `generate_demo_risk_map()` (`src/terraspectra/cli/main.py`) replaced nested Python pixel loops with vectorized `numpy.ogrid` boolean masking.
3. **Frontend Bundle Splitting & Lazy Loading**: `web/vite.config.ts` splits `react-vendor`, `mapbox-vendor`, `deckgl-vendor`, and `charts-vendor` chunks, and `web/src/App.tsx` lazy-loads `MapContainer`, `RightSidebar`, and `TimelineSlider` via `React.lazy` + `Suspense`.
4. **Disk Result Cache & ETag Short-Circuit**: Repeated `/v1/predict` requests hit `DiskResultCache`, and `/v1/jobs/{job_id}/result` / `/zones` return `304 Not Modified` on matching `If-None-Match` ETags.
