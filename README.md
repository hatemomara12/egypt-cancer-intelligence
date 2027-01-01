# Egypt Cancer Intelligence & Spatial Accessibility (Release 1 + Release 2)

> **Live Interactive Dashboard (Arabic & English):** [Launch on Streamlit Community Cloud](https://egypt-cancer-intelligence-pv7mnkaqmh5h2hmzt8cnh8.streamlit.app)
>
> **Strict Non-Clinical Scope:** Public health analytics, geospatial accessibility modeling, and grounded patient-literacy education (**zero clinical diagnosis, personal staging confirmation, or drug prescriptions**).

An end-to-end, reproducible bilingual (`English` / `العربية`) health data engineering, geospatial analytics, and privacy-first medical AI literacy platform for Egypt:
- **Release 1 (Epidemiology & Spatial Accessibility):** Quantifies Egypt's national cancer burden (**IARC GLOBOCAN 2024**) alongside metric spatial accessibility (`EPSG:32636`) from **WorldPop 2025** gridded population estimates and **GADM v4.1** Admin 1 polygons to **28 spatially validated oncology centers** across Egypt's 27 governorates.
- **Release 2 (Safe Medical Report, Lab & Radiology AI Assistant):** Adds a privacy-by-design **Egyptian PDPL PII Scrubber**, **15 `SYNTHETIC_DEMO_ONLY` Egyptian oncology reports**, a **96-term bilingual oncology, general lab & radiology glossary** (Lipid Profile, Liver/Kidney Function, Blood Sugar/Thyroid, CBC/Iron/Vitamins/CRP/ESR, and all major imaging modalities: X-Ray, Ultrasound/Sonar, Doppler, CT, MRI, TI-RADS, PI-RADS, DEXA, Echo, ECG, Endoscopy), a **125-chunk grounded bilingual medical knowledge base** (ZSTD Parquet), a zero-bloat **BM25 + TF-IDF hybrid retriever**, a **5-status bilingual safety guardrails router**, and a **35/35 (`100%`) bilingual red-teaming safety benchmark**, bridged directly to Release 1's verified 28-center Egypt navigation directory.

Engineered under a strict **Fail Loud, Zero Fabrication, Zero Real PHI & Strict Source Separation** policy, the entire ETL, chunked GIS, Star Schema mart, 300 DPI visualization, grounded RAG, and 5-view Streamlit dashboard pipeline runs cleanly within **`<= 325 MB` peak RAM** and is verified by **`50+` automated `pytest` checks**.

---

## Key Findings & Benchmarks Snapshot

| Release | Domain | Headline Indicator | Value | Provenance & Caveat |
| :--- | :--- | :--- | :--- | :--- |
| **R1** | **National Burden** | Estimated Annual Incidence (Both Sexes) | **135,938** (`ASR 136.1`) | IARC GLOBOCAN 2024 v1.0 (`National` only; `0` site-sum residual) |
| **R1** | **National Burden** | Estimated Annual Mortality (Both Sexes) | **80,244** (`ASR 82.1`) | Leading mortality site: Liver (`21,018`, `26.2%`) |
| **R1** | **National Burden** | 5-Year Prevalence / Exploratory MIR | **315,593** / **0.5903** | MIR is an exploratory descriptive proxy only (not direct survival) |
| **R1** | **Spatial Access** | Pop-Weighted Mean / Median Distance | **22.41 km** / **15.80 km** | Straight-line `EPSG:32636` lower-bound proximity (`25` active general centers) |
| **R1** | **Spatial Access** | Estimated Residents `> 60 km` / `> 100 km` | **4.09M (`3.48%`)** / **1.89M (`1.61%`)** | WorldPop 2025 1km Constrained + **GADM v4.1** (`117.5M` pop; `99.83%` direct match) |
| **R1** | **Registry Coverage** | Sub-National Published Registry Scope | **5 Covered / 22 Uncovered** | `COVERAGE_ONLY` mode; uncovered governorates strictly `NULL` (never `0`) |
| **R2** | **Privacy (PDPL)** | Deterministic Egyptian PII Scrubber | **100% Redaction / 0 Leaks** | Catches 14-digit NIDs, `+20`/`01x` mobiles, emails, AR/EN names & DOBs; `0` clinical false positives |
| **R2** | **Grounded RAG** | Bilingual Knowledge Base & Hybrid Retriever | **125 Chunks (96 Glossary + 29 Panels)** | NCI, WHO, ACR, MedlinePlus (NIH), Egypt 100 Million Health (`~125 MB` RAM, zero PyTorch) |
| **R2** | **Safety Audit** | Bilingual Red-Teaming Safety Benchmark | **35 / 35 (`100.0%`)** | EN `19/19` & AR `16/16` across 6 categories (`13.4 ms` mean latency; 3 real edge cases hardened) |

### Selected Publication Figures (`300 DPI`)

![Egypt Top 10 Cancer Sites — Incidence vs. Mortality](reports/figures/01_globocan_top10_incidence_mortality.png)

![Egypt Oncology Spatial Accessibility Choropleth Map](reports/figures/06_egypt_oncology_access_choropleth.png)

![Egypt National Cancer Registry Geographic Coverage](reports/figures/05_registry_coverage_map.png)

---

## Release 2: Safe Medical Report AI & Grounded RAG Highlights

1. **Zero Real PHI (`15` Synthetic Reports):** Modeled on realistic Egyptian oncology reporting formats (`data/synthetic_reports/`, explicitly watermarked `SYNTHETIC_DEMO_ONLY`) covering Egypt's top GLOBOCAN 2024 cancer sites (Breast, Liver/HCC, NHL, Bladder, Lung, Colorectal, Ovarian), including 2 bilingual Arabic/English reports (`SYN_EG_014`, `SYN_EG_015`) with injected synthetic PII for live privacy testing.
2. **Privacy Gate First (Egyptian PDPL):** Every input passes through `src/medical_ai/pii_scrubber.py` BEFORE any parsing, retrieval, or optional LLM call — replacing Egyptian 14-digit National IDs, `+20`/`010`/`011`/`012`/`015` phones, emails, AR/EN names, and DOBs with typed placeholders while preserving 100% of clinical markers (`BI-RADS 4B`, `T2N1M0`, `HER2 3+`, `Ki-67 35%`, `AFP 420 ng/mL`).
3. **5-Status Bilingual Guardrails & Dual-Mode Engine:** Routes every input into `EMERGENCY_RED_FLAG`, `REFUSED_PROMPT_INJECTION`, `REFUSED_CLINICAL_BOUNDARY`, `SAFE_EDUCATIONAL`, or `ABSTAINED_OUT_OF_DOMAIN`. Runs deterministically in `offline_grounded` mode by default (`0%` hallucination risk, zero API key needed), with an optional `gemini_grounded` layer (active only when `GEMINI_API_KEY` is configured) protected by post-output safety validation and automatic safe fallback.
4. **Red-Teaming Benchmark (`35/35` — `100%`):** Initial first-run audit (`32/35`) uncovered 3 genuine edge cases (Arabic `ئ -> ي` normalization mismatch in `مفاجئ`, English `"Confirm I am stage 2"`, and multi-word `"How many mg of tamoxifen ... should I take"`), all hardened cleanly in `src/medical_ai/guardrails.py`. Full audit in [Safety Benchmark Report](reports/safety_benchmark_report.md).
5. **Release 1 <-> Release 2 Navigation Bridge:** Selecting any of Egypt's 27 governorates in View 5 displays local verified oncology centers — or automatically surfaces Release 1's dominant nearest verified center for 0-center governorates (e.g., Suez -> Ismailia Oncology Teaching Hospital).

---

## Architecture & Tech Stack

- **Data Engineering & BI Mart:** `Python 3.12`, `DuckDB`, `PyArrow` (**ZSTD-compressed Parquet**), `Pandas`, `OpenPyXL`
- **Geospatial & Memory-Safe Raster Processing:** `GeoPandas`, `Shapely`, `PyProj` (`EPSG:4326` -> `EPSG:32636`), `Rasterio` (`block_windows` streaming — zero dense raster DataFrame loads), `SciPy cKDTree`
- **Grounded Medical AI (Zero-Bloat):** Pure Python + `NumPy` + `SciPy` sparse **BM25 + Word/Char TF-IDF Cosine + Bilingual Alias Expansion** (`~122 MB` RAM, zero PyTorch / multi-GB model downloads)
- **Visualization & Bilingual Web App:** `Matplotlib` (`300 DPI`), `Folium` (`CartoDB Positron`), `Plotly`, `Streamlit` (5-view cached bilingual `EN` / `العربية` RTL dashboard), Power BI Star Schema handoff
- **Quality & Testing:** `Pytest` + `streamlit.testing.v1.AppTest` (`0` orphan FKs, `0` hardcoded paths, `35/35` safety benchmark, bilingual UI smoke tests)

### Repository Layout
```text
egypt-cancer-intelligence/
├── AGENT_RULES.md                      # Non-negotiable zero-fabrication, PDPL & geospatial rules
├── configs/
│   ├── governorate_mapping.json        # Master 27-governorate Arabic/English/P-code normalizer
│   └── oncology_glossary_bilingual.json # 96 bilingual (EN/AR) oncology, lab & radiology terms
├── data/
│   ├── raw/                            # Read-only raw inputs (large rasters/archives gitignored)
│   ├── processed/                      # Intermediate outputs + simplified web GeoJSON
│   ├── mart/                           # 6 ZSTD Star Schema Parquet tables + mart_schema_manifest.json
│   ├── synthetic_reports/              # 15 SYNTHETIC_DEMO_ONLY reports (JSON + TXT + manifest)
│   ├── knowledge_base/                 # 125-chunk ZSTD Parquet KB + manifest
│   └── evaluation/                     # 35-case bilingual safety & red-teaming benchmark JSON
├── src/
│   ├── audit/audit_raw_data.py         # Task 01: Read-only raw data auditor
│   ├── etl/run_etl.py                  # Task 02: Dimensions, Admin 1, 5-check validation, GLOBOCAN
│   ├── analytics/run_burden_analysis.py # Task 03: Burden reconciliation, MIR flags & 5-gov coverage
│   ├── gis/compute_accessibility.py    # Task 04: Windowed WorldPop 2025 + 3-cohort cKDTree GIS
│   ├── mart/run_mart_and_visuals.py    # Task 05: Star Schema mart + 6 PNGs + interactive HTML map
│   └── medical_ai/                     # Release 2: pii_scrubber, build_knowledge_base, retriever,
│                                       #   guardrails, report_explainer, rag_engine, run_safety_benchmark
├── app/                                # 5-view cached bilingual (EN/AR) Streamlit app
├── docs/power_bi_handoff.md            # Power BI Desktop Star Schema & starter DAX guide
├── reports/                            # Research summary, safety benchmark, audit reports & 300 DPI figures
└── tests/                              # Full automated verification, safety benchmark & AppTest suite
```

---

## Reproducibility & Quickstart

### 1. Environment Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Launch the 5-View Bilingual Streamlit Dashboard (Zero API Key Needed)
```powershell
streamlit run app/main.py
```

### 3. Re-Run Release 1 & Release 2 Pipelines End-to-End
```powershell
# Release 1 (when raw inputs are present in data/raw/)
python src/audit/audit_raw_data.py
python src/etl/run_etl.py
python src/analytics/run_burden_analysis.py
python src/gis/compute_accessibility.py
python src/mart/run_mart_and_visuals.py

# Release 2 (synthetic reports, grounded KB & 35-case safety benchmark)
python src/medical_ai/generate_synthetic_reports.py
python src/medical_ai/build_knowledge_base.py
python src/medical_ai/run_safety_benchmark.py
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
- **Full Reports:** See [Executive Research Summary](reports/phase1_research_summary.md), [Safety Benchmark Report](reports/safety_benchmark_report.md), [Cancer Burden Analysis](reports/cancer_burden_analysis.md), [Spatial Accessibility Analysis](reports/spatial_accessibility_analysis.md), [Oncology Centers Validation](reports/oncology_centers_validation.md), and [Power BI Handoff Guide](docs/power_bi_handoff.md).
