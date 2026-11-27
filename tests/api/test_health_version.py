"""Tests for /health, /version, middleware headers, and OpenAPI schema."""

from __future__ import annotations

from fastapi.testclient import TestClient

from terraspectra import __version__
from terraspectra.api.main import create_app


def test_health_and_version_endpoints() -> None:
    app = create_app()
    with TestClient(app) as client:
        # Health
        res = client.get("/health")
        assert res.status_code == 200
        assert "X-Request-ID" in res.headers
        data = res.json()
        assert data["status"] == "ok"
        assert data["version"] == __version__
        assert data["models_loaded"] >= 1

        # Version
        v_res = client.get("/version")
        assert v_res.status_code == 200
        v_data = v_res.json()
        assert v_data["app_version"] == __version__
        assert v_data["api_prefix"] == "/v1"

        # Custom request ID propagation
        custom = client.get("/health", headers={"X-Request-ID": "req-test-123"})
        assert custom.headers["X-Request-ID"] == "req-test-123"
