"""Disk result cache, canonical cache key hashing, TTL expiration, and ETag helpers."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any


def compute_cache_key(**params: Any) -> str:
    """Compute a deterministic SHA-256 hex key from canonicalized parameters."""
    canonical = json.dumps(params, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_etag(data: bytes | str) -> str:
    """Compute a strong HTTP ETag quoted hex digest for response payloads."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    digest = hashlib.sha256(raw).hexdigest()[:16]
    return f'"{digest}"'


def etag_matches(if_none_match: str | None, etag: str) -> bool:
    """Return True if an ``If-None-Match`` header matches ``etag`` (handles ``*``, weak, and lists)."""
    if not if_none_match:
        return False
    target = etag.strip()
    for candidate in if_none_match.split(","):
        token = candidate.strip()
        if token == "*":
            return True
        if token.startswith("W/"):
            token = token[2:].strip()
        if token == target:
            return True
    return False


class DiskResultCache:
    """Thread-safe JSON disk cache with per-entry TTL and scene-level invalidation."""

    def __init__(self, cache_dir: Path | str, default_ttl_seconds: float = 3600.0) -> None:
        self._dir = Path(cache_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._default_ttl = float(default_ttl_seconds)
        self._lock = threading.RLock()

    def _entry_path(self, key: str) -> Path:
        safe_key = "".join(c for c in key if c.isalnum() or c in ("-", "_"))
        if not safe_key:
            raise ValueError("Invalid cache key")
        return self._dir / f"{safe_key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        """Retrieve a cached payload if present and not expired; returns None otherwise."""
        path = self._entry_path(key)
        with self._lock:
            if not path.exists():
                return None
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                created_at = float(raw["created_at"])
                ttl = float(raw["ttl_seconds"])
                if ttl > 0 and (time.time() - created_at) > ttl:
                    path.unlink(missing_ok=True)
                    return None
                payload = raw.get("payload")
                return payload if isinstance(payload, dict) else None
            except (OSError, ValueError, KeyError, TypeError):
                path.unlink(missing_ok=True)
                return None

    def set(
        self,
        key: str,
        payload: dict[str, Any],
        *,
        scene_id: str | None = None,
        ttl_seconds: float | None = None,
    ) -> None:
        """Atomically write a payload to the disk cache with TTL metadata."""
        path = self._entry_path(key)
        ttl = self._default_ttl if ttl_seconds is None else float(ttl_seconds)
        envelope = {
            "created_at": time.time(),
            "ttl_seconds": ttl,
            "scene_id": scene_id,
            "payload": payload,
        }
        serialized = json.dumps(envelope, separators=(",", ":"))
        with self._lock:
            self._dir.mkdir(parents=True, exist_ok=True)
            tmp_path = self._dir / f".{path.name}.{uuid.uuid4().hex[:8]}.tmp"
            tmp_path.write_text(serialized, encoding="utf-8")
            os.replace(tmp_path, path)

    def invalidate(self, key: str) -> bool:
        """Invalidate a single cache key. Returns True if an entry existed."""
        path = self._entry_path(key)
        with self._lock:
            if path.exists():
                path.unlink(missing_ok=True)
                return True
            return False

    def invalidate_scene(self, scene_id: str) -> int:
        """Invalidate all cached entries associated with ``scene_id``."""
        removed = 0
        with self._lock:
            for entry in self._dir.glob("*.json"):
                try:
                    raw = json.loads(entry.read_text(encoding="utf-8"))
                    if raw.get("scene_id") == scene_id:
                        entry.unlink(missing_ok=True)
                        removed += 1
                except (OSError, ValueError):
                    continue
        return removed

    def clear(self) -> int:
        """Remove all entries from the disk cache."""
        removed = 0
        with self._lock:
            for entry in self._dir.glob("*.json"):
                entry.unlink(missing_ok=True)
                removed += 1
        return removed
