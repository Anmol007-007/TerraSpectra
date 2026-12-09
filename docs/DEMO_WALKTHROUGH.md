# TerraSpectra Demo Walkthrough & Presentation Notes

## 1. One-Command Offline Demo

```bash
make demo
```

Outputs are written to `reports/demo/demo_risk_zones.geojson` and `reports/demo/demo_summary.json` showing:
- **1,000-acre farm** (`67×67` pixels at `30 m` GSD = `998.31` acres)
- **5-acre critical hotspot** isolated (`~22–23` contiguous pixels)
- **21-day forecast lead time** before visible fungal blight symptoms

## 2. Live 3D Dashboard Walkthrough

1. **Map Viewport (`/`):** Inspect the 3D terrain pitch, 30 m GSD heatmap, and red 5-acre risk polygon.
2. **Pixel Inspector:** Hover or click any pixel to view reflectance anomalies (red-edge shift at `705 nm`, PRI decline at `531 nm`).
3. **Analytics Sidebar:** Review `Total Acres`, `At-Risk Acres`, calibrated confidence, and export CSV/PNG reports.
4. **Historical Timeline & Compare Mode:** Scrub across dates, open the **Trend** progression chart, and toggle **Split** or **Swipe** compare mode to visualize pre-symptomatic disease spread.

## 3. Presentation Talking Points

- **Problem:** Fungal blight spreads invisibly for 2–3 weeks before RGB scouting detects it, leading to blanket spraying.
- **Solution:** 224-band hyperspectral cube + `HybridCNNViT` (3D-CNN + Spectral ViT) detects biochemical stress 21 days early.
- **Engineering:** Out-of-core streaming (`< 185 MB` RSS), Hann-windowed GPU tiling, FastAPI with SQLite/DiskCache/Prometheus, and Deck.gl 9 3D GIS.
