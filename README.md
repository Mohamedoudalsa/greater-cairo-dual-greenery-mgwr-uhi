# Dual-Perspective Urban Greenery and 3D Morphological Controls on Land Surface Temperature in Greater Cairo (500 m MGWR)

[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

## Overview
This repository contains the complete, reproducible GeoAI and spatial econometrics pipeline for studying how top-down satellite vegetation (**NDVI**), pedestrian-level street-view greenery (**GVI**), 2D/3D building morphology (**BD, FAR, BH, BH_SD, BV, BV_SD**), Local Climate Zones (**LCZ**), and hydro-spatial gradients (**Distance to the Nile River**) govern **Summer Peak** and **Winter Baseline** Land Surface Temperature (**LST**) across **Greater Cairo, Egypt** at **500 m × 500 m** resolution.

Adapting and advancing Huang et al. (2025, *Scientific Reports* 15:23759, `10.1038/s41598-025-07904-8`) from humid subtropical Guangzhou to hyper-arid Greater Cairo, every dataset in this pipeline is acquired directly from real open-source APIs with full audit logging in `02_code/verification_log.json`.

## Key Empirical Findings
- **Metropolitan Thermal Regime (`n = 3,941` valid 500 m cells, 985.25 km²):** Summer Peak LST spans **31.99–53.89 °C** (mean **46.56 °C**); Winter Baseline LST spans **17.50–27.45 °C** (mean **22.42 °C**). Strong spatial clustering: Global Moran's $I = 0.8180$ ($Z = 103.18$, $p < 0.001$).
- **Dual-View Greenery Divergence:** Normalized NDVI significantly exceeds street-level GVI across four of five sampled districts (Maadi South $p < 0.001$, New Cairo South $p = 0.0028$, Shubra North $p = 0.0037$, New Cairo North $p = 0.0159$) and all four sampled LCZs, reflecting walled private/compound vegetation inaccessible to pedestrians.
- **MGWR Superiority:** Summer Peak MGWR achieves **$R^2 = 0.9458$**, **Adj. $R^2 = 0.9196$**, **AICc = 73.80**, **RSS = 4.229** (vs. OLS RSS = 7.766, GWR AICc = 78.03); Winter Baseline MGWR achieves **$R^2 = 0.9219$**, **AICc = 107.72** (vs. OLS AICc = 118.10, GWR AICc = 120.44).
- **Hyper-Arid Physical Inversion:** Unlike humid Guangzhou where building density warms ($\beta = +0.287$), Greater Cairo's **BD** ($\beta = -0.3423$, 100% significant) and **BVF** ($\beta = -0.1773$, 87.2% significant) strongly **cool** daytime surfaces via canyon shading, while **Distance to the Nile** warms ($\beta = +0.3054$, 100% significant). **NDVI** operates globally ($bw = 77$, $\beta = -0.5149$), whereas street-level **GVI** acts regionally/locally ($bw = 33$, $\beta$ down to $-0.2065$).

## Repository Architecture
```text
├── 01_data/
│   ├── 01_raw/              # District boundaries (raw rasters/images excluded via .gitignore)
│   └── 02_processed/        # 500 m × 500 m GeoPackages & CSVs (satellite, buildings, SVI, MGWR)
├── 02_code/
│   ├── 01_gee_lst_ndvi_extraction.py     # Landsat 8/9 C2 L2 (Planetary Computer STAC / GEE)
│   ├── 02_3d_building_morphology.py      # 582,603 Overture Maps 3D buildings via DuckDB + LCZ
│   ├── 03_streetview_segmentation.py     # KartaView + Panoramax + Overture roads + SegFormer-B0
│   ├── 04_spatial_econometrics_mgwr.py   # Mann-Whitney U, Moran's I/LISA, VIF, OLS/GWR/MGWR
│   ├── 05_generate_figures_tables.py     # 8 publication 300-DPI figures + formatted DOCX tables
│   ├── 06_build_manuscript.py            # Named & Anonymized .docx/.tex + Submission Docs
│   ├── 07_verify_submission.py           # Automated compliance & audit verification
│   ├── fetch_verified_references.py      # Crossref REST API reference verifier (59 DOIs)
│   ├── requirements.txt
│   └── verification_log.json             # Complete auditable execution log
├── 03_figures/              # 8 publication-ready 300-DPI PNG figures
├── 04_tables/               # CSV and formatted DOCX statistical tables
├── 05_manuscript/
│   ├── named_version/       # Full .docx, .tex, Highlights & Graphical Abstract
│   ├── anonymized_version/  # Double-blind peer-review .docx & .tex
│   ├── references.bib       # Crossref API-verified BibTeX
│   └── verified_references.json
└── 06_submission_docs/      # Cover Letter, Title Page, CRediT / Data / AI Declarations
```

## Reproduction Instructions
```bash
python -m venv .venv
.venv\Scripts\pip install -r 02_code/requirements.txt

.venv\Scripts\python 02_code/01_gee_lst_ndvi_extraction.py
.venv\Scripts\python 02_code/02_3d_building_morphology.py
.venv\Scripts\python 02_code/03_streetview_segmentation.py
.venv\Scripts\python 02_code/04_spatial_econometrics_mgwr.py
.venv\Scripts\python 02_code/05_generate_figures_tables.py
.venv\Scripts\python 02_code/fetch_verified_references.py
.venv\Scripts\python 02_code/06_build_manuscript.py
.venv\Scripts\python 02_code/07_verify_submission.py
```

## Author & Citation
**Mohamed Mohamed Ouda**  
Department of Architecture, College of Architecture and Planning, King Khalid University, Abha 61421, Saudi Arabia  
Email: `mouda@kku.edu.sa`
