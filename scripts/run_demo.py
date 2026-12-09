"""One-command offline demo: 1,000-acre farm, 5-acre hotspot, 21-day blight forecast."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from terraspectra.api.main import create_app
from terraspectra.cli.main import generate_demo_risk_map
from terraspectra.geo.transforms import FARM_BOUNDS_WGS84
from terraspectra.inference.zones import export_zones_to_geojson, extract_risk_zones
from terraspectra.synth.cube import compose_cube


def run_demo(output_dir: Path | None = None) -> dict[str, Any]:
    """Execute the end-to-end offline TerraSpectra demo and return summary metrics."""
    out_dir = output_dir or Path("reports/demo")
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Seed 1,000-acre (67x67, 30m GSD) synthetic hyperspectral cube with 5-acre hotspot
    scene = compose_cube(
        rows=67,
        cols=67,
        n_bands=224,
        day_in_progression=14.0,
        hotspot_acres=5.0,
        seed=42,
        scene_id="farm_001",
    )

    # 2. Extract calibrated 5-acre risk zone (21-day lead time)
    risk_map = generate_demo_risk_map(shape=(67, 67))
    zones = extract_risk_zones(
        risk_map=risk_map,
        bounds=FARM_BOUNDS_WGS84,
        grid_shape=(67, 67),
        threshold=0.60,
        min_pixels=5,
        lead_time_days=21,
    )
    geojson_path = out_dir / "demo_risk_zones.geojson"
    export_zones_to_geojson(zones, geojson_path)

    # 3. Verify FastAPI async prediction & result contract
    app = create_app()
    with TestClient(app) as client:
        pred = client.post(
            "/v1/predict",
            json={"scene_id": "farm_001", "horizon_days": 21, "threshold": 0.5},
        )
        pred.raise_for_status()
        job_id = pred.json()["job_id"]

        final_status = "queued"
        for _ in range(300):
            st_resp = client.get(f"/v1/jobs/{job_id}")
            st_resp.raise_for_status()
            st = st_resp.json()
            final_status = st["status"]
            if final_status == "succeeded":
                break
            if final_status in ("failed", "cancelled"):
                raise RuntimeError(f"Demo job {job_id} ended with status '{final_status}': {st.get('error')}")
            time.sleep(0.1)

        if final_status != "succeeded":
            raise TimeoutError(f"Demo job {job_id} did not finish within 30s (last status={final_status})")

        res_resp = client.get(f"/v1/jobs/{job_id}/result")
        res_resp.raise_for_status()
        result = res_resp.json()

    summary: dict[str, Any] = {
        "scene_id": scene.scene_id,
        "cube_shape": list(scene.cube.shape),
        "total_acres": result["analytics"]["total_acres"],
        "acres_at_risk": result["analytics"]["acres_at_risk"],
        "hotspot_5acre_detected": result["analytics"]["hotspot_5acre_detected"],
        "lead_time_days": result["horizon_days"],
        "zones_extracted": len(zones),
        "geojson_path": str(geojson_path),
    }
    (out_dir / "demo_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    info = run_demo()
    print(json.dumps(info, indent=2))
