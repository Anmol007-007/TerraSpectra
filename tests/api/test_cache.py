"""Tests for disk result cache, key hashing, TTL, invalidation, ETag, gzip, and Range requests."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from terraspectra.api.main import create_app
from terraspectra.api.services.cache import DiskResultCache, compute_cache_key, compute_etag
from terraspectra.core.settings import settings


def test_cache_key_hashing_and_disk_cache_ttl(tmp_path: Path) -> None:
    k1 = compute_cache_key(scene_id="farm_001", horizon_days=21, threshold=0.5)
    k2 = compute_cache_key(threshold=0.5, horizon_days=21, scene_id="farm_001")
    k3 = compute_cache_key(scene_id="farm_002", horizon_days=21, threshold=0.5)
    assert k1 == k2
    assert k1 != k3

    cache = DiskResultCache(tmp_path / "cache", default_ttl_seconds=60.0)
    cache.set(k1, {"value": 42}, scene_id="farm_001")
    assert cache.get(k1) == {"value": 42}

    # TTL expiration
    cache.set("expired_key", {"value": 99}, scene_id="farm_001", ttl_seconds=0.01)
    time.sleep(0.03)
    assert cache.get("expired_key") is None

    # Invalidation
    cache.set("k_a", {"a": 1}, scene_id="farm_001")
    cache.set("k_b", {"b": 2}, scene_id="farm_002")
    assert cache.invalidate_scene("farm_001") >= 1
    assert cache.get("k_a") is None
    assert cache.get("k_b") == {"b": 2}
    assert cache.invalidate("k_b") is True
    assert cache.get("k_b") is None


def test_etag_and_gzip_responses() -> None:
    etag = compute_etag(b"hello-world")
    assert etag.startswith('"') and etag.endswith('"')

    app = create_app()
    with TestClient(app) as client:
        p_res = client.post("/v1/predict", json={"scene_id": "farm_001"})
        assert p_res.status_code == 202
        job_id = p_res.json()["job_id"]
        for _ in range(200):
            st = client.get(f"/v1/jobs/{job_id}").json()["status"]
            if st in ("succeeded", "failed", "cancelled"):
                break
            time.sleep(0.1)
        assert st == "succeeded"

        r1 = client.get(f"/v1/jobs/{job_id}/result", headers={"Accept-Encoding": "gzip"})
        assert r1.status_code == 200
        assert "etag" in {k.lower() for k in r1.headers}
        resp_etag = r1.headers["ETag"]

        r2 = client.get(
            f"/v1/jobs/{job_id}/result",
            headers={"If-None-Match": resp_etag},
        )
        assert r2.status_code == 304


def test_raster_range_requests(tmp_path: Path, monkeypatch: object) -> None:
    monkeypatch.setattr(settings, "data_dir", tmp_path)  # type: ignore[attr-defined]
    app = create_app()
    payload = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    with TestClient(app) as client:
        up = client.post(
            "/v1/scenes/upload",
            files={"file": ("range_test.tif", payload, "image/tiff")},
        )
        assert up.status_code == 201
        scene_id = up.json()["scene_id"]

        # Full response
        full = client.get(f"/v1/scenes/{scene_id}/raster")
        assert full.status_code == 200
        assert full.headers.get("Accept-Ranges") == "bytes"
        assert full.content == payload

        # Partial Range response
        part = client.get(f"/v1/scenes/{scene_id}/raster", headers={"Range": "bytes=0-9"})
        assert part.status_code == 206
        assert part.headers["Content-Range"] == f"bytes 0-9/{len(payload)}"
        assert part.content == b"0123456789"

        # Invalid Range -> 416
        bad_range = client.get(f"/v1/scenes/{scene_id}/raster", headers={"Range": "bytes=999-1005"})
        assert bad_range.status_code == 416
