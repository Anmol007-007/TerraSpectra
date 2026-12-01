"""Structured JSON error logging and rotating file handler configuration."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from terraspectra.api.middleware import request_id_ctx


class StructuredJSONFormatter(logging.Formatter):
    """Format log records as single-line JSON with request correlation and error metadata."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", request_id_ctx.get()),
        }
        error_code = getattr(record, "error_code", None)
        if error_code is not None:
            payload["error_code"] = str(error_code)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_structured_logging(
    log_dir: Path | None = None,
    *,
    level: int = logging.INFO,
    max_bytes: int = 10_485_760,
    backup_count: int = 5,
) -> logging.Logger:
    """Configure ``terraspectra.api`` logger with JSON formatting and optional file rotation."""
    api_logger = logging.getLogger("terraspectra.api")
    api_logger.setLevel(level)
    formatter = StructuredJSONFormatter()

    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "terraspectra_api.log"
        has_rotating = any(
            isinstance(h, RotatingFileHandler) and Path(h.baseFilename) == log_file.resolve()
            for h in api_logger.handlers
        )
        if not has_rotating:
            handler = RotatingFileHandler(
                log_file,
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding="utf-8",
            )
            handler.setFormatter(formatter)
            api_logger.addHandler(handler)
    return api_logger
