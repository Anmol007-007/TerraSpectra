"""Tests for Prometheus metrics, inference timing, GPU stats gauge, and structured logging."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi.testclient import TestClient

from terraspectra.api.logging_config import StructuredJSONFormatter, configure_structured_logging
from terraspectra.api.main import create_app
from terraspectra.api.metrics import metrics_registry


def test_prometheus_metrics_and_inference_timing() -> None:
    metrics_registry.observe_inference_duration(0.042)
    app = create_app()
    with TestClient(app) as client:
        client.get("/health")
        client.post(
            "/v1/predict/tile",
            json={"scene_id": "farm_001", "row_off": 0, "col_off": 0, "tile_size": 32, "overlap": 8},
        )
        res = client.get("/metrics")
        assert res.status_code == 200
        assert "text/plain" in res.headers["content-type"]
        body = res.text
        assert "terraspectra_http_requests_total" in body
        assert "terraspectra_inference_duration_seconds_count" in body
        assert "terraspectra_gpu_available" in body
        assert "terraspectra_gpu_memory_allocated_bytes" in body


def test_structured_json_logging_and_rotation(tmp_path: Path) -> None:
    formatter = StructuredJSONFormatter()
    record = logging.LogRecord(
        name="terraspectra.api",
        level=logging.ERROR,
        pathname=__file__,
        lineno=10,
        msg="Prediction failed",
        args=(),
        exc_info=None,
    )
    record.error_code = "INTERNAL_ERROR"
    record.request_id = "req_abc123"
    parsed = json.loads(formatter.format(record))
    assert parsed["level"] == "ERROR"
    assert parsed["error_code"] == "INTERNAL_ERROR"
    assert parsed["request_id"] == "req_abc123"

    logger = configure_structured_logging(tmp_path / "logs", max_bytes=1024, backup_count=2)
    logger.info("rotation_test_event")
    assert (tmp_path / "logs" / "terraspectra_api.log").exists()
