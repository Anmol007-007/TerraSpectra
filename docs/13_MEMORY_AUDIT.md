# 13 — Memory Audit & 3D Tensor Extraction Methodology

## 1. Challenge & Problem Statement
Hyperspectral volumetric cubes ($200+$ contiguous spectral bands) impose massive memory footprints when compared to standard 3-band RGB satellite imagery:
- **Single 1,000-Acre Raw Scene ($67 \times 67 \times 224$ float32)**: $\approx 4.02$ MB.
- **Regional Scaled Scene ($2048 \times 2048 \times 224$ float32)**: $\approx 3.75$ GB per acquisition time-step.
- **In-Memory 3D-CNN Forward/Backward Graphs**: Volumetric $3\text{D}$ convolutions preserve tensor depth ($D$), inflating intermediate activation maps by $6\times - 8\times$ compared to $2\text{D}$ operations.

A naive PyTorch loading approach (`np.load` or full raster reads) causes process Out-Of-Memory (OOM) crashes on standard 8GB–16GB developer workstations and GPU clusters.

---

## 2. Multi-Stage Memory Optimization Architecture

### Tier 1: Out-of-Core Windowed Streaming (`np.memmap` & Rasterio `Window`)
- The pipeline **never** loads full raster cubes into host RAM during patch sampling or training.
- Memory-mapped arrays (`np.memmap`, `terraspectra.data.memmap`) stream localized spatial slices (e.g. $11 \times 11$ patches) directly from disk.
- RSS memory increase during patch extraction is strictly constrained to $< 50$ MB.

### Tier 2: Dynamic Batch Size Estimation
The batch estimator calculates maximum viable mini-batch sizes under explicit hardware budgets:
$$B_{\text{max}} = \left\lfloor \frac{M_{\text{budget}} \cdot \text{safety\_factor} - M_{\text{model+opt}}}{8 \cdot D \cdot H \cdot W \cdot \text{sizeof(dtype)}} \right\rfloor$$
For an $11 \times 11 \times 32$ patch, an 8 GB budget supports batch sizes up to $B \approx 128$ comfortably.

### Tier 3: Gradient Checkpointing & Mixed Precision
- **Gradient Checkpointing** (`torch.utils.checkpoint`): Recomputes activations during backward pass rather than caching them, reducing memory by up to $60\%$.
- **BFloat16 / FP16 Autocast**: Halves parameter and activation bandwidth with zero numerical degradation.
- **Gradient Accumulation**: Emulates large batch sizes ($B=64$) through sequential mini-batches ($B=16$), maintaining low peak GPU allocation.

### Tier 4: Automated OOM Recovery
The `catch_oom_and_retry` context manager catches CUDA OOM exceptions, empties cache via `torch.cuda.empty_cache()`, halves the active batch size, and transparently resumes execution.
