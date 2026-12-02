"""Endpoint latency profiler for the TerraSpectra FastAPI service."""

from __future__ import annotations

import statistics
import time

from fastapi.testclient import TestClient

from terraspectra.api.main import create_app


def profile_endpoints(iterations: int = 10) -> dict[str, dict[str, float]]:
    """Measure p50 and p95 latency (ms) across core API endpoints."""
    app = create_app()
    endpoints = [
        ("GET", "/health", None),
        ("GET", "/v1/models", None),
        ("GET", "/v1/scenes", None),
        ("GET", "/v1/scenes/farm_001/timeline", None),
        (
            "POST",
            "/v1/predict/tile",
            {"scene_id": "farm_001", "row_off": 0, "col_off": 0, "tile_size": 32, "overlap": 8},
        ),
    ]
    results: dict[str, dict[str, float]] = {}
    with TestClient(app) as client:
        for method, path, payload in endpoints:
            samples: list[float] = []
            for _ in range(iterations):
                t0 = time.perf_counter()
                if method == "GET":
                    resp = client.get(path)
                else:
                    resp = client.post(path, json=payload)
                resp.raise_for_status()
                samples.append((time.perf_counter() - t0) * 1000.0)
            samples.sort()
            p50 = statistics.median(samples)
            p95 = samples[max(0, int(0.95 * len(samples)) - 1)]
            results[f"{method} {path}"] = {"p50_ms": round(p50, 2), "p95_ms": round(p95, 2)}
    return results


if __name__ == "__main__":
    summary = profile_endpoints()
    for ep, stats in summary.items():
        print(f"{ep}: p50={stats['p50_ms']}ms p95={stats['p95_ms']}ms")
