#!/usr/bin/env python3
"""Generate mock prediction result JSON for farm_001 matching docs/07_API_SPEC.md."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np

def generate_mock_result() -> None:
    min_lon, min_lat = 77.0900, 28.6100
    max_lon, max_lat = 77.1105, 28.6285
    rows, cols = 40, 40  # 1600 cells for fast web rendering

    lons = np.linspace(min_lon, max_lon, cols)
    lats = np.linspace(max_lat, min_lat, rows)  # North to south

    # 5-acre hotspot centered at row 24, col 24 (radius ~3.5 cells -> ~23 pixels = 5.1 acres)
    center_r, center_c = 24, 24
    radius = 3.5

    cells = []
    healthy_count = 0
    pre_sym_count = 0
    diseased_count = 0
    high_risk_count = 0

    for r in range(rows):
        for c in range(cols):
            lon = float(lons[c])
            lat = float(lats[r])
            dist = np.sqrt((r - center_r) ** 2 + (c - center_c) ** 2)

            if dist <= radius:
                # Inside 5-acre high-risk zone
                risk = float(np.clip(0.85 - 0.05 * dist + np.random.uniform(-0.02, 0.02), 0.65, 0.95))
                severity = float(np.clip(0.70 - 0.08 * dist, 0.40, 0.88))
                uncertainty = float(np.random.uniform(0.05, 0.12))
                state = 1 if dist > 1.2 else 2
                days_to_symptoms = 0.0 if state == 2 else float(np.clip(18.0 - 2.0 * dist, 7.0, 21.0))
                high_risk_count += 1
            elif dist <= radius + 3.0:
                # Pre-symptomatic buffer zone (21-day window)
                risk = float(np.clip(0.55 - 0.10 * (dist - radius), 0.28, 0.62))
                severity = float(np.clip(0.35 - 0.06 * (dist - radius), 0.15, 0.40))
                uncertainty = float(np.random.uniform(0.10, 0.22))
                state = 1
                days_to_symptoms = float(np.clip(21.0 - (dist - radius), 14.0, 21.0))
            else:
                # Healthy background
                risk = float(np.random.uniform(0.02, 0.18))
                severity = float(np.random.uniform(0.0, 0.10))
                uncertainty = float(np.random.uniform(0.02, 0.08))
                state = 0
                days_to_symptoms = None

            if state == 0:
                healthy_count += 1
            elif state == 1:
                pre_sym_count += 1
            else:
                diseased_count += 1

            cell = {
                "r": r,
                "c": c,
                "lon": round(lon, 6),
                "lat": round(lat, 6),
                "risk": round(risk, 4),
                "severity": round(severity, 4),
                "uncertainty": round(uncertainty, 4),
                "state": state,
            }
            if days_to_symptoms is not None:
                cell["days_to_symptoms"] = round(days_to_symptoms, 1)

            cells.append(cell)

    total_cells = rows * cols
    acres_per_pixel = 900.0 / 4046.8564  # ~0.2224 acre
    high_risk_acreage = round(high_risk_count * acres_per_pixel, 1)

    payload = {
        "scene_id": "scene_20261115_farm001",
        "farm_id": "farm_001",
        "timestamp": "2026-11-15T00:00:00Z",
        "forecast_horizon_days": 21,
        "grid_shape": [rows, cols],
        "cell_size_m": 30,
        "bounds": [min_lon, min_lat, max_lon, max_lat],
        "hotspot_5acre_detected": True,
        "hotspot_acres": high_risk_acreage,
        "summary": {
            "healthy_pct": round((healthy_count / total_cells) * 100, 1),
            "pre_symptomatic_pct": round((pre_sym_count / total_cells) * 100, 1),
            "diseased_pct": round((diseased_count / total_cells) * 100, 1),
            "mean_uncertainty": 0.084,
            "high_risk_pixel_count": high_risk_count,
            "high_risk_acreage": high_risk_acreage,
        },
        "cells": cells,
    }

    out_path = Path("web/src/api/mocks/farm_001_result.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"Generated mock prediction result at {out_path} ({len(cells)} cells, {high_risk_acreage} acres hotspot)")

if __name__ == "__main__":
    generate_mock_result()
