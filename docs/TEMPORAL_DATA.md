# Temporal Data and Multi-Horizon Labels

## 1. Overview
TerraSpectra forecasts fungal blight pre-symptomatically up to 21 days before visible necrotic lesions emerge. The temporal data subsystem provides multi-horizon label generation, multi-acquisition sequence collation, temporal pooling, delta spectral features, time encodings, and temporal partitioning without lookahead leakage.

## 2. Multi-Horizon Forecasting
Crop blight progresses through biochemical stages (chlorophyll breakdown, loss of cellular turgor, carotenoid/xanthophyll fluctuations) before macroscopic symptoms appear at day 0.

Forecasting is evaluated across three discrete management horizons:
- **7-day horizon ($H=7$)**: Imminent symptom expression; immediate emergency localized spray required.
- **14-day horizon ($H=14$)**: Intermediate warning; scouting and preventative bio-fungicide treatment window.
- **21-day horizon ($H=21$)**: Earliest reliable pre-symptomatic detection threshold via SWIR/red-edge shifts.

### Label Logic
For an acquisition occurring $t$ days before symptoms:
$$\text{label}_h = \mathbb{I}(0 \le t \le h), \quad h \in \{7, 14, 21\}$$
For instance, a patch 18 days from symptoms has horizon labels:
- 7-day: `0.0` (not within 7 days)
- 14-day: `0.0` (not within 14 days)
- 21-day: `1.0` (active/imminent within 21 days)

## 3. Dataset & Sequence Processing
- **TemporalHyperspectralDataset**: Serves sequences of $K$ hyperspectral cubes $[K, 1, D, H, W]$.
- **Temporal Pooling**: Aggregates sequence across time with `mean`, `max`, or `last` pooling into $[1, 1, D, H, W]$.
- **Delta Features**: Computes inter-acquisition change $\Delta_t = \text{cube}_t - \text{cube}_{t-1}$ of shape $[K-1, D, H, W]$ to measure the velocity of chlorophyll/water decline.
- **Time Encodings**:
  - Cyclical seasonal encoding: $\left[\sin\left(\frac{2\pi \cdot \text{DOY}}{365.25}\right), \cos\left(\frac{2\pi \cdot \text{DOY}}{365.25}\right)\right]$.
  - Temporal intervals: normalized elapsed days $\Delta t / 21.0$.

## 4. Date-Based Partitioning
Temporal data is split strictly chronologically:
- **Train**: acquisitions with latest date $\le T_{\text{train\_end}}$.
- **Validation**: acquisitions with $T_{\text{train\_end}} < \text{date} \le T_{\text{val\_end}}$.
- **Test**: acquisitions with $\text{date} > T_{\text{val\_end}}$.
This enforces zero temporal lookahead leakage across splits.
