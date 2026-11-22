# TerraSpectra Analytics Components & Panel Architecture

## Overview
The Analytics Module provides real-time crop health monitoring, acreage quantification, and early fungal blight hotspot warnings (~21 days ahead of symptoms) across the 1,000-acre agricultural parcel.

## Components Hierarchy
```
RightSidebar (Collapsible right aside container)
└── AnalyticsPanel (Primary analytics container with refresh & live data hooks)
    ├── Header (Farm ID, Scene ID, Forecast Horizon badge)
    ├── KPI Grid
    │   ├── StatCard (Total Farm Acreage: 1,000 ac)
    │   ├── StatCard (At-Risk Area with warning badge)
    │   ├── StatCard (5-Acre Blight Hotspot indicator)
    │   └── StatCard (Model Uncertainty from MC-Dropout)
    ├── Hotspot Alert Banner (Triggered when 5-acre blight risk zone is detected)
    ├── Tabs (Overview | Acreage | Spectral Anomalies)
    └── Tab Content
        ├── Overview: AcreageDistributionChart (Recharts horizontal bar chart)
        ├── Acreage: Full breakdown table (Healthy, Pre-Symptomatic, Diseased)
        └── Spectral: Hyperspectral band anomaly cards (Red-Edge shift, PRI, SWIR)
```

## Utilities & Data Flow
1. **`useAnalytics(sceneId)`**:
   - Queries the API or fallback scenario.
   - Merges real-time classified raster cells from `usePrediction` to calculate exact farm acreage metrics.
2. **`computeAcreageFromCells(cells, gsdM)`**:
   - Computes exact pixel-to-acre conversions (1 pixel at 30 m GSD = 900 m² ≈ 0.2224 acre).
   - Generates breakdown and distribution arrays for charting.
3. **`ResponsiveChartContainer` & `CHART_THEME`**:
   - Responsive Recharts wrapper ensuring consistent styling, dark theme tokens, and dynamic layout scaling.
