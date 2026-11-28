# Tiling & Stitching Architecture (`terraspectra.inference`)

TerraSpectra processes arbitrarily large hyperspectral satellite cubes (e.g. `2048x2048+` pixels x `200+` bands) using bounded RAM via windowed tiling and seamless Hann-window stitching.

## Algorithm & Guarantees

1. **Tile Grid Generation (`tiling.py`)**
   - `TilingConfig` validates `tile_size >= 16` and `0 <= overlap < tile_size`, with `stride = tile_size - overlap`.
   - `generate_tile_grid(rows, cols, config)` guarantees **100% pixel coverage** for any positive `(rows, cols)`, including single-tile scenes (`rows, cols <= tile_size`) and non-square scenes.
   - Supports `row_major`, `serpentine`, and `morton` (Z-order) tile ordering via `TileIndex`.

2. **Windowed I/O & Edge Reflection Padding (`tiling.py`)**
   - `read_tile_window` streams only `[row_off:row_off+height, col_off:col_off+width]` from `CubeReader` (Rasterio/HDF5) or memmap arrays—never loading the full cube into RAM.
   - Edge tiles smaller than `tile_size` are padded with `pad_tile_reflection` (iterative reflection, falling back to edge replication for 1-pixel edges).
   - `preprocess_tile` cleans NaN/nodata values, clamps reflectance, and standardizes per tile.

3. **Dynamic GPU Batching & OOM Backoff (`batching.py`)**
   - `select_dynamic_batch_size` estimates peak activation memory against available VRAM (or CPU budget) and snaps to a power of 2.
   - `run_with_oom_backoff` catches `torch.OutOfMemoryError` / CUDA OOM `RuntimeError`, empties the cache, halves the batch size, and retries recursively down to `min_batch_size=1`.
   - `to_device_pinned` uses `pin_memory()` + `non_blocking=True` for CUDA host-to-device transfers; `CUDAStreamRunner` optionally overlaps transfers on a dedicated CUDA stream.

4. **Seamless Hann-Window Stitching (`stitch.py`)**
   - `hann_window_2d` computes a separable 2D Hann window floored at `min_weight=1e-3` so even single-tile scene border pixels receive positive weight.
   - `TileStitcher` (in-memory) and `MemmapTileStitcher` (disk-backed `np.memmap`) accumulate `sum(w * pred)` and `sum(w)` and normalise by `sum(w)` in `finalize()`.
   - **Invariant**: On shift-invariant / small scenes, tiled inference matches full-scene inference within `1e-3`.
