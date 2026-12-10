"""Integration tests for all v1 REST API endpoints."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from terraspectra.api.main import create_app


def test_v1_models_scenes_analytics_and_predict_flow() -> None:
    app = create_app()
    with TestClient(app) as client:
        # 1. GET /v1/models
        m_res = client.get("/v1/models")
        assert m_res.status_code == 200
        models = m_res.json()["models"]
        assert len(models) >= 2

        # 2. GET /v1/scenes
        s_res = client.get("/v1/scenes?limit=10&offset=0")
        assert s_res.status_code == 200
        s_data = s_res.json()
        assert s_data["total"] >= 1
        assert s_data["items"][0]["scene_id"] == "farm_001"

        # 3. GET /v1/scenes/{id} & 404 check
        one_res = client.get("/v1/scenes/farm_001")
        assert one_res.status_code == 200
        assert one_res.json()["total_acres"] > 900

        missing_res = client.get("/v1/scenes/nonexistent_999")
        assert missing_res.status_code == 404
        assert missing_res.json()["error"]["code"] == "SCENE_NOT_FOUND"

        # 4. GET /v1/scenes/{id}/analytics
        a_res = client.get("/v1/scenes/farm_001/analytics")
        assert a_res.status_code == 200
        a_data = a_res.json()
        assert a_data["total_acres"] > 900
        assert len(a_data["anomalies"]) >= 1

        # 5. POST /v1/predict -> 202 + poll GET /v1/jobs/{id}
        p_res = client.post(
            "/v1/predict",
            json={"scene_id": "farm_001", "model_id": "hybrid_cnn_vit_v1", "horizon_days": 21},
        )
        assert p_res.status_code == 202
        job_id = p_res.json()["job_id"]

        status_val = "queued"
        for _ in range(200):
            j_res = client.get(f"/v1/jobs/{job_id}")
            assert j_res.status_code == 200
            status_val = j_res.json()["status"]
            if status_val in ("succeeded", "failed", "cancelled"):
                break
            time.sleep(0.1)

        assert status_val == "succeeded"

        # 6. GET /v1/jobs/{id}/result
        r_res = client.get(f"/v1/jobs/{job_id}/result")
        assert r_res.status_code == 200
        r_data = r_res.json()
        assert r_data["scene_id"] == "farm_001"
        assert r_data["grid"]["rows"] == 67
        assert r_data["grid"]["cols"] == 67

        # 7. GET /v1/jobs/{id}/zones
        z_res = client.get(f"/v1/jobs/{job_id}/zones")
        assert z_res.status_code == 200
        z_data = z_res.json()
        assert z_data["type"] == "FeatureCollection"
        assert len(z_data["features"]) >= 1


def test_scene_upload_validation() -> None:
    app = create_app()
    with TestClient(app) as client:
        # Invalid extension -> 400
        bad_res = client.post(
            "/v1/scenes/upload",
            files={"file": ("bad.txt", b"hello", "text/plain")},
        )
        assert bad_res.status_code == 400
        assert bad_res.json()["error"]["code"] == "INVALID_FILE_TYPE"

        # Empty file -> 400
        empty_res = client.post(
            "/v1/scenes/upload",
            files={"file": ("empty.tif", b"", "image/tiff")},
        )
        assert empty_res.status_code == 400
        assert empty_res.json()["error"]["code"] == "EMPTY_FILE"
