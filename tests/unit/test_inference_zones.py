"""Unit tests for risk zone detection, hotspot extraction, polygonization, and GeoJSON export."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from click.testing import CliRunner

from terraspectra.cli.main import app, generate_demo_risk_map
from terraspectra.inference.zones import (
    create_risk_threshold_mask,
    export_zones_to_geojson,
    extract_risk_zones,
    filter_minimum_area,
    label_connected_components,
)


def test_risk_threshold_and_connected_components() -> None:
    """Verify threshold masking and 8-connectivity labeling."""
    grid = np.zeros((10, 10), dtype=np.float32)
    # Component 1: 3x3 block with risk 0.85
    grid[1:4, 1:4] = 0.85
    # Component 2: 2 pixels diagonally connected (8-connectivity)
    grid[6, 6] = 0.75
    grid[7, 7] = 0.75
    # Background noise below threshold
    grid[8, 2] = 0.40

    mask = create_risk_threshold_mask(grid, threshold=0.60)
    assert mask.sum() == 9 + 2  # 11 pixels

    labeled, num_features = label_connected_components(mask, connectivity=8)
    assert num_features == 2

    # Filter with min_pixels=4: keeps component 1 (9 pixels), drops component 2 (2 pixels)
    filtered, valid_labels = filter_minimum_area(labeled, num_features, min_pixels=4)
    assert valid_labels == [1]
    assert np.all(filtered[1:4, 1:4] == 1)
    assert np.all(filtered[6:8, 6:8] == 0)


def test_five_acre_hotspot_detection() -> None:
    """Verify that a 5-acre hotspot on a 1,000-acre farm is accurately identified."""
    risk_map = generate_demo_risk_map(shape=(67, 67))

    zones = extract_risk_zones(
        risk_map=risk_map,
        threshold=0.60,
        min_pixels=5,
        grid_shape=(67, 67),
    )

    assert len(zones) >= 1
    # Primary zone should be critical and approx 5 acres (20-25 pixels)
    top_zone = zones[0]
    assert top_zone.severity == "critical"
    assert 4.5 <= top_zone.area_acres <= 5.5
    assert 20 <= top_zone.pixel_count <= 26
    assert top_zone.max_risk >= 0.85
    assert top_zone.lead_time_days == 21
    assert "Primary 5-Acre Blight Hotspot" in top_zone.label or "Zone 1" in top_zone.label


def test_zone_geometry_and_geojson_export(tmp_path: Path) -> None:
    """Verify polygon geometry validity, GeoJSON structure, and file persistence."""
    risk_map = generate_demo_risk_map(shape=(67, 67))
    zones = extract_risk_zones(risk_map, threshold=0.60, min_pixels=5)

    geojson_out = tmp_path / "zones.geojson"
    fc = export_zones_to_geojson(zones, output_path=geojson_out)

    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == len(zones)
    assert geojson_out.exists()

    # Read back and inspect first feature
    data = json.loads(geojson_out.read_text(encoding="utf-8"))
    feat0 = data["features"][0]
    assert feat0["type"] == "Feature"
    assert "properties" in feat0
    assert "geometry" in feat0
    assert feat0["geometry"]["type"] in ("Polygon", "MultiPolygon")

    coords = feat0["geometry"]["coordinates"]
    ring = coords[0] if feat0["geometry"]["type"] == "Polygon" else coords[0][0]
    # Polygon must be closed (first and last coordinate equal)
    assert ring[0] == ring[-1]
    assert len(ring) >= 4


def test_cli_extract_zones(tmp_path: Path) -> None:
    """Verify CLI extract-zones command execution with demo flag."""
    runner = CliRunner()
    out_file = tmp_path / "cli_zones.geojson"

    result = runner.invoke(app, ["extract-zones", "--demo", "--output", str(out_file)])
    assert result.exit_code == 0
    assert out_file.exists()
    assert "Detected Blight Risk Zones" in result.stdout
