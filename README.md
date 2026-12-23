# Hyper-Arid Thermal Inversion and the Walled-Compound Greenery Gap in Greater Cairo (500 m MGWR, v2.0)

[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

## Overview
This repository archives the complete, reproducible, **leakage-free** geospatial and spatial econometric pipeline accompanying the *Journal of the Indian Society of Remote Sensing (JISRS)* submission examining how overhead satellite vegetation (**NDVI**), pedestrian-level street-view greenery (**GVI**), 2D/3D building morphology (**BD, BH, BH_SD, BV, BV_SD**), Local Climate Zones (**LCZ**), and hydro-spatial gradients (**Distance to the Nile River**) govern **Summer Peak** and **Winter Baseline** Land Surface Temperature (**LST**) across **Greater Cairo, Egypt** at **500 m × 500 m** resolution (1,426.01 km², nine irregular districts).

## Version 2.0 Methodological Safeguards (JISRS Submission)
All updated leakage-free scripts, independent cross-validation outputs, processed GeoPackages/Shapefiles, tables, and audit reports are archived under `JISRS_Submission/`:

1. **Zero Data Leakage / Circularity:** Satellite `NDVI` and building density (`BD`) were completely removed from the LCZ-conditioned IDW street-view interpolation (`0.70 × IDW(k=12, p=2) + 0.30 × LCZ_mean`), dropping active-urban NDVI–GVI correlation to `r = 0.0229` (vs. `r = 0.2328` on the 73 real SegFormer-B0 cells).
2. **Independent Out-of-Sample Cross-Validation:**
   - **Street-View SVI (`n = 73` observed cells, 284 real KartaView/Panoramax photos):** Leakage-free LCZ-IDW achieved **GVI LOOCV RMSE = 0.0251, MAE = 0.0145, R² = 0.6222** (`r = 0.8260`, `p < 0.001`; 10-fold CV `R² = 0.6101`) and **SVF LOOCV RMSE = 0.0931, R² = 0.5828**.
   - **3D Building Heights (`n = 3,009` real height-tagged Overture buildings inside clipped Greater Cairo, stratified 10-fold CV):** Hierarchical imputation achieved **building-level RMSE = 11.88 m, MAE = 4.73 m, R² = 0.4178** and **500 m cell-level (`n = 138` cells with ≥ 3 tagged buildings) RMSE = 3.41 m, MAE = 1.84 m, R² = 0.9493**.
3. **Strictly Observed-Only Statistical Tests (`n = 73` real cells, zero interpolated values):**
   - **Mann–Whitney U (NDVI vs. GVI):** Normalized NDVI significantly exceeds GVI overall (`U = 4,347.5`, `p < 0.001`), across 5 of 6 sampled districts (`p < 0.05`), and across 3 of 4 sampled LCZs (`p < 0.01`).
   - **Observed-Only Sensitivity Analysis (`n = 73`):** Core physical signals hold without interpolation — Bare Soil Index (`r = +0.4084`, `p < 0.001`) and Nile distance (`r = +0.4131`, `p < 0.001`) warm daytime LST, whereas building density (HC3 OLS `β = −0.2799`, `p = 0.013` in summer; `β = −0.4764`, `p = 0.001` in winter) and eye-level `BVF` (`r = −0.2632`, `p = 0.024`) cool daytime surfaces.
4. **Convergent Leakage-Free MGWR (`n = 2,853` active urban cells, 10 screened predictors):**
   - **Summer Peak:** MGWR `R² = 0.8448`, `Adj. R² = 0.8305`, `AICc = 3,307.64` (vs. OLS `R² = 0.6357`, `AICc = 5,237.40`; `ΔAICc = −1,929.8`).
   - **Winter Baseline:** MGWR `R² = 0.7305`, `Adj. R² = 0.7052`, `AICc = 4,893.34` (vs. OLS `R² = 0.4148`, `AICc = 6,589.90`; `ΔAICc = −1,696.6`).
   - **Hyper-Arid Thermal Inversion:** Bare Soil Index (`β = +1.058`), building volume heterogeneity (`β = +0.428`), and Nile distance (`β = +0.271`) drive daytime warming, while building density (`β = −0.185`; winter `−0.360`) and mean building volume (`β = −0.267`) cool daytime surfaces via canyon shading.

## Updated Pipeline Scripts (`JISRS_Submission/07_Updated_Code_and_Data/code/`)
- `03_streetview_interpolation_leakage_free.py` — Leakage-free LCZ-IDW street-view interpolation (zero NDVI/BD coupling)
- `04_independent_validation_and_sensitivity.py` — SVI LOOCV/10-fold CV, 3D building height stratified 10-fold CV, observed-only Mann–Whitney U, and observed-only HC3 OLS sensitivity
- `05_spatial_econometrics_mgwr_leakage_free.py` — Moran's I/LISA, VIF screening, and seasonal OLS/GWR/MGWR
- `06_generate_figures_jisrs.py` — 9 publication-ready 300-DPI figures (`Fig_1`–`Fig_9`, PNG + TIFF)
- `audit_references.py` — Crossref, OpenAlex, and live DOI HTTP audit (47/47 verified references)
- `07_build_jisrs_submission.py` — JISRS DOCX package builder with automated AI-tone, bidirectional citation, and blinding compliance checks

## Author
**Mohamed Mohamed Ouda**  
Department of Architecture, College of Architecture and Planning, King Khalid University, Abha 61421, Saudi Arabia  
Email: `mouda@kku.edu.sa`
