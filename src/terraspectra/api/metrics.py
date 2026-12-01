"""Prometheus-compatible metrics registry, GPU stats gauge, and /metrics endpoint."""

from __future__ import annotations

import threading
from collections import defaultdict

import torch
from fastapi import APIRouter, Response

router = APIRouter(tags=["system"])

_HISTOGRAM_BUCKETS = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


class MetricsRegistry:
    """Thread-safe in-process Prometheus text exposition metrics registry."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._http_requests: dict[tuple[str, str, int], int] = defaultdict(int)
        self._jobs_total: dict[str, int] = defaultdict(int)
        self._inference_buckets: dict[float, int] = {b: 0 for b in _HISTOGRAM_BUCKETS}
        self._inference_count: int = 0
        self._inference_sum: float = 0.0

    def inc_http_request(self, method: str, path: str, status_code: int) -> None:
        """Increment HTTP request counter."""
        with self._lock:
            self._http_requests[(method.upper(), path, status_code)] += 1

    def inc_job_status(self, status_name: str) -> None:
        """Increment job lifecycle counter for a status."""
        with self._lock:
            self._jobs_total[status_name] += 1

    def observe_inference_duration(self, duration_seconds: float) -> None:
        """Record an inference duration observation in seconds."""
        dur = max(0.0, float(duration_seconds))
        with self._lock:
            self._inference_count += 1
            self._inference_sum += dur
            for b in _HISTOGRAM_BUCKETS:
                if dur <= b:
                    self._inference_buckets[b] += 1

    @staticmethod
    def sample_gpu_stats() -> dict[str, float]:
        """Collect current CUDA GPU availability and memory stats (0.0 when CPU-only)."""
        if torch.cuda.is_available():
            try:
                allocated = float(torch.cuda.memory_allocated())
                reserved = float(torch.cuda.memory_reserved())
                return {
                    "gpu_available": 1.0,
                    "gpu_memory_allocated_bytes": allocated,
                    "gpu_memory_reserved_bytes": reserved,
                }
            except Exception:
                pass
        return {
            "gpu_available": 0.0,
            "gpu_memory_allocated_bytes": 0.0,
            "gpu_memory_reserved_bytes": 0.0,
        }

    def render_prometheus(self) -> str:
        """Render all registered metrics in Prometheus text exposition format 0.0.4."""
        lines: list[str] = []
        gpu = self.sample_gpu_stats()
        with self._lock:
            lines.append("# HELP terraspectra_http_requests_total Total HTTP requests handled.")
            lines.append("# TYPE terraspectra_http_requests_total counter")
            for (method, path, code), count in sorted(self._http_requests.items()):
                lines.append(
                    f'terraspectra_http_requests_total{{method="{method}",path="{path}",status="{code}"}} {count}'
                )

            lines.append("# HELP terraspectra_jobs_total Total prediction jobs by status.")
            lines.append("# TYPE terraspectra_jobs_total counter")
            for status_name, count in sorted(self._jobs_total.items()):
                lines.append(f'terraspectra_jobs_total{{status="{status_name}"}} {count}')

            lines.append("# HELP terraspectra_inference_duration_seconds Inference duration in seconds.")
            lines.append("# TYPE terraspectra_inference_duration_seconds histogram")
            for b in _HISTOGRAM_BUCKETS:
                lines.append(
                    f'terraspectra_inference_duration_seconds_bucket{{le="{b}"}} {self._inference_buckets[b]}'
                )
            lines.append(
                f'terraspectra_inference_duration_seconds_bucket{{le="+Inf"}} {self._inference_count}'
            )
            lines.append(f"terraspectra_inference_duration_seconds_sum {self._inference_sum:.6f}")
            lines.append(f"terraspectra_inference_duration_seconds_count {self._inference_count}")

        lines.append("# HELP terraspectra_gpu_available Whether CUDA GPU is available (1 or 0).")
        lines.append("# TYPE terraspectra_gpu_available gauge")
        lines.append(f"terraspectra_gpu_available {gpu['gpu_available']:.1f}")

        lines.append("# HELP terraspectra_gpu_memory_allocated_bytes CUDA memory allocated in bytes.")
        lines.append("# TYPE terraspectra_gpu_memory_allocated_bytes gauge")
        lines.append(f"terraspectra_gpu_memory_allocated_bytes {gpu['gpu_memory_allocated_bytes']:.0f}")

        lines.append("# HELP terraspectra_gpu_memory_reserved_bytes CUDA memory reserved in bytes.")
        lines.append("# TYPE terraspectra_gpu_memory_reserved_bytes gauge")
        lines.append(f"terraspectra_gpu_memory_reserved_bytes {gpu['gpu_memory_reserved_bytes']:.0f}")

        return "\n".join(lines) + "\n"


metrics_registry = MetricsRegistry()


@router.get("/metrics", include_in_schema=False)
async def prometheus_metrics() -> Response:
    """Expose Prometheus-format API, inference timing, and GPU metrics."""
    return Response(
        content=metrics_registry.render_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
