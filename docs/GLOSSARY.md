# Glossary of Hyperspectral & Geospatial Terms

- **Band / Channel**: A narrow wavelength slice of the electromagnetic spectrum (TerraSpectra uses 224 bands across `400–2500 nm`).
- **GSD (Ground Sampling Distance)**: Ground distance represented by one pixel's width (`30 m` for Hyperion-class sensors).
- **NDVI (Normalized Difference Vegetation Index)**: `(NIR - Red) / (NIR + Red)`, measuring canopy greenness and biomass.
- **PRI (Photochemical Reflectance Index)**: `(R531 - R570) / (R531 + R570)`, sensitive to xanthophyll cycle pigment changes under early stress.
- **Red-Edge Shift**: Blueward shift in the `680–750 nm` reflectance inflection point caused by chlorophyll decline prior to visible necrosis.
- **SWIR (Short-Wave Infrared)**: `1000–2500 nm` region sensitive to leaf water content (`970/1200/1450/1940 nm`) and dry-matter changes.
- **PROSPECT-D**: Radiative transfer model simulating leaf optical reflectance and transmittance from chlorophyll, carotenoid, water, and dry-matter concentrations.
- **ECE (Expected Calibration Error)**: Measure of how closely predicted probabilities match observed empirical accuracy.
- **Hann Window**: Smooth raised-cosine weighting mask used to blend overlapping inference tiles without boundary seams.
