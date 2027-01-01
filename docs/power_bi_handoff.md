# Power BI Desktop Handoff Guide — Egypt Cancer Intelligence (Release 1)

This guide explains how to connect **Power BI Desktop** directly to the ZSTD-compressed Star Schema Parquet mart in `data/mart/`, configure the exact model relationships, and add starter DAX measures that preserve Release 1's strict methodological guardrails (zero double-counting, national vs. governorate separation, and safe `DIVIDE` handling).

---

## 1. Loading the 6 Star Schema Parquet Tables

Power BI Desktop natively reads ZSTD-compressed Parquet files via **Get Data -> Parquet** (or **Get Data -> Folder** pointed at `data/mart/`).

Load all **6** tables from `data/mart/`:

| Table Name | File Path | Table Type | Rows | Primary Key | Geographic Grain |
| :--- | :--- | :--- | ---: | :--- | :--- |
| `dim_governorate` | `data/mart/dim_governorate.parquet` | Dimension | 27 | `gov_pcode` | Governorate (Admin 1) |
| `dim_cancer_type` | `data/mart/dim_cancer_type.parquet` | Dimension | 36 | `cancer_id` | Cancer Site / Aggregate |
| `dim_data_source` | `data/mart/dim_data_source.parquet` | Dimension | 4 | `source_id` | Source Provenance |
| `fact_cancer_burden` | `data/mart/fact_cancer_burden.parquet` | Fact | 99 | `(year, cancer_id, sex_code)` | **National (Egypt Only)** |
| `fact_spatial_access` | `data/mart/fact_spatial_access.parquet` | Fact | 27 | `gov_pcode` | Governorate (Admin 1) |
| `fact_oncology_centers` | `data/mart/fact_oncology_centers.parquet` | Fact | 28 | `facility_id` | Facility Point |

> **Strict Separation Rule:** `fact_cancer_burden` intentionally has **no** `gov_pcode` column. Never create a synthetic relationship between `fact_cancer_burden` and `dim_governorate`.

---

## 2. Model Relationships (Verified Against `mart_schema_manifest.json`)

All **9** foreign-key links below have been programmatically verified with **`0` orphan rows**. Because `dim_data_source` and `dim_governorate` participate in multiple paths, configure the primary analytical joins as **Active** and secondary provenance/cross-reference joins as **Inactive** (invoked via `USERELATIONSHIP` when needed) to avoid Power BI ambiguous-path errors:

| # | From Table & Column | To Table & Column | Cardinality | Recommended Power BI Status |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `fact_cancer_burden[cancer_id]` | `dim_cancer_type[cancer_id]` | Many-to-One (`*:1`) | **Active** (Single direction) |
| 2 | `fact_oncology_centers[gov_pcode]` | `dim_governorate[gov_pcode]` | Many-to-One (`*:1`) | **Active** (Single direction) |
| 3 | `fact_spatial_access[gov_pcode]` | `dim_governorate[gov_pcode]` | One-to-One (`1:1`) | **Active** (Single direction from `dim_governorate`) |
| 4 | `fact_cancer_burden[source_id]` | `dim_data_source[source_id]` | Many-to-One (`*:1`) | **Active** (Single direction) |
| 5 | `fact_spatial_access[source_id]` | `dim_data_source[source_id]` | Many-to-One (`*:1`) | Inactive *(use `USERELATIONSHIP` for source slicer)* |
| 6 | `fact_oncology_centers[source_id]` | `dim_data_source[source_id]` | Many-to-One (`*:1`) | Inactive *(use `USERELATIONSHIP` for source slicer)* |
| 7 | `dim_governorate[source_id]` | `dim_data_source[source_id]` | Many-to-One (`*:1`) | Inactive *(metadata lineage)* |
| 8 | `dim_cancer_type[source_id]` | `dim_data_source[source_id]` | Many-to-One (`*:1`) | Inactive *(metadata lineage)* |
| 9 | `fact_spatial_access[dominant_nearest_facility_id]` | `fact_oncology_centers[facility_id]` | Many-to-One (`*:1`) | Inactive *(use `USERELATIONSHIP` for cross-gov reliance)* |

---

## 3. Starter DAX Measures (Double-Counting Safe)

Create a dedicated `_Measures` table in Power BI Desktop and add the following verified DAX measures:

```dax
// 1. Total Incidence (Individual Sites Only — prevents double-counting CAN_040 aggregate row)
Total Incidence =
CALCULATE(
    SUM(fact_cancer_burden[incidence_cases]),
    fact_cancer_burden[is_aggregate_row] = FALSE()
)

// 2. Total Mortality (Individual Sites Only — prevents double-counting CAN_040 aggregate row)
Total Mortality =
CALCULATE(
    SUM(fact_cancer_burden[mortality_cases]),
    fact_cancer_burden[is_aggregate_row] = FALSE()
)

// 3. 5-Year Prevalence (Individual Sites Only)
Total 5-Year Prevalence =
CALCULATE(
    SUM(fact_cancer_burden[prev_5yr_cases]),
    fact_cancer_burden[is_aggregate_row] = FALSE()
)

// 4. Exploratory MIR (Safe DIVIDE; descriptive proxy ONLY, NOT patient survival)
Exploratory MIR =
DIVIDE(
    [Total Mortality],
    [Total Incidence],
    BLANK()
)

// 5. Population-Weighted Mean Distance (km) — dynamically aggregates across regions or all 27 governorates
Pop-Weighted Mean Distance (km) =
DIVIDE(
    SUMX(
        fact_spatial_access,
        fact_spatial_access[worldpop_2025_pop] * fact_spatial_access[pop_weighted_mean_dist_km]
    ),
    SUM(fact_spatial_access[worldpop_2025_pop]),
    BLANK()
)

// 6. % Population Living > 60 km from Nearest General Oncology Center
Pct Population > 60 km =
DIVIDE(
    SUM(fact_spatial_access[pop_over_60km]),
    SUM(fact_spatial_access[worldpop_2025_pop]),
    BLANK()
)
```

---

## 4. Recommended Report Pages & Visual Formatting
- **Corporate Palette:** Deep Navy `#1E3A5F`, Teal `#0D9488`, Coral Alert `#DC2626`, Amber `#D97706`, Neutral Gray `#CBD5E1` (strictly reserved for `No_Published_Registry_Data` — never label uncovered governorates as `0`).
- **Slicer Guardrail:** Always place a single-select `fact_cancer_burden[sex_label]` slicer (default: `Both sexes`) on the National Burden page so Male + Female + Both sexes rows are never summed together.
- **Map Layer:** Load `data/processed/egypt_spatial_access_map.geojson` into Power BI's **Shape Map** (convert to TopoJSON if using legacy Shape Map) or **Azure Map** visual joined on `gov_pcode`, and overlay `fact_oncology_centers[latitude]` / `[longitude]` as reference points.
