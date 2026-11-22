# GIS Coordinate Alignment & Projection Verification

## 1. Executive Summary & Purpose
TerraSpectra overlays AI disease forecasting rasters onto live satellite base maps.
To guarantee actionable farm intelligence, predictions must register with real-world farm boundaries with sub-pixel spatial accuracy ($\le 0.5$ pixel error, or $< 15$ m for 30m GSD).

This document establishes the mathematical coordinate transformations, quantifies projection distortions between Web Mercator and UTM, and provides the visual inspection checklist.

---

## 2. Spatial Reference Systems (CRS)

| Coordinate System | EPSG Code | Role in TerraSpectra | Units |
|---|---|---|---|
| **WGS 84 Geodetic** | `EPSG:4326` | Canonical storage for GPS coordinates, GCP fixtures, GeoJSON polygons | Degrees (Lon/Lat) |
| **Web Mercator** | `EPSG:3857` | Rendering projection for Mapbox GL and Deck.gl tile viewports | Meters |
| **UTM Zone 43N** | `EPSG:32643` | Native equal-area projection for farm parcel raster cubes | Meters |

---

## 3. Web Mercator vs. UTM Metric Distortion

Web Mercator preserves angles (conformal) but inflates metric areas as latitude increases away from the equator by a scale factor $k$:
$$k = \sec(\phi) = \frac{1}{\cos(\phi)}$$

For our demonstration farm parcel in Haryana / Delhi:
- **Nominal Latitude ($\phi$):** $28.61925^\circ \text{ N}$
- **Metric Scale Factor ($k$):** $\frac{1}{\cos(28.61925^\circ)} \approx \frac{1}{0.87784} \approx 1.13916$ (+13.9% linear scale dilation)

### Precision Correction
1. **Pixel-to-Coordinate Conversions:** All Deck.gl grid layers and polygon geometries are generated directly in geodetic WGS84 (`EPSG:4326`). The Deck.gl viewport engine projects these coordinates into Web Mercator on the GPU, avoiding CPU planar re-projection errors.
2. **Half-Pixel Center Offset:** In satellite raster data, integer array indices $(r, c)$ define the top-left corner of each cell. To place symbols or sample values at the true cell center, an exact $+0.5$ cell step is applied:
$$\text{Lon}_{\text{center}} = \text{MinLon} + (c + 0.5) \cdot \Delta \text{Lon}$$
$$\text{Lat}_{\text{center}} = \text{MaxLat} - (r + 0.5) \cdot \Delta \text{Lat}$$

---

## 4. Ground Control Points (GCP) Fixture Standards

A 5-point GCP cross-validation matrix anchors the 1,000-acre farm boundary ($67 \times 67$ grid):

| GCP ID | Designation | Raster (Row, Col) | Longitude (°E) | Latitude (°N) |
|---|---|---|---|---|
| `NW_CORNER` | Top-Left Outer Pixel Center | `(0, 0)` | `77.090153` | `28.628362` |
| `NE_CORNER` | Top-Right Outer Pixel Center | `(0, 66)` | `77.110347` | `28.628362` |
| `CENTER` | Farm Geographic Center | `(33, 33)` | `77.100250` | `28.619250` |
| `SW_CORNER` | Bottom-Left Outer Pixel Center | `(66, 0)` | `77.090153` | `28.610138` |
| `SE_CORNER` | Bottom-Right Outer Pixel Center | `(66, 66)` | `77.110347` | `28.610138` |

---

## 5. Visual Alignment QA Checklist

When evaluating the GIS viewer in local development or staging:
1. **Boundary Coincidence:** Press `F` to toggle the 1,000-acre farm boundary. The cyan outline must snugly bound the outer perimeter of the pixel grid without gaps or clipped cells.
2. **Center Alignment:** Press `G` to enable the GCP calibration markers. The red center marker must align with the crosshair reticle dot at `(33, 33)`.
3. **Corner Verification:** The four cyan corner GCPs must sit squarely inside the center of the four extreme raster pixels `(0,0)`, `(0,66)`, `(66,0)`, and `(66,66)`.
4. **Tolerance Audit:** Distance between raster predictions and base map ground features must remain $< 15$ m (0.5 pixel for 30m GSD).
5. **HUD Status:** Ensure the Coordinate Readout HUD shows accurate real-time values for WGS84, raster pixel `[R, C]`, and Web Mercator coordinates.
