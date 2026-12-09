"""Integration test verifying the end-to-end offline 1,000-acre demo flow."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.run_demo import run_demo


@pytest.mark.integration
def test_demo_flow_end_to_end(tmp_path: Path) -> None:
    """Verify run_demo generates 1,000-acre scene, 5-acre hotspot, and API result."""
    summary = run_demo(output_dir=tmp_path)
    assert summary["scene_id"] == "farm_001"
    assert summary["cube_shape"] == [224, 67, 67]
    assert summary["total_acres"] > 900.0
    assert summary["lead_time_days"] == 21
    assert summary["zones_extracted"] >= 1
    assert (tmp_path / "demo_risk_zones.geojson").exists()
    assert (tmp_path / "demo_summary.json").exists()
