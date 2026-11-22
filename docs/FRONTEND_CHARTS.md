# TerraSpectra Frontend Charts & Acreage Visualization Guide

## Overview
TerraSpectra provides interactive visual analytics components designed for farm managers and agronomists to assess spatial disease risk across 1,000-acre agricultural properties.

## Visualization Components

### 1. `AcreageAtRiskChart` (`web/src/components/charts/AcreageAtRiskChart.tsx`)
- **Dual Visual Modes**:
  - **Horizontal Bar View**: Stacked breakdown allowing comparative inspection between healthy crops, pre-symptomatic stress (~21-day forecast horizon), and visible blight.
  - **Donut View**: Proportional distribution view with 45px inner radius and 70px outer radius.
- **Interactive Legend**: Displays color swatches matching design tokens (`#10b981`, `#f59e0b`, `#ef4444`) with live acre and percentage figures.
- **Export CSV Feature**: 1-click generation and browser download of the farm acreage report.
- **Accessibility & Animations**: Standard ARIA role `region`, labeled SVGs, and 400ms transition curves.

### 2. `RiskThresholdSlider` (`web/src/components/common/RiskThresholdSlider.tsx`)
- Slider range: $0.10$ to $0.90$ with $0.05$ step.
- Real-time recalculation of acreage breakdowns using `computeAcreageWithThreshold`.
- Quick-select presets:
  - **Early Alert (0.35)**: Maximizes recall to flag subtle early biochemical shifts.
  - **Balanced (0.50)**: Standard operating threshold.
  - **Action Confirmed (0.70)**: High specificity for targeted fungicide dispatch.

### 3. `ResponsiveChartContainer` (`web/src/components/charts/ResponsiveChartContainer.tsx`)
- Wrapper around Recharts `ResponsiveContainer` ensuring robust rendering without layout jitter or zero-dimension errors in headless testing environments.
