# TerraSpectra — Mid-Project Demonstration Script (v0.1.0)

**Target Audience:** Project Review Committee & Stakeholders  
**Duration:** ~5–7 minutes  
**Goal:** Demonstrate 224-band hyperspectral data ingestion, out-of-core memory safety, pre-visual blight prediction, and interactive 3D GIS visualization.

---

## Step 1: System Boot & Architecture Walkthrough (1 min)
1. Display the monorepo architecture:
   - `src/terraspectra/`: Data pipelines, 3D-CNN model architecture, and training engine.
   - `web/`: React 18, Deck.gl 9, Mapbox GL, and Zustand client.
2. Run backend test suite:
   ```bash
   pytest tests/unit
   ```
   *Expectation: 68+ tests pass in seconds with zero regressions.*

---

## Step 2: Extraction Audit & Memory Proofs (1.5 min)
1. Run the memory extraction audit:
   ```bash
   python scripts/audit_memory.py
   ```
2. Point out:
   - Theoretical size of a regional $2048 \times 2048 \times 224$ raster is **3.75 GB**.
   - With memory-mapped windowed streaming, process RSS remains **$< 185$ MB** (well below the 2.0 GB ceiling).
   - Zero CUDA Out-Of-Memory exceptions occurred.

---

## Step 3: Launch Web GIS Dashboard (2 min)
1. Start the Vite development server:
   ```bash
   cd web && npm run dev
   ```
2. Navigate to `http://localhost:5173`.
3. Highlight the 3D GIS viewport:
   - Show the 1,000-acre farm parcel boundary (`F` key).
   - Show the 4 cadastral field parcels (`P` key).
   - Enable the Disease Risk Heatmap (`H` key).
   - Toggle 3D Topographic Elevation (`T` key) and adjust camera pitch to 45°.

---

## Step 4: 21-Day Pre-Symptomatic Blight Detection (1.5 min)
1. Point to the amber and red risk zones:
   - Amber indicates **pre-symptomatic stress** (chlorophyll and leaf-water decline invisible to human eyes, forecasting symptoms ~21 days ahead).
   - Red highlights the **5-acre focal risk zone** within the 1,000-acre parcel.
2. Hover over individual 30m pixels to show the **Pixel Inspector** HUD:
   - Row/Column coordinates, Disease Risk Probability, Severity Index, Uncertainty score, and Estimated Days to Symptoms.
3. Toggle GCP Calibration Markers (`G` key):
   - Show crosshair reticle aligning with the farm center and boundary corners within $< 15$m tolerance.

---

## Step 5: Summary & Next Steps (Week 3) (1 min)
- Wrap up by previewing Week 3: Vision Transformer (ViT) spatial attention hybrid integration and FastAPI GPU tiling endpoint.
