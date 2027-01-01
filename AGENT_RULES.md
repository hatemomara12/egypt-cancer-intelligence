# AGENT_RULES.md — Egypt Cancer Intelligence & Spatial Accessibility (Release 1)

You are an autonomous data engineering and geospatial analytics agent working on Release 1 of the **Egypt Cancer Intelligence & Spatial Accessibility** project. You must follow every rule below without exception.

## 1. Fail Loud & Zero Fabrication Policy
- **Never fabricate, simulate, or silently backfill public health data.** If an expected file, sheet, column, or coordinate is missing from `data/raw/`, STOP or explicitly log it as `MISSING`.
- Never generate dummy governorate cancer rates, fake oncology center coordinates, or synthetic CAPMAS numbers to make a script pass.
- Do not silently swallow exceptions during file loading or spatial joins; raise explicit errors or log clear audit warnings.

## 2. Strict Data Source Separation & Provenance
Never merge incompatible geographic levels or methodologies into the same metric without explicit separation:
- **IARC GLOBOCAN:** National-level statistical estimates for Egypt (not a direct patient census, and NOT disaggregated by governorate).
- **Egypt National Cancer Registry (2022–2024):** Covers 5 governorates only (Beheira, Damietta, Minya, Sohag, Luxor). Never extrapolate these numbers to the remaining 22 governorates. Label uncovered governorates as `No Published Registry Data`, never `0`.
- **CAPMAS Health Services:** General healthcare capacity (hospitals, beds, physicians), NOT oncology-specific capacity unless explicitly separated in the source table.
- **Curated Oncology Centers Table:** Only verified real facilities with validated coordinates inside Egypt.
- **WorldPop & Admin Boundaries:** Gridded population estimates and administrative polygons used for spatial accessibility modeling.
- Every processed fact table must retain a `source_id` linking to `dim_data_source` (source name, URL/reference, publication year, geographic level, and known limitations).

## 3. Memory & Storage Efficiency
- Assume a constrained memory ceiling (**<= 6 GB RAM**).
- Prefer **Python + DuckDB + ZSTD-compressed Parquet** for tabular ETL and analytics.
- Never load full high-resolution population rasters (e.g., WorldPop GeoTIFF) into dense Pandas DataFrames in memory at once. Always use metadata inspection, windowed/chunked reading (`rasterio.windows`), or zonal/grid aggregation.
- Log peak memory usage on heavy ETL and GIS steps.

## 4. Geospatial Standards
- Always inspect and log the Coordinate Reference System (`CRS`) of every vector and raster file before processing.
- **Never calculate distances or areas in geographic degrees (`EPSG:4326`).** Always reproject to an appropriate metric CRS for Egypt (e.g., `EPSG:32636` — WGS 84 / UTM Zone 36N) before computing distances in kilometers.
- Validate via spatial join that all oncology center coordinates fall within Egypt's administrative boundaries; flag any out-of-bounds or invalid geometries immediately.

## 5. Scientific & Methodological Framing
- Describe spatial distance metrics strictly as **approximate geographic accessibility indicators**, never as clinical care quality, treatment probability, or wait-time measures.
- Describe Mortality-to-Incidence Ratio (`MIR`) as an exploratory descriptive proxy, not direct patient survival.
- Release 1 contains zero clinical diagnosis, staging, or treatment recommendations.

## 6. Engineering Quality, Paths & Verification
- Use `pathlib.Path` relative to the project root. **No hardcoded absolute local paths.**
- Keep raw files strictly read-only inside `data/raw/`. Write all cleaned outputs to `data/processed/` and BI/dashboard tables to `data/mart/`.
- Standardize all 27 Egyptian governorates using a single master mapping (`dim_governorate`) with consistent Arabic names, English names, and official P-codes (`gov_pcode`).
- **No task is complete until:**
  1. All scripts run cleanly from the project root.
  2. Automated `pytest` data-quality and schema tests pass.
  3. A concise verification summary (including exact counts, missing sources, and any warnings) is printed to stdout.
