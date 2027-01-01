# Egypt Cancer Intelligence & Spatial Accessibility (Release 1)

> **Live Interactive Dashboard (Arabic & English):** [Launch on Streamlit Community Cloud](https://egypt-cancer-intelligence-pv7mnkaqmh5h2hmzt8cnh8.streamlit.app)
>
> **Release 1 Scope:** Epidemiological Burden Analytics & Geospatial Accessibility Modeling (**Non-Clinical** — zero clinical diagnosis, staging, or treatment recommendations).

An end-to-end, reproducible data engineering, geospatial analytics, and interactive BI project quantifying Egypt's national cancer burden (**IARC GLOBOCAN 2024**) alongside metric spatial accessibility (`EPSG:32636`) from **WorldPop 2025** gridded population estimates to **28 spatially validated oncology centers** across Egypt's 27 governorates.

Engineered under a strict **Fail Loud, Zero Fabrication & Strict Source Separation** policy, the entire ETL, chunked GIS, Star Schema mart, static 300 DPI visualization, and bilingual (`English` / `العربية`) Streamlit dashboard pipeline runs cleanly within **`<= 325 MB` peak RAM** and is verified by **`34` automated `pytest` checks**.

---

## Key Findings Snapshot

| Domain | Headline Indicator | Value | Provenance & Caveat |
| :--- | :--- | :--- | :--- |
| **National Burden** | Estimated Annual Incidence (Both Sexes) | **135,938** (`ASR 136.1`) | IARC GLOBOCAN 2024 v1.0 (`National` only; `0` site-sum residual) |
| **National Burden** | Estimated Annual Mortality (Both Sexes) | **80,244** (`ASR 82.1`) | Leading mortality site: Liver (`21,018`, `26.2%`) |
| **National Burden** | 5-Year Prevalence / Exploratory MIR | **315,593** / **0.5903** | MIR is an exploratory descriptive proxy only (not direct survival) |
| **Spatial Access** | Pop-Weighted Mean / Median Distance | **22.41 km** / **15.80 km** | Straight-line `EPSG:32636` lower-bound proximity (`25` active general centers) |
| **Spatial Access** | Estimated Residents `> 60 km` / `> 100 km` | **4.09M (`3.48%`)** / **1.89M (`1.61%`)** | WorldPop 2025 1km Constrained + **GADM v4.1** (`117.5M` pop; `99.83%` direct match) |
| **Registry Coverage** | Sub-National Published Registry Scope | **5 Covered / 22 Uncovered** | `COVERAGE_ONLY` mode; uncovered governorates strictly `NULL` (never `0`) |

### Selected Publication Figures (`300 DPI`)

![Egypt Top 10 Cancer Sites — Incidence vs. Mortality](reports/figures/01_globocan_top10_incidence_mortality.png)

![Egypt Oncology Spatial Accessibility Choropleth Map](reports/figures/06_egypt_oncology_access_choropleth.png)

![Egypt National Cancer Registry Geographic Coverage](reports/figures/05_registry_coverage_map.png)

---

## Architecture & Tech Stack

- **Data Engineering & BI Mart:** `Python 3.12`, `DuckDB`, `PyArrow` (**ZSTD-compressed Parquet**), `Pandas`, `OpenPyXL`
- **Geospatial & Memory-Safe Raster Processing:** `GeoPandas`, `Shapely`, `PyProj` (`EPSG:4326` -> `EPSG:32636`), `Rasterio` (`block_windows` streaming — zero dense raster DataFrame loads), `SciPy cKDTree`
- **Visualization & Interactive Apps:** `Matplotlib` (`300 DPI` corporate palette), `Folium` (toggleable HTML choropleth & layers), `Plotly`, `Streamlit` (cached 4-view MVP), Power BI Star Schema handoff
- **Quality & Testing:** `Pytest` + `streamlit.testing.v1.AppTest` (`0` orphan FKs, `0` hardcoded paths, strict read-only raw data tests)
- **Peak Memory Footprint:** `~105–325 MB` across all pipeline stages (well below the `<= 6 GB RAM` ceiling)

### Repository Layout
```text
egypt-cancer-intelligence/
├── AGENT_RULES.md                 # Non-negotiable zero-fabrication & geospatial rules
├── configs/governorate_mapping.json # Master 27-governorate Arabic/English/P-code normalizer
├── data/
│   ├── raw/                       # Read-only raw inputs (large rasters/archives gitignored)
│   ├── processed/                 # Intermediate Parquet/GeoPackages & simplified web GeoJSON
│   └── mart/                      # 6 ZSTD Star Schema Parquet tables + mart_schema_manifest.json
├── src/
│   ├── audit/audit_raw_data.py    # Task 01: Read-only raw data auditor
│   ├── etl/run_etl.py             # Task 02: Dimensions, Admin 1, 5-check spatial validation, GLOBOCAN
│   ├── analytics/run_burden_analysis.py # Task 03: Burden reconciliation, MIR flags & 5-gov coverage
│   ├── gis/compute_accessibility.py     # Task 04: Windowed WorldPop 2025 + 3-cohort cKDTree GIS
│   └── mart/run_mart_and_visuals.py     # Task 05: Star Schema mart + 6 PNGs + interactive HTML map
├── app/                           # Task 06: 4-view cached Streamlit MVP (main.py, data_loader.py)
├── docs/power_bi_handoff.md       # Power BI Desktop Star Schema & starter DAX guide
├── reports/                       # Research summary, audit matrix, validation reports & 300 DPI figures
└── tests/                         # Full automated verification & headless AppTest suite
```

---

## Reproducibility & Quickstart

### 1. Environment Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Launch the Interactive Streamlit Dashboard (Using Tracked Star Schema Mart)
```powershell
streamlit run app/main.py
```

### 3. Re-Run the Full End-to-End Pipeline (When Raw Files Are Present in `data/raw/`)
```powershell
python src/audit/audit_raw_data.py
python src/etl/run_etl.py
python src/analytics/run_burden_analysis.py
python src/gis/compute_accessibility.py
python src/mart/run_mart_and_visuals.py
```

### 4. Run Automated Verification Tests
```powershell
pytest -v
```

---

## Data Provenance & Methodological Boundaries

- **IARC GLOBOCAN 2024 v1.0 (Egypt):** National-level statistical estimates only (`fact_cancer_burden.parquet` has no `gov_pcode` key and is never disaggregated to governorates). `CAN_038` (*Unspecified sites*) yields `MIR > 1.0` (`1.0021`) in modeled estimates and is preserved unclamped with `mir_flag = 'EXCEEDS_ONE_REVIEW'`.
- **WorldPop 2025 (1km Constrained UN-Adjusted) & GADM v4.1 Admin 1:** Distances are computed in `EPSG:32636` meters and represent **approximate straight-line (Euclidean) geographic accessibility lower bounds ONLY**—not road driving times, wait times, or clinical care quality (e.g., South Sinai's straight-line nearest hub crosses the Gulf of Suez to Qena). Upgrading from `geoBoundaries` to **GADM v4.1** (`gadm41_EGY_1.json`) eliminated New Valley's eastern Nile Valley overlap (`2.36M -> 307k` residents; `234.67 km` mean distance).
- **Curated Oncology Centers (`28` Verified Active Facilities):** Every coordinate was verified from OpenStreetMap, Wikidata, or Google Maps building pins (`source_url` included). Under GADM v4.1, **27/28** centers fall `0.0 m` inside their exact governorate polygon (including `ONC_EG_007` Al-Salam inside Cairo), while `ONC_EG_022` (*Shefaa Al-Orman*, New Thebes, officially Luxor) carries a documented `1,631.9 m` border-generalization warning (`<= 2.0 km` tolerance). `has_radiotherapy` is recorded honestly as `Unknown` in the CSV export pending direct facility audit.
- **Optional Sources (`CAPMAS` & `National Cancer Registry`):** No unauthenticated direct CSV/Excel endpoints exist publicly; both optional buckets were cleanly skipped with zero fabricated placeholder rows, and the 22 governorates outside the published 5-governorate registry scope are explicitly labeled `No_Published_Registry_Data` (`NULL`, never `0`).
- **Full Reports:** See [Executive Research Summary](reports/phase1_research_summary.md), [Cancer Burden Analysis](reports/cancer_burden_analysis.md), [Spatial Accessibility Analysis](reports/spatial_accessibility_analysis.md), [Oncology Centers Validation](reports/oncology_centers_validation.md), and [Power BI Handoff Guide](docs/power_bi_handoff.md).
