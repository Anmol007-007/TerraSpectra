# 12 — Frontend Data Layer & Inspector Architecture

## 1. Overview
The TerraSpectra web dashboard couples high-performance Deck.gl WebGL rendering with a robust asynchronous data layer built on **TanStack React Query**, **Zustand**, and **Zod**.

---

## 2. Component Architecture
```
                                 ┌─────────────────────────┐
                                 │   QueryClientProvider   │
                                 └────────────┬────────────┘
                                              │
                                 ┌────────────▼────────────┐
                                 │      ErrorBoundary      │
                                 └────────────┬────────────┘
                                              │
                      ┌───────────────────────┴───────────────────────┐
                      ▼                                               ▼
         ┌─────────────────────────┐                     ┌─────────────────────────┐
         │     AppLayout + Map     │                     │     ToastContainer      │
         └────────────┬────────────┘                     └─────────────────────────┘
                      │
        ┌─────────────┴─────────────┐
        ▼                           ▼
┌──────────────┐            ┌──────────────┐
│ BaseMap (GL) │            │ DeckGLOverlay│
└──────────────┘            └───────┬──────┘
                                    │
                                    ▼
                         ┌───────────────────────┐
                         │    PixelInspector     │
                         │ ├─ SpectralChart (SVG)│
                         │ └─ Context Tooltips   │
                         └───────────────────────┘
```

---

## 3. Data Fetching & Resiliency
- **API Client (`web/src/api/client.ts`)**: Built-in timeout (10s AbortController) and 2 exponential backoff retries.
- **TanStack React Query (`web/src/hooks/usePrediction.ts`, `useScene.ts`)**: Automatic caching, 5-minute `staleTime`, background revalidation.
- **Offline / Server Fallback**: When API server is offline, falls back seamlessly to pre-bundled synthetic prediction scenarios (`web/src/api/mocks/farm_001_result.json`).
- **MSW Adapter (`web/src/api/mockAdapter.ts`)**: Provides mock REST handlers for hermetic unit testing and standalone frontend development.

---

## 4. Interactive Pixel Inspector & Telemetry
- **Cell Picking**: Real-time picking via Deck.gl `GridCellLayer` (30m GSD).
- **Pixel Telemetry**: Live disease risk, lesion severity, Monte Carlo uncertainty ($\pm \sigma$), and forecast incubation countdown (days to visible symptoms).
- **Spectral Signature Mini-Chart**: Visualizes full-spectrum reflectance curve (400–2400 nm) comparing healthy foliage against pre-symptomatic red-edge attenuation and necrosis.
- **Camera Navigation**: Single-click "Zoom to Pixel" recenters map camera at high zoom ($z=16.5$).
