"""FastAPI dependency injection providers."""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

from terraspectra.core.settings import Settings, settings

if TYPE_CHECKING:
    from terraspectra.api.services.jobs import JobService
    from terraspectra.api.services.registry import ModelRegistryService
    from terraspectra.data.catalog import SceneCatalog


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return application settings singleton."""
    return settings


def get_model_service() -> ModelRegistryService:
    """Return singleton ModelRegistryService instance."""
    from terraspectra.api.services.registry import model_service

    return model_service


def get_job_service() -> JobService:
    """Return singleton JobService instance."""
    from terraspectra.api.services.jobs import job_service

    return job_service


def get_scene_catalog() -> SceneCatalog:
    """Return SceneCatalog populated from disk or with default demo scene."""
    from terraspectra.core.schemas import GeoBounds, SceneMetadata
    from terraspectra.data.catalog import SceneCatalog

    cfg = get_settings()
    catalog = SceneCatalog.load(cfg.catalog_path)
    if not catalog.list_scenes():
        # Ensure offline demonstration farm_001 is always available
        catalog.add(
            SceneMetadata(
                scene_id="farm_001",
                path=str(cfg.synthetic_data_dir / "farm_001.tif"),
                format="GeoTIFF",
                bands=224,
                rows=67,
                cols=67,
                crs="EPSG:4326",
                bounds=GeoBounds(
                    west=77.0900,
                    south=28.6100,
                    east=77.1105,
                    north=28.6285,
                    crs="EPSG:4326",
                ),
                gsd_m=30.0,
                acquired_date="2026-06-01",
                sensor="Hyperion-Synth",
                size_mb=4.2,
            )
        )
    return catalog
