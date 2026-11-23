# Geospatial Blight Risk Zones & 5-Acre Hotspot UI

## 1. Overview
TerraSpectra translates continuous 21-day blight forecast probabilities into operational geospatial management zones. This enables farm managers to pinpoint pre-symptomatic fungal infection hotspots (such as the target 5-acre critical outbreak zone on a 1,000-acre farm) weeks before necrosis is visible to scouting crews or RGB imagery.

## 2. Components & Layer Architecture

### RiskZone Deck.gl Layer (`riskZoneLayer.ts`)
- **PolygonLayer / GeoJsonLayer**:
  - Renders vector boundary polygons derived via `rasterio.features` / connected components labeling.
  - **Color Styling**:
    - **Critical**: `#ef4444` (`rgba(239, 68, 68, 0.45)` fill, vibrant red border).
    - **High**: `#f59e0b` (`rgba(245, 158, 11, 0.40)` fill, amber border).
    - **Medium**: `#eab308` (`rgba(234, 179, 8, 0.30)` fill, yellow border).
  - **Selection State**:
    - Active selection renders an illuminated white highlight boundary (`lineWidth: 4px`, glow) and elevates fill opacity.
  - **TextLayer**:
    - Automatically projects zone area in acres and peak probability percentage over polygon centroids.

### Zone Details Card (`ZoneDetails.tsx`)
- Displays:
  - **Zone Area in Acres**: Highlighted for 5-acre hotspots with farm footprint calculation ($4.7\text{ acres} / 1000\text{ acres} = 0.47\%$).
  - **Lead Time Badge**: "21 days ahead" indicating pre-symptomatic advance warning.
  - **Peak Risk & Mean Risk**: Calibrated risk probability gauge.
  - **Prescriptive Agronomic Action**: Contextual advice (e.g. "URGENT: Deploy targeted bio-fungicide treatment across this 4.7-acre hotspot within 72h.").
  - **Fit to Zone Button**: Adjusts map bounding box to focus directly on the infected parcel.

### Zone List & Filter Panel (`ZoneList.tsx`)
- Integrates:
  - **Min-Risk Slider**: Filter out low-probability false alerts ($\ge 50\% \to 95\%$).
  - **Real-Time Search**: Filter zones by ID, label, or severity.
  - **Zone Cards**: Interactive list items highlighting critical status, pixel counts, and acreage.

## 3. Map Synchronization
- Selecting a zone in `ZoneList` updates `selectedZoneId` in Zustand `uiStore`.
- Deck.gl layers instantly reflect the selected state via `updateTriggers`.
- Clicking "Fit to Zone" executes smooth bounding box centering around the hotspot geometry.
