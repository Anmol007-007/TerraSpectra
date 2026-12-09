# Troubleshooting Guide

## `ModuleNotFoundError: No module named 'terraspectra'`
Install the package in editable mode or set `PYTHONPATH=src`:
```bash
pip install -e ".[dev,geo,ml]"
# or on Windows PowerShell:
$env:PYTHONPATH="src"; python -m pytest tests/
```

## `rasterio` / `GDAL` installation fails on Windows
TerraSpectra includes pure-Python/NumPy `.npz` and synthetic fallbacks for offline development and testing. Core ML, API, and CLI workflows run without GDAL binaries.

## Mapbox map blank in browser
Provide a Mapbox public token in `web/.env.local` (`VITE_MAPBOX_TOKEN=pk...`) or toggle offline/mock basemap mode.

## `401 Unauthorized` or `429 Rate Limit Exceeded` from API
- If `TS_API_KEY` is configured, pass `X-API-Key: <key>` or `Authorization: Bearer <key>`.
- Adjust `TS_RATE_LIMIT_RPM` in `.env` if running high-concurrency local tests.
