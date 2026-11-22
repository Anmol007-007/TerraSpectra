"""Domain models and Pydantic schemas for TerraSpectra."""

from __future__ import annotations

from enum import Enum, IntEnum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class JobStatus(str, Enum):
    """Status lifecycle of an asynchronous inference job."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
class PixelState(IntEnum):
    """Crop plant health condition classification for pixels."""

    HEALTHY = 0
    PRE_SYMPTOMATIC = 1
    VISIBLY_DISEASED = 2
    INVALID = 255
class _Base(BaseModel):
    """Shared base model: forbid extra fields, use attribute access."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class GeoBounds(_Base):
    """Geographic spatial bounding box coordinates in WGS-84 or projected CRS."""

    west: float = Field(..., description="Westernmost longitude / X min")
    south: float = Field(..., description="Southernmost latitude / Y min")
    east: float = Field(..., description="Easternmost longitude / X max")
    north: float = Field(..., description="Northernmost latitude / Y max")
    crs: str = Field(default="EPSG:4326", description="Coordinate reference system")

    @property
    def tuple(self) -> tuple[float, float, float, float]:
        """Return (west, south, east, north) tuple."""
        return (self.west, self.south, self.east, self.north)


class BandInfo(_Base):
    """Wavelength metadata for a single spectral band."""

    index: int = Field(..., description="0-based channel index in the cube")
    wavelength_nm: float = Field(..., description="Centre wavelength in nanometres")
    fwhm_nm: float | None = Field(default=None, description="Full-width at half-maximum")
    is_valid: bool = Field(default=True, description="False if water vapour or high noise band")


class WavelengthGrid(_Base):
    """Full spectral definition of a sensor or synthetic cube."""

    n_bands: int = Field(..., description="Total count of bands")
    wavelengths_nm: list[float] = Field(..., description="List of band centre wavelengths")
    valid_mask: list[bool] = Field(..., description="Boolean validity flags per band")


class SceneMetadata(_Base):
    """Metadata catalog record for an acquired or synthetic hyperspectral scene."""

    scene_id: str = Field(..., description="Unique alphanumeric scene identifier")
    path: str = Field(..., description="Relative or absolute path to raster file")
    format: str = Field(default="GeoTIFF", description="Storage format ('GeoTIFF' or 'HDF5')")
    bands: int = Field(..., description="Number of spectral bands")
    rows: int = Field(..., description="Height in pixels")
    cols: int = Field(..., description="Width in pixels")
    crs: str = Field(..., description="Coordinate Reference System string")
    bounds: GeoBounds = Field(..., description="Spatial extent of the scene")
    gsd_m: float = Field(default=30.0, description="Ground sampling distance in metres")
    acquired_date: str = Field(..., description="ISO 8601 acquisition timestamp")
    sensor: str = Field(default="Synthetic", description="Sensor name")
    size_mb: float = Field(..., description="File size in megabytes")


class TileSpec(_Base):
    """Window specification for tiling large rasters during inference."""

    row_start: int = Field(..., description="Starting row index in the scene")
    col_start: int = Field(..., description="Starting column index in the scene")
    height: int = Field(..., description="Tile height in pixels")
    width: int = Field(..., description="Tile width in pixels")
    pad_bottom: int = Field(default=0, description="Padding added to bottom edge")
    pad_right: int = Field(default=0, description="Padding added to right edge")


class Job(_Base):
    """Asynchronous prediction job tracking model."""

    job_id: str = Field(..., description="Unique job UUID")
    scene_id: str = Field(..., description="Target scene identifier")
    status: JobStatus = Field(default=JobStatus.QUEUED, description="Execution status")
    progress: float = Field(default=0.0, ge=0.0, le=1.0, description="Progress fraction 0-1")
    created_at: str = Field(..., description="Job submission ISO timestamp")
    completed_at: str | None = Field(default=None, description="Completion ISO timestamp")
    error: str | None = Field(default=None, description="Error message if failed")
    result: dict[str, Any] | None = Field(default=None, description="Result payload if succeeded")


