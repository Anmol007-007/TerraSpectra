# Chemical Anomalies & Spectral Explainability UI Specification

## 1. Overview
The Chemical Anomalies panel visualizes early physiological distress signals extracted by the **Spectral Vision Transformer** and **3D-CNN** models, giving agronomists and farm managers actionable insight into **fungal blight ~21 days before visible necrotic symptoms emerge**.

## 2. Physiological Biomarkers Visualized

### A. Chlorophyll Red-Edge Shift (680–750 nm)
- **Diagnostic Wavelength**: 705 nm (inflection point).
- **Physiological Mechanism**: Fungal hyphal proliferation in the intercellular mesophyll disrupts chlorophyll-a fluorescence, triggering an early blue-shift and reflectance decline prior to macroscopic yellowing.
- **UI Element**: `<ChlorophyllIndicator />` with gauge, percent deviation, and critical severity alert.

### B. Photochemical Reflectance Index (PRI, 531 nm vs 570 nm)
- **Diagnostic Wavelength**: 531 nm.
- **Physiological Mechanism**: Monitors xanthophyll cycle deepoxidation (violaxanthin to antheraxanthin and zeaxanthin), reflecting non-photochemical quenching and photosynthetic light-use efficiency.
- **UI Element**: `<PriIndicator />`.

### C. Mesophyll Liquid Water Absorption (970 nm, 1200 nm, 1450 nm)
- **Diagnostic Wavelengths**: 970 nm (water overtone) and 1450 nm (SWIR fundamental absorption).
- **Physiological Mechanism**: Fungal degradation of cell membranes causes microscopic loss of cellular turgor.
- **UI Element**: `<WaterStressIndicator />`.

## 3. Component Architecture & Interactions

```mermaid
flowchart TD
    Store["useUiStore (selectedAnomalyId)"] --> Panel["AnalyticsPanel (Spectral Tab)"]
    Panel --> Inds["Biomarker Indicators\n(Chlorophyll, Water, PRI)"]
    Panel --> Chart["AnomalyChart\n(Baseline vs Observed Reflectance)"]
    Panel --> Bar["WavelengthBarChart\n(Spectral Deviation Δ%)"]
    Panel --> List["AnomalyList\n(Search, Filter, Sort, Tooltips)"]
    Panel --> Legend["AnomaliesLegend"]
    List -.-> |"onSelectAnomaly(id)"| Store
    Bar -.-> |"onSelect(id)"| Store
```

### User Interactions
1. **Filtering & Searching**:
   - Filter by severity: `All`, `Critical`, `High`, `Medium`, `Low`.
   - Filter by biomarker: `Chlorophyll`, `Cell Water`, `PRI`, `Carotenoid`.
   - Sort by: `Severity`, `Wavelength (nm)`, or `Impact (Δ%)`.
   - Real-time text search across anomaly names and descriptions.
2. **Spectral Reflectance Curve Inspection**:
   - Compares healthy green vegetation baseline against observed pre-symptomatic canopy.
   - Highlights the active diagnostic band range with an illuminated shaded reference area.
3. **Map Synchronization**:
   - Clicking an anomaly card dispatches `selectedAnomalyId` to `useUiStore` and triggers toast confirmation.
   - Map layers highlight the exact 5-acre hotspot coordinates associated with the localized chemical anomaly.
