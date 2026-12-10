"""Full end-to-end API workflow test covering health, upload, timeline, predict, ETag, and metrics."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from terraspectra.api.main import create_app
from terraspectra.core.settings import settings

pytestmark = pytest.mark.api


def test_full_api_workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify end-to-end API flow from scene upload through prediction, ETag, and metrics."""
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/version").status_code == 200
        assert len(client.get("/v1/models").json()["models"]) >= 2

        up = client.post(
            "/v1/scenes/upload",
            files={"file": ("workflow_farm.tif", b"II*\x00" + b"\x00" * 64, "image/tiff")},
        )
        assert up.status_code == 201
        scene_id = up.json()["scene_id"]

        assert client.get(f"/v1/scenes/{scene_id}").status_code == 200
        tl = client.get(f"/v1/scenes/{scene_id}/timeline")
        assert tl.status_code == 200
        assert len(tl.json()["points"]) >= 4

        pred = client.post(
            "/v1/predict",
            json={"scene_id": scene_id, "horizon_days": 21, "threshold": 0.5},
        )
        assert pred.status_code == 202
        job_id = pred.json()["job_id"]

        status_val = "queued"
        for _ in range(200):
            st = client.get(f"/v1/jobs/{job_id}").json()
            status_val = st["status"]
            if status_val in ("succeeded", "failed", "cancelled"):
                break
            time.sleep(0.1)
        assert status_val == "succeeded"

        res = client.get(f"/v1/jobs/{job_id}/result")
        assert res.status_code == 200
        etag = res.headers["ETag"]
        assert client.get(f"/v1/jobs/{job_id}/result", headers={"If-None-Match": etag}).status_code == 304

        zones = client.get(f"/v1/jobs/{job_id}/zones")
        assert zones.status_code == 200
        assert zones.json()["type"] == "FeatureCollection"

        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        assert "terraspectra_http_requests_total" in metrics.text