class RiskZone(_Base):
    """Vector polygon risk zone (e.g. 5-acre fungal blight outbreak area)."""

    zone_id: str = Field(..., description="Unique identifier for the detected risk zone")
    area_acres: float = Field(..., description="Calculated area of the zone in acres")
    mean_risk: float = Field(..., ge=0.0, le=1.0, description="Mean disease probability")
    lead_time_days: int = Field(default=21, description="Forecasted days before visible symptoms")
    disease: str = Field(default="fungal_blight", description="Identified disease type")
    recommended_action: str = Field(
        default="Targeted preventative fungicide application",
        description="Prescribed mitigation action",
    )
    geometry: dict[str, Any] = Field(..., description="GeoJSON polygon geometry")


class Anomaly(_Base):
    """Spectral anomaly detection indicator."""

    id: str = Field(..., description="Anomaly code identifier")
    label: str = Field(..., description="Human-readable anomaly name")
    wavelength_nm: float = Field(..., description="Associated diagnostic wavelength in nm")
    delta: float = Field(..., description="Deviation from baseline healthy reflectance")
    severity: str = Field(default="medium", description="Severity tier ('low', 'medium', 'high')")


class AnalyticsSummary(_Base):
    """Farm-level acreage risk analytics breakdown."""

    total_acres: float = Field(default=1000.0, description="Total assessed farm acreage")
    acres_at_risk: float = Field(..., description="Acreage classified at high risk")
    acres_by_state: dict[str, float] = Field(
        ..., description="Acreage mapped by state ('healthy', 'stressed', 'diseased')"
    )
    anomalies: list[Anomaly] = Field(default_factory=list, description="List of detected anomalies")


class AblationModelType(str, Enum):
    """Model architecture variants evaluated in ablation studies."""

    CNN_ONLY = "cnn_only"
    VIT_ONLY = "vit_only"
    HYBRID = "hybrid"


class AblationConfig(_Base):
    """Configuration specification for an ablation experiment run."""

    name: str = Field(..., description="Unique experiment name")
    model_type: AblationModelType = Field(..., description="Architecture archetype")
    pca_components: int | None = Field(
        default=None, description="Number of PCA spectral components (e.g. 16, 32, 64) or None"
    )
    patch_size: int = Field(default=11, description="Spatial patch dimension (7, 11, or 15)")
    band_group_size: int = Field(default=4, description="Spectral band grouping size")
    in_channels: int = Field(default=1, description="Input spatial-spectral channel count")
    num_classes: int = Field(default=3, description="Number of plant health condition classes")
    epochs: int = Field(default=20, description="Training epochs")
    learning_rate: float = Field(default=1e-4, description="Base learning rate")
    batch_size: int = Field(default=32, description="Batch size for training and eval")
    notes: str = Field(default="", description="Experimental hypothesis or variation notes")


class AblationResultRecord(_Base):
    """Metrics and profiling outputs collected from an ablation run."""

    name: str = Field(..., description="Experiment run name")
    model_type: str = Field(..., description="Architecture evaluated")
    pca_components: int | None = Field(default=None, description="PCA components if applied")
    patch_size: int = Field(..., description="Spatial patch size")
    band_group_size: int = Field(..., description="Band group size")
    params_m: float = Field(..., description="Total model parameters in millions")
    macro_f1: float = Field(..., description="Macro-averaged F1 test score")
    val_loss: float = Field(..., description="Validation loss")
    lead_time_days: float = Field(..., description="Forecast lead time capability in days")
    latency_ms: float = Field(..., description="Average inference latency per patch in ms")
    throughput_fps: float = Field(..., description="Inference throughput in patches/sec")
    memory_mb: float = Field(..., description="Peak memory consumption in MB")
