"""Locust load test for TerraSpectra FastAPI inference and GIS endpoints."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

_F = TypeVar("_F", bound=Callable[..., object])

try:
    from locust import HttpUser, between, task
except ImportError:  # pragma: no cover - optional dev dependency

    class HttpUser:  # type: ignore[no-redef]
        """Fallback stub when locust is not installed."""

    def between(_a: float, _b: float) -> float:
        """Return a fixed wait time stub when locust is absent."""
        return 1.0

    def task(_weight: int = 1) -> Callable[[_F], _F]:
        """Return a no-op task decorator when locust is absent."""
        return lambda fn: fn


class TerraSpectraUser(HttpUser):
    """Simulated GIS dashboard user polling scenes, timelines, and tile predictions."""

    wait_time = between(0.5, 2.0)

    @task(3)
    def get_health_and_scenes(self) -> None:
        """Poll system health and paginated scene catalog."""
        self.client.get("/health")
        self.client.get("/v1/scenes?limit=20&offset=0")

    @task(2)
    def get_timeline_and_analytics(self) -> None:
        """Fetch historical spectral health timeline and farm analytics."""
        self.client.get("/v1/scenes/farm_001/timeline")
        self.client.get("/v1/scenes/farm_001/analytics")

    @task(1)
    def predict_single_tile(self) -> None:
        """Run synchronous single-tile prediction benchmark."""
        self.client.post(
            "/v1/predict/tile",
            json={
                "scene_id": "farm_001",
                "row_off": 0,
                "col_off": 0,
                "tile_size": 32,
                "overlap": 8,
            },
        )
