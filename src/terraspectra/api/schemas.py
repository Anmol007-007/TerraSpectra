"""Pydantic v2 request and response schemas for the TerraSpectra REST API."""

from __future__ import annotations

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

from terraspectra.core.schemas import JobStatus

T = TypeVar("T")


class ApiBase(BaseModel):
    """Base schema for API payloads."""

    model_config = ConfigDict(populate_by_name=True)


# ---------------------------------------------------------------------------
# Errors & System
# ---------------------------------------------------------------------------


class ErrorDetail(ApiBase):
    """Structured error payload matching docs/07_API_SPEC.md."""

    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error description")
    request_id: str | None = Field(default=None, description="Correlating X-Request-ID")


class ErrorResponse(ApiBase):
    """Top-level error response envelope."""

    error: ErrorDetail


class HealthResponse(ApiBase):
    """Liveness and compute device health check."""

    status: str = Field(default="ok")
    version: str
    device: str
    models_loaded: int


class VersionResponse(ApiBase):
    """Application and model version metadata."""

    app_version: str
    model_version: str
    api_prefix: str = "/v1"


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------


class PaginationParams(ApiBase):
    """Pagination query parameters."""

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class PaginatedResponse(ApiBase, Generic[T]):
    """Generic paginated response container."""

    items: list[T]
    total: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Models & Scenes
# ---------------------------------------------------------------------------


class ModelInfo(ApiBase):
    """Metadata for a loaded inference model."""

    model_id: str
    arch: str
    version: str
    device: str
    loaded: bool = True
    fp16: bool = False
    input_shape: list[int]


class ModelsListResponse(ApiBase):
    """Response for GET /v1/models."""

    models: list[ModelInfo]


class SceneSummary(ApiBase):
    """Catalog scene metadata and spatial extent."""

    scene_id: str
    farm_id: str = "farm_001"
    acquired_date: str
    sensor: str
    bands: int
    rows: int
    cols: int
    gsd_m: float = 30.0
    crs: str = "EPSG:4326"
    bounds: list[float] = Field(..., min_length=4, max_length=4)
    total_acres: float


class SceneListResponse(ApiBase):
    """Paginated response for GET /v1/scenes."""

    items: list[SceneSummary]
    total: int
    limit: int
    offset: int


class SceneUploadResponse(ApiBase):
    """Response for POST /v1/scenes/upload."""

    scene_id: str
    filename: str
    size_mb: float
    status: str = "uploaded"


# ---------------------------------------------------------------------------
# Prediction & Jobs
# ---------------------------------------------------------------------------


