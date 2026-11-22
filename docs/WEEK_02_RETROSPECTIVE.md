# Week 2 Retrospective & Mid-Project Assessment (Days 6–10)

## Weekly Write-Up: Week 2 (Days 6–10)
- **What was built:** 3D-CNN feature extractor with SE spectral attention, class-imbalance loss suite (Focal Loss, Class-Balanced weights), memory profiler and extraction audit, affine GIS coordinate alignment with 5 canonical GCP fixtures, and interactive Deck.gl 3D pixel inspector with crosshair HUD.
- **Fixes:** Applied $+0.5$ half-pixel centering offset in geo transforms; added big-endian to native byteorder conversion; tuned Windows multi-worker spawning; memoized Deck.gl layer builders.
- **Challenges:** Managing memory consumption of multi-gigabyte $2048 \times 2048 \times 224$ scenes on consumer RAM.
- **Learnings:** Memory-mapped streaming (`np.memmap`) paired with gradient checkpointing keeps active RSS $<185$ MB, completely preventing OOMs.

---

## Week 3 Goals (Days 11–15) Preview
1. **Vision Transformer (ViT) Spatial Hybrid (Days 11–12):**
   - Implement spatial multi-head self-attention module.
   - Fuse 3D-CNN spectral features with ViT spatial patch tokens.
2. **FastAPI Inference Service & GPU Tiling (Days 13–14):**
   - Implement REST endpoints for tile inference (`/api/v1/predict/tile`).
   - Implement overlapping Hann window blending to eliminate edge tiling seams.
3. **End-to-End Pipeline Integration (Day 15):**
   - Connect frontend API client with live FastAPI backend.
   - Conduct complete 21-day blight forecast end-to-end integration tests.
