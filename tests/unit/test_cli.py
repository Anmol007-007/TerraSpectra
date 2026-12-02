"""CLI tests for terraspectra.cli.main."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from click.testing import CliRunner

from terraspectra.cli.main import cli, generate_demo_risk_map

pytestmark = pytest.mark.unit


def test_cli_help_and_extract_zones_demo(tmp_path: Path) -> None:
    """Verify CLI --help and --demo GeoJSON zone extraction."""
    runner = CliRunner()
    help_res = runner.invoke(cli, ["--help"])
    assert help_res.exit_code == 0
    assert "extract-zones" in help_res.output

    out_geojson = tmp_path / "zones.geojson"
    res = runner.invoke(
        cli,
        ["extract-zones", "--demo", "--output", str(out_geojson), "--threshold", "0.60"],
    )
    assert res.exit_code == 0
    assert out_geojson.exists()
    data = json.loads(out_geojson.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) >= 1


def test_cli_extract_zones_from_npy(tmp_path: Path) -> None:
    """Verify CLI extract-zones reads a saved .npy risk map."""
    risk = generate_demo_risk_map((67, 67))
    npy_path = tmp_path / "risk.npy"
    np.save(npy_path, risk)
    out_geojson = tmp_path / "from_npy.geojson"

    runner = CliRunner()
    res = runner.invoke(
        cli,
        ["extract-zones", "--input", str(npy_path), "--output", str(out_geojson)],
    )
    assert res.exit_code == 0
    assert out_geojson.exists()
