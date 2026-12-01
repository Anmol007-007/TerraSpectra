"""Security tests: API key auth, rate limiting, upload limits, path traversal, and CORS."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from terraspectra.api.main import create_app
from terraspectra.api.security import ensure_safe_path, sanitize_filename, validate_file_type
from terraspectra.core.settings import settings


def test_filename_sanitization_and_path_traversal_guard(tmp_path: Path) -> None:
    assert sanitize_filename("../../etc/passwd.tif") == "passwd.tif"
    assert sanitize_filename("my scene (1).h5") == "my_scene__1_.h5"

    with pytest.raises(HTTPException) as exc_info:
        sanitize_filename("..")
    assert exc_info.value.status_code == 400

    with pytest.raises(HTTPException) as ext_exc:
        validate_file_type("malware.exe", "application/x-msdownload")
    assert ext_exc.value.status_code == 400

    base = tmp_path / "raw"
    base.mkdir()
    safe = ensure_safe_path(base, base / "valid.tif")
    assert safe.is_relative_to(base.resolve())

    with pytest.raises(HTTPException) as trav_exc:
        ensure_safe_path(base, base / ".." / "secret.txt")
    assert trav_exc.value.status_code == 400


def test_api_key_auth_and_cors() -> None:
    app = create_app(api_key="secret-token-123")
    with TestClient(app) as client:
        # Public /health stays accessible without key
        h_res = client.get("/health")
        assert h_res.status_code == 200

        # Protected /v1/* requires key
        no_auth = client.get("/v1/scenes")
        assert no_auth.status_code == 401
        assert no_auth.json()["error"]["code"] == "UNAUTHORIZED"

        ok_header = client.get("/v1/scenes", headers={"X-API-Key": "secret-token-123"})
        assert ok_header.status_code == 200

        ok_bearer = client.get(
            "/v1/scenes", headers={"Authorization": "Bearer secret-token-123"}
        )
        assert ok_bearer.status_code == 200

        # CORS preflight check
        cors = client.options(
            "/v1/scenes",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert cors.status_code == 200
        assert cors.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_rate_limiting_and_upload_size_limit(tmp_path: Path, monkeypatch: object) -> None:
    monkeypatch.setattr(settings, "data_dir", tmp_path)  # type: ignore[attr-defined]
    monkeypatch.setattr(settings, "max_upload_mb", 0)  # type: ignore[attr-defined]

    app = create_app(rate_limit_rpm=3)
    with TestClient(app) as client:
        # Upload size limit -> 413
        big_res = client.post(
            "/v1/scenes/upload",
            files={"file": ("oversize.tif", b"1234", "image/tiff")},
        )
        assert big_res.status_code == 413
        assert big_res.json()["error"]["code"] == "FILE_TOO_LARGE"

        assert client.get("/v1/models").status_code == 200
        assert client.get("/v1/models").status_code == 200
        limited = client.get("/v1/models")
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in limited.headers
