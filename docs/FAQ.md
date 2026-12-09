# Frequently Asked Questions (FAQ)

**Q: Does TerraSpectra require real NASA Hyperion or ESA PRISMA imagery to run?**  
No. A physics-grounded synthetic data generator (`terraspectra.synth`) is the default and works 100% offline.

**Q: How does a 5-acre hotspot map to 30 m GSD pixels?**  
At 30 m Ground Sampling Distance, 1 pixel = `900 m²` ≈ `0.2224` acres. A 5-acre zone is ~22–23 pixels, and a 1,000-acre farm is `67×67` pixels (`4,489` pixels).

**Q: How does TerraSpectra avoid running out of RAM on large satellite cubes?**  
All raster readers stream fixed spatial windows (`Window` / `iter_blocks` / HDF5 chunks), Welford normalization accumulates stats in a single pass, and tiled inference blends Hann-windowed outputs in memory-mapped arrays.

**Q: Why are bands around 1400 nm and 1900 nm dropped?**  
Atmospheric water-vapor absorption (`~1350–1460 nm`, `~1790–1960 nm`, `>2400 nm`) introduces severe sensor noise and is masked out during preprocessing.