class PredictRequest(ApiBase):
    """Request payload for POST /v1/predict."""

    scene_id: str = Field(..., min_length=1, max_length=128)
    model_id: str | None = Field(default=None)
    horizon_days: int = Field(default=21, ge=1, le=30)
    tile_size: int = Field(default=256, ge=64, le=1024)
    overlap: int = Field(default=32, ge=0, le=128)
    threshold: float = Field(default=0.5, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_overlap_lt_tile(self) -> PredictRequest:
        """Ensure tile overlap is strictly smaller than tile_size."""
        if self.overlap >= self.tile_size:
            raise ValueError("overlap must be strictly less than tile_size")
        return self


class PredictAcceptedResponse(ApiBase):
    """HTTP 202 response when an async prediction job is queued."""

    job_id: str
    status: JobStatus
    scene_id: str
    submitted_at: str


class JobStatusResponse(ApiBase):
    """Response for GET /v1/jobs/{job_id}."""

    job_id: str
    scene_id: str
    status: JobStatus
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    tiles_total: int = Field(default=0, ge=0)
    tiles_completed: int = Field(default=0, ge=0)
    tiles_failed: int = Field(default=0, ge=0)
    current_stage: str = Field(default="queued")
    created_at: str
    completed_at: str | None = None
    error: str | None = None


class TilePredictRequest(ApiBase):
    """Request payload for synchronous single-tile inference (POST /v1/predict/tile)."""

    scene_id: str = Field(..., min_length=1, max_length=128)
    model_id: str | None = Field(default=None)
    row_off: int = Field(default=0, ge=0)
    col_off: int = Field(default=0, ge=0)
    tile_size: int = Field(default=64, ge=16, le=1024)
    overlap: int = Field(default=16, ge=0, le=256)
    horizon_days: int = Field(default=21, ge=1, le=30)
    threshold: float = Field(default=0.5, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_tile_overlap(self) -> TilePredictRequest:
        """Ensure overlap is strictly smaller than tile_size."""
        if self.overlap >= self.tile_size:
            raise ValueError("overlap must be strictly less than tile_size")
        return self


class TilePredictResponse(ApiBase):
    """Response payload for POST /v1/predict/tile."""

    scene_id: str
    model_id: str
    row_off: int
    col_off: int
    height: int
    width: int
    tile_size: int
    mean_risk: float
    max_risk: float
    inference_ms: float
    risk: list[list[float]]
    uncertainty: list[list[float]]


# ---------------------------------------------------------------------------
# GeoJSON & Result Contract
# ---------------------------------------------------------------------------


class GeoJSONPolygon(ApiBase):
    """GeoJSON Polygon geometry."""

    type: Literal["Polygon"] = "Polygon"
    coordinates: list[list[list[float]]]


class RiskZoneProperties(ApiBase):
    """Attributes for a detected blight risk zone."""

    zone_id: str
    id: str | None = None
    label: str = ""
    severity: str = "critical"
    area_acres: float
    pixel_count: int = 0
    mean_risk: float
    max_risk: float = 0.0
    lead_time_days: int = 21
    disease: str = "fungal_blight"
    recommended_action: str
    bbox: list[float] | None = None
    centroid: list[float] | None = None


class GeoJSONFeature(ApiBase):
    """GeoJSON Feature for a risk zone."""

    type: Literal["Feature"] = "Feature"
    geometry: GeoJSONPolygon
    properties: RiskZoneProperties


class GeoJSONFeatureCollection(ApiBase):
    """GeoJSON FeatureCollection for risk zones."""

    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[GeoJSONFeature]


class GridResult(ApiBase):
    """2D raster grid predictions for risk, severity, uncertainty, and state."""

    rows: int
    cols: int
    risk: list[list[float]]
    severity: list[list[float]]
    uncertainty: list[list[float]]
    state: list[list[int]]


class AcresByState(ApiBase):
    """Acreage breakdown across crop health classes."""

    healthy: float
    stressed: float
    diseased: float


class AnomalyItem(ApiBase):
    """Spectral chemical anomaly summary."""

    id: str
    label: str
    wavelength_nm: float
    delta: float
    severity: str
    affected_acres: float = 0.0


class AnalyticsResult(ApiBase):
    """Agronomic analytics summary for a scene or job."""

    total_acres: float
    acres_at_risk: float
    acres_by_state: AcresByState
    anomalies: list[AnomalyItem]
    hotspot_5acre_detected: bool = False
    mean_uncertainty: float = 0.0
    forecast_horizon_days: int = 21


class PredictResultResponse(ApiBase):
    """Full prediction result contract (GET /v1/jobs/{job_id}/result)."""

    scene_id: str
    model_version: str
    acquired: str
    horizon_days: int
    crs: str = "EPSG:4326"
    gsd_m: float = 30.0
    origin: list[float] = Field(..., min_length=2, max_length=2)
    cell_size_deg: list[float] = Field(..., min_length=2, max_length=2)
    grid: GridResult
    zones: GeoJSONFeatureCollection
    analytics: AnalyticsResult


class TimelinePoint(ApiBase):
    """Single acquisition entry in a scene's historical timeline."""

    date: str
    scene_id: str
    mean_health: float = Field(..., ge=0.0, le=1.0)
    mean_ndvi: float = Field(..., ge=-1.0, le=1.0)
    mean_risk: float = Field(..., ge=0.0, le=1.0)
    acres_at_risk: float = Field(..., ge=0.0)
    cloud_cover: float = Field(default=0.0, ge=0.0, le=1.0)


class SceneTimelineResponse(ApiBase):
    """Response for GET /v1/scenes/{scene_id}/timeline."""

    scene_id: str
    farm_id: str = "farm_001"
    points: list[TimelinePoint]
