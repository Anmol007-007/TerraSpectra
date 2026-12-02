"""Property-based tests for geographic coordinate transforms."""

from __future__ import annotations

import pytest

from terraspectra.geo.transforms import (
    FARM_BOUNDS_WGS84,
    bounds_to_geojson,
    lonlat_to_pixel,
    pixel_to_lonlat,
)

pytestmark = pytest.mark.unit

try:
    from hypothesis import given, settings
    from hypothesis import strategies as st

    HAS_HYPOTHESIS = True
except ImportError:
    HAS_HYPOTHESIS = False


if HAS_HYPOTHESIS:

    @given(
        row=st.integers(min_value=0, max_value=66),
        col=st.integers(min_value=0, max_value=66),
    )
    @settings(max_examples=60)
    def test_pixel_lonlat_roundtrip_hypothesis(row: int, col: int) -> None:
        lon, lat = pixel_to_lonlat(row, col, FARM_BOUNDS_WGS84, (67, 67), center_offset=True)
        r_back, c_back = lonlat_to_pixel(lon, lat, FARM_BOUNDS_WGS84, (67, 67))
        assert r_back == pytest.approx(row, abs=1e-2)
        assert c_back == pytest.approx(col, abs=1e-2)

else:

    @pytest.mark.parametrize("row", [0, 15, 33, 66])
    @pytest.mark.parametrize("col", [0, 20, 45, 66])
    def test_pixel_lonlat_roundtrip_grid(row: int, col: int) -> None:
        lon, lat = pixel_to_lonlat(row, col, FARM_BOUNDS_WGS84, (67, 67), center_offset=True)
        r_back, c_back = lonlat_to_pixel(lon, lat, FARM_BOUNDS_WGS84, (67, 67))
        assert r_back == pytest.approx(row, abs=1e-2)
        assert c_back == pytest.approx(col, abs=1e-2)


def test_bounds_to_geojson_closed_ring() -> None:
    feat = bounds_to_geojson(FARM_BOUNDS_WGS84)
    ring = feat["geometry"]["coordinates"][0]
    assert ring[0] == ring[-1]
    assert len(ring) == 5
