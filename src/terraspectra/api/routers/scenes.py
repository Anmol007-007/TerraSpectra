"""Scene catalog listing, metadata lookup, and raster upload endpoints."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, status

from terraspectra.api.deps import get_scene_catalog, get_settings
from terraspectra.api.schemas import SceneListResponse, SceneSummary, SceneUploadResponse
from terraspectra.core.constants import GSD_METRES, M2_PER_ACRE
from terraspectra.core.paths import ensure_dir
from terraspectra.core.schemas import GeoBounds, SceneMetadata
from terraspectra.core.settings import Settings
from terraspectra.data.catalog import SceneCatalog

router = APIRouter(prefix="/v1/scenes", tags=["scenes"])

ALLOWED_EXTENSIONS = {".tif", ".tiff", ".h5", ".hdf5", ".npz"}


def _to_summary(meta: SceneMetadata) -> SceneSummary:
    acres_per_px = (meta.gsd_m * meta.gsd_m) / M2_PER_ACRE
    total_acres = round(meta.rows * meta.cols * acres_per_px, 2)
    return SceneSummary(
        scene_id=meta.scene_id,
        farm_id="farm_001",
        acquired_date=meta.acquired_date,
        sensor=meta.sensor,
        bands=meta.bands,
        rows=meta.rows,
        cols=meta.cols,
        gsd_m=meta.gsd_m,
        crs=meta.crs,
        bounds=list(meta.bounds.tuple),
        total_acres=total_acres,
    )


@router.get("", response_model=SceneListResponse)
async def list_scenes(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    catalog: SceneCatalog = Depends(get_scene_catalog),
) -> SceneListResponse:
    """List cataloged hyperspectral scenes with pagination."""
    all_scenes = catalog.list_scenes()
    sliced = all_scenes[offset : offset + limit]
    return SceneListResponse(
        items=[_to_summary(s) for s in sliced],
        total=len(all_scenes),
        limit=limit,
        offset=offset,
    )


@router.get("/{scene_id}", response_model=SceneSummary)
async def get_scene(
    scene_id: str,
    catalog: SceneCatalog = Depends(get_scene_catalog),
) -> SceneSummary:
    """Retrieve metadata and spatial bounds for a single scene."""
    meta = catalog.get(scene_id)
    if meta is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "SCENE_NOT_FOUND", "message": f"Scene '{scene_id}' not found"},
        )
    return _to_summary(meta)


@router.post("/upload", response_model=SceneUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_scene(
    file: UploadFile,
    cfg: Settings = Depends(get_settings),
    catalog: SceneCatalog = Depends(get_scene_catalog),
) -> SceneUploadResponse:
    """Upload a GeoTIFF or HDF5 hyperspectral raster cube with streaming size and path checks."""
    raw_name = Path(file.filename or "upload.tif").name
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_FILE_TYPE",
                "message": f"Unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
            },
        )

    ensure_dir(cfg.raw_data_dir)
    unique_name = f"{uuid.uuid4().hex[:8]}_{safe_name}"
    dest = (cfg.raw_data_dir / unique_name).resolve()
    if not dest.is_relative_to(cfg.raw_data_dir.resolve()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_FILENAME", "message": "Invalid upload filename"},
        )

    max_bytes = cfg.max_upload_mb * 1024 * 1024
    chunk_size = 1024 * 1024
    size_bytes = 0
    try:
        with dest.open("wb") as out_fp:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                size_bytes += len(chunk)
                if size_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail={
                            "code": "FILE_TOO_LARGE",
                            "message": f"File exceeds maximum upload size of {cfg.max_upload_mb} MB",
                        },
                    )
                out_fp.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise

    if size_bytes == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "EMPTY_FILE", "message": "Uploaded file is empty"},
        )

    scene_id = Path(safe_name).stem
    size_mb = round(size_bytes / (1024 * 1024), 4)
    catalog.add(
        SceneMetadata(
            scene_id=scene_id,
            path=str(dest),
            format="HDF5" if ext in {".h5", ".hdf5"} else "GeoTIFF",
            bands=224,
            rows=67,
            cols=67,
            crs="EPSG:4326",
            bounds=GeoBounds(west=77.0900, south=28.6100, east=77.1105, north=28.6285),
            gsd_m=GSD_METRES,
            acquired_date="2026-06-01",
            sensor="Uploaded",
            size_mb=size_mb,
        )
    )
    catalog.save(cfg.catalog_path)

    return SceneUploadResponse(scene_id=scene_id, filename=safe_name, size_mb=size_mb)
