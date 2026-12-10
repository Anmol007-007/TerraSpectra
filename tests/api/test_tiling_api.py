"""API tests for POST /v1/predict/tile, job tile progress, cancellation, and timeline."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from terraspectra.api.main import app

pytestmark = pytest.mark.api


def test_predict_tile_endpoint_success_and_validation() -> None:
    with TestClient(app) as client:
        resp = client.post(
            "/v1/predict/tile",
            json={
                "scene_id": "farm_001",
                "row_off": 0,
                "col_off": 0,
                "tile_size": 32,
                "overlap": 8,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["scene_id"] == "farm_001"
        assert body["height"] == 32
        assert body["width"] == 32
        assert len(body["risk"]) == 32
        assert len(body["risk"][0]) == 32
        assert 0.0 <= body["mean_risk"] <= 1.0

        # Out-of-bounds tile offset -> 400
        oob = client.post(
            "/v1/predict/tile",
            json={"scene_id": "farm_001", "row_off": 9999, "col_off": 0, "tile_size": 32},
        )
        assert oob.status_code == 400
        assert oob.json()["error"]["code"] == "TILE_OUT_OF_BOUNDS"

        # Invalid overlap >= tile_size -> 422
        bad = client.post(
            "/v1/predict/tile",
            json={"scene_id": "farm_001", "tile_size": 32, "overlap": 32},
        )
        assert bad.status_code == 422


def test_async_job_tile_progress_counters_and_cancellation() -> None:
    with TestClient(app) as client:
        sub = client.post(
            "/v1/predict",
            json={"scene_id": "farm_001", "tile_size": 64, "overlap": 16},
        )
        assert sub.status_code == 202
        job_id = sub.json()["job_id"]

        # Poll until succeeded
        status_body = None
        for _ in range(200):
            r = client.get(f"/v1/jobs/{job_id}")
            assert r.status_code == 200
            status_body = r.json()
            if status_body["status"] in ("succeeded", "failed", "cancelled"):
                break
            time.sleep(0.1)

        assert status_body is not None
        assert status_body["status"] == "succeeded"
        assert status_body["tiles_total"] >= 1
        assert status_body["tiles_completed"] == status_body["tiles_total"]
        assert status_body["current_stage"] == "completed"

        # Submit another job and cancel it
        sub2 = client.post("/v1/predict", json={"scene_id": "farm_001"})
        job_id2 = sub2.json()["job_id"]
        cancel_resp = client.delete(f"/v1/jobs/{job_id2}")
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] in {"cancelled", "succeeded"}


def test_scene_timeline_endpoint() -> None:
    with TestClient(app) as client:
        resp = client.get("/v1/scenes/farm_001/timeline")
        assert resp.status_code == 200
        data = resp.json()
        assert data["scene_id"] == "farm_001"
        assert len(data["points"]) == 6
        assert data["points"][-1]["date"] == "2026-06-01"
