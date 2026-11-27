"""Schema validation tests for API request and response models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from terraspectra.api.schemas import (
    ErrorDetail,
    ErrorResponse,
    GeoJSONFeature,
    GeoJSONFeatureCollection,
    GeoJSONPolygon,
    PaginationParams,
    PredictRequest,
    RiskZoneProperties,
)


def test_predict_request_validation() -> None:
    req = PredictRequest(scene_id="farm_001", horizon_days=21, tile_size=256, overlap=32, threshold=0.5)
    assert req.scene_id == "farm_001"
    assert req.horizon_days == 21

    # overlap >= tile_size should fail
    with pytest.raises(ValidationError):
        PredictRequest(scene_id="farm_001", tile_size=64, overlap=64)

    # threshold out of [0, 1] should fail
    with pytest.raises(ValidationError):
        PredictRequest(scene_id="farm_001", threshold=1.5)

    # empty scene_id should fail
    with pytest.raises(ValidationError):
        PredictRequest(scene_id="")


def test_geojson_and_pagination_schemas() -> None:
    feat = GeoJSONFeature(
        geometry=GeoJSONPolygon(coordinates=[[[77.1, 28.6], [77.11, 28.6], [77.11, 28.61], [77.1, 28.6]]]),
        properties=RiskZoneProperties(
            zone_id="z1",
            area_acres=5.1,
            mean_risk=0.91,
            lead_time_days=21,
            recommended_action="Targeted fungicide application",
        ),
    )
    fc = GeoJSONFeatureCollection(features=[feat])
    assert fc.type == "FeatureCollection"
    assert len(fc.features) == 1
    assert fc.features[0].properties.area_acres == 5.1

    pag = PaginationParams(limit=10, offset=20)
    assert pag.limit == 10
    assert pag.offset == 20

    err = ErrorResponse(error=ErrorDetail(code="SCENE_NOT_FOUND", message="Missing", request_id="abc"))
    assert err.error.code == "SCENE_NOT_FOUND"
