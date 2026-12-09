# TerraSpectra Quickstart Guide

## 1. Local Offline Setup

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,geo,ml]"
```

## 2. Run the One-Command Demo

```bash
make demo
```

This runs `scripts/run_demo.py`, which:
1. Generates a synthetic 1,000-acre (`67×67`, 224-band) hyperspectral scene (`farm_001`) with a 5-acre fungal blight hotspot (`21`-day forecast lead).
2. Extracts GeoJSON risk zones and verifies the 5-acre hotspot footprint.
3. Exercises the FastAPI `/v1/predict` -> `/v1/jobs/{job_id}/result` workflow in-process.

## 3. Start Services Manually

```bash
# Terminal 1: FastAPI backend
uvicorn terraspectra.api.main:app --host 0.0.0.0 --port 8000

# Terminal 2: React + Deck.gl dashboard
cd web && npm install && npm run dev
```

Open `http://localhost:5173` (or `http://localhost:8000/docs` for Swagger UI).
