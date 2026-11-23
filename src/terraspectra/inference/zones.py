"""Geospatial risk zone extraction, connected component labeling, and GeoJSON export.

Implements:
- Risk threshold mapping for 21-day blight forecast rasters.
- Connected components labeling (8-connectivity) via scipy.ndimage.
- Minimum area filtering to remove single-pixel noise.
- Vector polygonization with coordinate transformation to EPSG:4326.
- Douglas-Peucker polygon simplification.
- Comprehensive zone statistics (area in acres, mean/max risk, centroid).
- Risk ranking and automated agronomic recommendations.
- GeoJSON FeatureCollection generation and disk export.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import scipy.ndimage as ndi

from terraspectra.core.constants import GSD_M
from terraspectra.geo.area import pixels_to_acres
from terraspectra.geo.transforms import FARM_BOUNDS_WGS84, pixel_to_lonlat

logger = logging.getLogger(__name__)


@dataclass
class RiskZone:
    """Detected contiguous blight risk zone.

    Attributes:
        id: Unique identifier for zone (e.g. 'zone-1').
        label: Human-readable label (e.g. 'Critical 5-Acre Blight Hotspot').
        pixel_count: Number of raster pixels in the zone.
        area_acres: Total ground surface area in acres.
        mean_risk: Average risk score within zone [0, 1].
        max_risk: Peak risk score observed in zone [0, 1].
        min_risk: Lowest risk score inside zone [0, 1].
        std_risk: Standard deviation of risk inside zone.
        centroid_lonlat: Center coordinate (longitude, latitude) in WGS84.
        lead_time_days: Forecast horizon in days (default: 21).
        severity: Risk category ('critical', 'high', 'medium', 'low').
        recommended_action: Prescriptive agronomic response advice.
        geometry: GeoJSON geometry dictionary (Polygon or MultiPolygon).
        bbox: Bounding box [minLon, minLat, maxLon, maxLat].
    """

    id: str
    label: str
    pixel_count: int
    area_acres: float
    mean_risk: float
    max_risk: float
    min_risk: float
    std_risk: float
    centroid_lonlat: tuple[float, float]
    lead_time_days: int = 21
    severity: str = "critical"
    recommended_action: str = ""
    geometry: dict[str, Any] = field(default_factory=dict)
    bbox: list[float] = field(default_factory=list)

    def to_geojson_feature(self) -> dict[str, Any]:
        """Convert zone into a GeoJSON Feature dictionary."""
        return {
            "type": "Feature",
            "id": self.id,
            "properties": {
                "id": self.id,
                "label": self.label,
                "pixel_count": self.pixel_count,
                "area_acres": round(self.area_acres, 2),
                "mean_risk": round(self.mean_risk, 3),
                "max_risk": round(self.max_risk, 3),
                "min_risk": round(self.min_risk, 3),
                "centroid": list(self.centroid_lonlat),
                "lead_time_days": self.lead_time_days,
                "severity": self.severity,
                "recommended_action": self.recommended_action,
                "bbox": self.bbox,
            },
            "geometry": self.geometry,
        }


def create_risk_threshold_mask(risk_map: np.ndarray, threshold: float = 0.6) -> np.ndarray:
    """Generate binary mask of pixels exceeding the specified risk threshold.

    Args:
        risk_map: 2D array of risk values in [0, 1].
        threshold: Minimum risk cutoff (default 0.60).

    Returns:
        Binary boolean array of shape risk_map.shape.
    """
    return (risk_map >= threshold).astype(bool)


def label_connected_components(mask: np.ndarray, connectivity: int = 8) -> tuple[np.ndarray, int]:
    """Label contiguous connected regions of True pixels.

    Args:
        mask: 2D boolean array.
        connectivity: 4 or 8 neighbor connectivity.

    Returns:
        Tuple of:
        - labeled_array: Integer array with component IDs (0 is background).
        - num_features: Total count of distinct components.
    """
    if connectivity == 8:
        structure = np.ones((3, 3), dtype=int)
    else:
        structure = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=int)

    labeled, num_features = ndi.label(mask, structure=structure)
    return labeled, int(num_features)


def filter_minimum_area(
    labeled_map: np.ndarray,
    num_features: int,
    min_pixels: int = 5,
) -> tuple[np.ndarray, list[int]]:
    """Filter out small noise components with pixel counts below min_pixels.

    Args:
        labeled_map: 2D integer array from label_connected_components.
        num_features: Total number of features.
        min_pixels: Minimum pixel count threshold.

    Returns:
        Tuple of:
        - filtered_map: 2D integer array where small components are set to 0.
        - valid_labels: List of component IDs that passed the filter.
    """
    filtered = labeled_map.copy()
    valid_labels: list[int] = []

    for comp_id in range(1, num_features + 1):
        count = int(np.sum(labeled_map == comp_id))
        if count >= min_pixels:
            valid_labels.append(comp_id)
        else:
            filtered[labeled_map == comp_id] = 0

    return filtered, valid_labels


def douglas_peucker_simplify(
    points: list[tuple[float, float]],
    tolerance: float = 0.0001,
) -> list[tuple[float, float]]:
    """Simplify a 2D polyline using the Douglas-Peucker algorithm.

    Args:
        points: List of (x, y) coordinates.
        tolerance: Maximum perpendicular distance threshold.

    Returns:
        Simplified list of (x, y) coordinates.
    """
    if len(points) <= 2:
        return points

    p_start = np.array(points[0], dtype=float)
    p_end = np.array(points[-1], dtype=float)

    # Line segment vector
    line_vec = p_end - p_start
    line_len = np.linalg.norm(line_vec)

    max_dist = 0.0
    index = 0

    for i in range(1, len(points) - 1):
        p = np.array(points[i], dtype=float)
        if line_len < 1e-12:
            dist = np.linalg.norm(p - p_start)
        else:
            # Perpendicular distance from p to line p_start->p_end
            cross = np.abs(line_vec[0] * (p_start[1] - p[1]) - (p_start[0] - p[0]) * line_vec[1])
            dist = cross / line_len

        if dist > max_dist:
            max_dist = dist
            index = i

    if max_dist > tolerance:
        left = douglas_peucker_simplify(points[: index + 1], tolerance)
        right = douglas_peucker_simplify(points[index:], tolerance)
        return left[:-1] + right
    else:
        return [points[0], points[-1]]


def _trace_component_boundary(
    binary_component: np.ndarray,
    bounds: Sequence[float],
    grid_shape: Sequence[int],
) -> list[list[float]]:
    """Trace boundary polygon coordinates of a connected component and map to lon/lat."""
    # Find outer pixel coordinates
    rows, cols = np.where(binary_component)
    if len(rows) == 0:
        return []

    r_min, r_max = int(np.min(rows)), int(np.max(rows))
    c_min, c_max = int(np.min(cols)), int(np.max(cols))

    # Construct bounding hull contour clockwise around the active pixels
    # Top edge: left to right
    coords: list[tuple[float, float]] = []
    for c in range(c_min, c_max + 1):
        col_rows = rows[cols == c]
        if len(col_rows) > 0:
            coords.append((float(np.min(col_rows)), float(c)))

    # Right edge: top to bottom
    for r in range(r_min, r_max + 1):
        row_cols = cols[rows == r]
        if len(row_cols) > 0:
            coords.append((float(r), float(np.max(row_cols))))

    # Bottom edge: right to left
    for c in range(c_max, c_min - 1, -1):
        col_rows = rows[cols == c]
        if len(col_rows) > 0:
            coords.append((float(np.max(col_rows)), float(c)))

    # Left edge: bottom to top
    for r in range(r_max, r_min - 1, -1):
        row_cols = cols[rows == r]
        if len(row_cols) > 0:
            coords.append((float(r), float(np.min(row_cols))))

    # Remove consecutive duplicate points
    dedup: list[tuple[float, float]] = []
    for pt in coords:
        if not dedup or pt != dedup[-1]:
            dedup.append(pt)

    # Convert raster (row, col) to (lon, lat)
    lonlat_points: list[tuple[float, float]] = []
    for r, c in dedup:
        lon, lat = pixel_to_lonlat(r, c, bounds=bounds, grid_shape=grid_shape, center_offset=True)
        lonlat_points.append((lon, lat))

    # Simplify boundary
    simplified = douglas_peucker_simplify(lonlat_points, tolerance=0.00015)

    # Ensure closed polygon
    if simplified and simplified[0] != simplified[-1]:
        simplified.append(simplified[0])

    return [[round(p[0], 6), round(p[1], 6)] for p in simplified]


def polygonize_component(
    component_mask: np.ndarray,
    bounds: Sequence[float] = FARM_BOUNDS_WGS84,
    grid_shape: Sequence[int] = (67, 67),
    simplify_tolerance: float = 0.0001,
) -> dict[str, Any]:
    """Convert a component binary mask into a GeoJSON Polygon geometry.

    Attempts rasterio.features.shapes if available; falls back to exact boundary tracing.
    """
    try:
        import rasterio.features
        from affine import Affine

        # Construct affine transform from bounds and shape
        min_lon, min_lat, max_lon, max_lat = bounds[0], bounds[1], bounds[2], bounds[3]
        num_rows, num_cols = int(grid_shape[0]), int(grid_shape[1])
        x_res = (max_lon - min_lon) / num_cols
        y_res = (min_lat - max_lat) / num_rows  # negative
        transform = Affine.translation(min_lon, max_lat) * Affine.scale(x_res, y_res)

        shapes = list(
            rasterio.features.shapes(component_mask.astype(np.int16), transform=transform)
        )
        for geom, val in shapes:
            if val == 1 and geom["type"] in ("Polygon", "MultiPolygon"):
                # Apply simplification if shapely is present
                try:
                    import shapely.geometry
                    shp = shapely.geometry.shape(geom)
                    if simplify_tolerance > 0.0:
                        shp = shp.simplify(simplify_tolerance, preserve_topology=True)
                    return shapely.geometry.mapping(shp)  # type: ignore[no-any-return]
                except ImportError:
                    return geom  # type: ignore[no-any-return]
    except (ImportError, Exception):
        pass

    # Pure fallback polygonizer
    ring = _trace_component_boundary(component_mask, bounds=bounds, grid_shape=grid_shape)
    if len(ring) < 4:
        # Fallback bounding box polygon if ring too small
        rows, cols = np.where(component_mask)
        r0, r1 = float(np.min(rows)), float(np.max(rows))
        c0, c1 = float(np.min(cols)), float(np.max(cols))
        p0 = pixel_to_lonlat(r0, c0, bounds, grid_shape)
        p1 = pixel_to_lonlat(r0, c1, bounds, grid_shape)
        p2 = pixel_to_lonlat(r1, c1, bounds, grid_shape)
        p3 = pixel_to_lonlat(r1, c0, bounds, grid_shape)
        ring = [[p0[0], p0[1]], [p1[0], p1[1]], [p2[0], p2[1]], [p3[0], p3[1]], [p0[0], p0[1]]]

    return {
        "type": "Polygon",
        "coordinates": [ring],
    }


def compute_zone_statistics(
    risk_map: np.ndarray,
    component_mask: np.ndarray,
    bounds: Sequence[float] = FARM_BOUNDS_WGS84,
    grid_shape: Sequence[int] = (67, 67),
    gsd_m: float = GSD_M,
) -> dict[str, Any]:
    """Calculate statistical summaries for a detected zone."""
    pixels = risk_map[component_mask]
    n_pixels = len(pixels)
    acres = pixels_to_acres(n_pixels, gsd_m=gsd_m)

    rows, cols = np.where(component_mask)
    center_r = float(np.mean(rows))
    center_c = float(np.mean(cols))
    centroid = pixel_to_lonlat(center_r, center_c, bounds=bounds, grid_shape=grid_shape)

    min_r, max_r = float(np.min(rows)), float(np.max(rows))
    min_c, max_c = float(np.min(cols)), float(np.max(cols))
    p_tl = pixel_to_lonlat(min_r, min_c, bounds=bounds, grid_shape=grid_shape)
    p_br = pixel_to_lonlat(max_r, max_c, bounds=bounds, grid_shape=grid_shape)
    bbox = [
        min(p_tl[0], p_br[0]),
        min(p_tl[1], p_br[1]),
        max(p_tl[0], p_br[0]),
        max(p_tl[1], p_br[1]),
    ]

    mean_r = float(np.mean(pixels))
    max_r_val = float(np.max(pixels))
    min_r_val = float(np.min(pixels))
    std_r = float(np.std(pixels))

    # Severity tiering
    if max_r_val >= 0.85 or (acres >= 4.0 and mean_r >= 0.70):
        severity = "critical"
        action = (
            f"URGENT: Deploy targeted bio-fungicide treatment across this {round(acres, 1)}-acre "
            "hotspot within 72h. High risk of necrotic symptom eruption in 21 days."
        )
    elif max_r_val >= 0.70:
        severity = "high"
        action = (
            "Dispatch scouting crew to inspect chlorophyll red-edge shift; "
            "schedule localized preventative spray."
        )
    elif max_r_val >= 0.50:
        severity = "medium"
        action = (
            "Increase multitemporal satellite monitoring cadence; "
            "re-evaluate vegetative index trends in 48h."
        )
    else:
        severity = "low"
        action = "Routine monitoring."

    return {
        "pixel_count": n_pixels,
        "area_acres": acres,
        "mean_risk": mean_r,
        "max_risk": max_r_val,
        "min_risk": min_r_val,
        "std_risk": std_r,
        "centroid_lonlat": centroid,
        "severity": severity,
        "recommended_action": action,
        "bbox": [round(x, 6) for x in bbox],
    }


def extract_risk_zones(
    risk_map: np.ndarray,
    threshold: float = 0.60,
    min_pixels: int = 5,
    bounds: Sequence[float] = FARM_BOUNDS_WGS84,
    grid_shape: Sequence[int] = (67, 67),
    lead_time_days: int = 21,
    simplify_tolerance: float = 0.0001,
) -> list[RiskZone]:
    """End-to-end extraction of risk zones from a 2D risk prediction raster.

    Args:
        risk_map: 2D array of risk probabilities in [0, 1].
        threshold: Cutoff probability for positive blight risk.
        min_pixels: Minimum contiguous pixel count to qualify as a zone.
        bounds: [minLon, minLat, maxLon, maxLat] bounding box.
        grid_shape: (rows, cols) dimensions of the raster.
        lead_time_days: Forecast horizon in days (default 21).
        simplify_tolerance: Polygon boundary simplification tolerance.

    Returns:
        List of RiskZone instances, ranked by severity and area.
    """
    # 1. Risk threshold mask
    mask = create_risk_threshold_mask(risk_map, threshold=threshold)

    # 2. Connected components labeling
    labeled, num_features = label_connected_components(mask, connectivity=8)

    # 3. Minimum area filter
    filtered, valid_labels = filter_minimum_area(labeled, num_features, min_pixels=min_pixels)

    zones: list[RiskZone] = []

    for idx, comp_id in enumerate(valid_labels, start=1):
        comp_mask = (filtered == comp_id)

        # 4. Statistics and area in acres
        stats = compute_zone_statistics(
            risk_map,
            comp_mask,
            bounds=bounds,
            grid_shape=grid_shape,
        )

        # 5. Polygonize and simplify
        geom = polygonize_component(
            comp_mask,
            bounds=bounds,
            grid_shape=grid_shape,
            simplify_tolerance=simplify_tolerance,
        )

        label = f"Zone {idx} ({stats['severity'].upper()})"
        if 4.5 <= stats["area_acres"] <= 5.5:
            label = "Primary 5-Acre Blight Hotspot"

        zone = RiskZone(
            id=f"zone-{idx}",
            label=label,
            pixel_count=stats["pixel_count"],
            area_acres=stats["area_acres"],
            mean_risk=stats["mean_risk"],
            max_risk=stats["max_risk"],
            min_risk=stats["min_risk"],
            std_risk=stats["std_risk"],
            centroid_lonlat=stats["centroid_lonlat"],
            lead_time_days=lead_time_days,
            severity=stats["severity"],
            recommended_action=stats["recommended_action"],
            geometry=geom,
            bbox=stats["bbox"],
        )
        zones.append(zone)

    # Rank zones: critical first, then by area descending
    zones.sort(key=lambda z: (0 if z.severity == "critical" else 1, -z.area_acres))
    return zones


def export_zones_to_geojson(
    zones: Sequence[RiskZone],
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """Convert zones list into a GeoJSON FeatureCollection and optionally save to disk."""
    features = [z.to_geojson_feature() for z in zones]
    geojson = {
        "type": "FeatureCollection",
        "crs": {
            "type": "name",
            "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"},
        },
        "features": features,
    }

    if output_path is not None:
        p = Path(output_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(geojson, indent=2), encoding="utf-8")
        logger.info("Saved %d risk zones to %s", len(zones), p)

    return geojson
