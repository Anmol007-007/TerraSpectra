# Timeline Compare Mode

TerraSpectra's historical timeline supports comparing any baseline acquisition against the currently selected date to visualize pre-symptomatic fungal blight progression.

## Modes

1. **Off** (`compareMode = "off"`): Standard single-date 3D risk map view.
2. **Side-by-Side** (`compareMode = "side-by-side"` / `"Split"`): Splits the viewport into left (**Before** baseline) and right (**After** selected date) panels with health % and acreage-at-risk badges.
3. **Before/After Swipe** (`compareMode = "swipe"` / `"Swipe"`): Overlays a draggable and keyboard-accessible vertical divider (`0–100%`) using `clip-path` so users can scrub across the farm boundary.

## Frame Caching & Performance

- `useSpectralHealth` (`web/src/hooks/useSpectralHealth.ts`) caches enriched `SpectralHealthPoint` frames in an in-memory `Map<string, SpectralHealthPoint>` keyed by `${sceneId}:${date}` and prefetches adjacent dates via TanStack Query.
- `SpectralHealthChart`, `ProgressionStatsCard`, and `CompareOverlay` are wrapped in `React.memo` to avoid unnecessary re-renders during playback.
