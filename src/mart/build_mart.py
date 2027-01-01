"""Step 2 of Task 05: Build BI & Dashboard Star Schema Mart (`data/mart/`).

Reads strictly from `data/processed/` via Python + DuckDB and exports ZSTD-compressed
Parquet tables ready for Power BI and Streamlit, plus `data/mart/mart_schema_manifest.json`.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import geopandas as gpd
import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MART_DIR = PROJECT_ROOT / "data" / "mart"

# Source processed paths
PROC_DIM_GOV = PROCESSED_DIR / "dim_governorate.parquet"
PROC_DIM_CANCER = PROCESSED_DIR / "dim_cancer_type.parquet"
PROC_DIM_SOURCE = PROCESSED_DIR / "dim_data_source.parquet"
PROC_ADMIN_UTM = PROCESSED_DIR / "egypt_governorates_utm36n.gpkg"
PROC_REG_COV = PROCESSED_DIR / "analytics_registry_coverage_27gov.parquet"
PROC_BURDEN = PROCESSED_DIR / "analytics_globocan_site_metrics.parquet"
PROC_SPATIAL = PROCESSED_DIR / "fact_spatial_accessibility.parquet"
PROC_ONCOLOGY = PROCESSED_DIR / "oncology_centers.parquet"

# Output mart paths
MART_DIM_GOV = MART_DIR / "dim_governorate.parquet"
MART_DIM_CANCER = MART_DIR / "dim_cancer_type.parquet"
MART_DIM_SOURCE = MART_DIR / "dim_data_source.parquet"
MART_FACT_BURDEN = MART_DIR / "fact_cancer_burden.parquet"
MART_FACT_SPATIAL = MART_DIR / "fact_spatial_access.parquet"
MART_FACT_ONCOLOGY = MART_DIR / "fact_oncology_centers.parquet"
MART_MANIFEST_JSON = MART_DIR / "mart_schema_manifest.json"


def _sql_path(p: Path) -> str:
    return p.as_posix().replace("'", "''")


def _check_pk_unique(con: duckdb.DuckDBPyConnection, path: Path, pk: str) -> tuple[int, int]:
    total, uniq = con.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT {pk}) FROM read_parquet('{_sql_path(path)}')"
    ).fetchone()
    if total != uniq:
        raise RuntimeError(f"FAIL LOUD: PK '{pk}' not unique in {path.name} (rows={total}, unique={uniq})")
    nulls = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{_sql_path(path)}') WHERE {pk} IS NULL"
    ).fetchone()[0]
    if nulls > 0:
        raise RuntimeError(f"FAIL LOUD: PK '{pk}' has {nulls} NULL(s) in {path.name}")
    return int(total), int(uniq)


def _check_fk(
    con: duckdb.DuckDBPyConnection,
    fact_path: Path,
    fact_col: str,
    dim_path: Path,
    dim_col: str,
) -> int:
    orphans = con.execute(
        f"""
        SELECT COUNT(*)
        FROM read_parquet('{_sql_path(fact_path)}') f
        LEFT JOIN read_parquet('{_sql_path(dim_path)}') d
          ON f.{fact_col} = d.{dim_col}
        WHERE f.{fact_col} IS NOT NULL AND d.{dim_col} IS NULL
        """
    ).fetchone()[0]
    if orphans > 0:
        raise RuntimeError(
            f"FAIL LOUD: FK violation {fact_path.name}.{fact_col} -> {dim_path.name}.{dim_col} ({orphans} orphan rows)"
        )
    return int(orphans)


def _parquet_meta(path: Path) -> dict[str, Any]:
    pf = pq.ParquetFile(path)
    codecs = sorted(
        {
            pf.metadata.row_group(rg).column(c).compression
            for rg in range(pf.num_row_groups)
            for c in range(pf.metadata.num_columns)
        }
    )
    return {
        "relative_path": path.relative_to(PROJECT_ROOT).as_posix(),
        "row_count": int(pf.metadata.num_rows),
        "column_count": int(pf.metadata.num_columns),
        "columns": pf.schema_arrow.names,
        "compression": codecs[0] if len(codecs) == 1 else ",".join(codecs),
        "size_kb": round(path.stat().st_size / 1024.0, 2),
    }


def run() -> dict[str, Any]:
    required_inputs = [
        PROC_DIM_GOV,
        PROC_DIM_CANCER,
        PROC_DIM_SOURCE,
        PROC_ADMIN_UTM,
        PROC_REG_COV,
        PROC_BURDEN,
        PROC_SPATIAL,
        PROC_ONCOLOGY,
    ]
    for p in required_inputs:
        if not p.is_file():
            raise FileNotFoundError(f"FAIL LOUD: Missing required processed input for mart build: {p}")

    MART_DIR.mkdir(parents=True, exist_ok=True)
    area_df = gpd.read_file(PROC_ADMIN_UTM)[["gov_pcode", "area_km2"]]

    con = duckdb.connect(database=":memory:")
    try:
        con.register("admin_areas", area_df)

        # 1. dim_governorate (27 rows, PK: gov_pcode)
        con.execute(
            f"""
            COPY (
                SELECT
                    g.gov_pcode,
                    g.governorate_en,
                    g.governorate_ar,
                    g.region_en,
                    a.area_km2,
                    r.registry_coverage_status,
                    r.is_in_5gov_registry_scope,
                    r.registry_analysis_mode,
                    r.registry_reported_cases,
                    r.registry_crude_incidence_rate,
                    r.registry_asr_world,
                    r.coverage_limitation_note,
                    g.source_id
                FROM read_parquet('{_sql_path(PROC_DIM_GOV)}') g
                INNER JOIN admin_areas a ON g.gov_pcode = a.gov_pcode
                INNER JOIN read_parquet('{_sql_path(PROC_REG_COV)}') r ON g.gov_pcode = r.gov_pcode
                ORDER BY g.gov_pcode
            ) TO '{_sql_path(MART_DIM_GOV)}' (FORMAT PARQUET, COMPRESSION 'ZSTD');
            """
        )

        # 2. dim_cancer_type (36 rows, PK: cancer_id, includes is_aggregate_row)
        con.execute(
            f"""
            COPY (
                SELECT
                    cancer_id,
                    cancer_code,
                    cancer_name_en,
                    icd10_code,
                    CAST(is_all_cancers_aggregate AS BOOLEAN) AS is_aggregate_row,
                    source_id
                FROM read_parquet('{_sql_path(PROC_DIM_CANCER)}')
                ORDER BY cancer_code
            ) TO '{_sql_path(MART_DIM_CANCER)}' (FORMAT PARQUET, COMPRESSION 'ZSTD');
            """
        )

        # 3. dim_data_source (4 rows, PK: source_id)
        con.execute(
            f"""
            COPY (
                SELECT
                    source_id,
                    source_name,
                    geographic_level,
                    year_or_period,
                    file_origin,
                    known_limitations,
                    ingested_at
                FROM read_parquet('{_sql_path(PROC_DIM_SOURCE)}')
                ORDER BY source_id
            ) TO '{_sql_path(MART_DIM_SOURCE)}' (FORMAT PARQUET, COMPRESSION 'ZSTD');
            """
        )

        # 4. fact_cancer_burden (99 rows, National GLOBOCAN 2024, FKs: cancer_id, source_id)
        con.execute(
            f"""
            COPY (
                SELECT
                    country_code,
                    country_iso3,
                    country_name,
                    geographic_level,
                    year,
                    cancer_id,
                    is_aggregate_row,
                    sex_code,
                    sex_label,
                    incidence_cases,
                    incidence_ui_low,
                    incidence_ui_high,
                    incidence_asr_world,
                    incidence_crude_rate,
                    incidence_cum_risk,
                    incidence_share_pct,
                    mortality_cases,
                    mortality_ui_low,
                    mortality_ui_high,
                    mortality_asr_world,
                    mortality_crude_rate,
                    mortality_cum_risk,
                    mortality_share_pct,
                    prev_1yr_cases,
                    prev_1yr_prop_per_100k,
                    prev_3yr_cases,
                    prev_3yr_prop_per_100k,
                    prev_5yr_cases,
                    prev_5yr_prop_per_100k,
                    prev_5yr_share_pct,
                    mir,
                    mir_flag,
                    mir_methodology_note,
                    rank_incidence,
                    rank_mortality,
                    rank_prev_5yr,
                    rank_mir,
                    source_id
                FROM read_parquet('{_sql_path(PROC_BURDEN)}')
                ORDER BY sex_code, is_aggregate_row DESC, rank_incidence NULLS LAST, cancer_id
            ) TO '{_sql_path(MART_FACT_BURDEN)}' (FORMAT PARQUET, COMPRESSION 'ZSTD');
            """
        )

        # 5. fact_oncology_centers (28 verified active facilities, PK: facility_id, FKs: gov_pcode, source_id)
        con.execute(
            f"""
            COPY (
                SELECT
                    facility_id,
                    name_ar,
                    name_en,
                    affiliation,
                    patient_scope,
                    gov_pcode,
                    city_or_district,
                    latitude,
                    longitude,
                    x_utm36n,
                    y_utm36n,
                    coord_precision,
                    has_radiotherapy,
                    operational_status,
                    polygon_gov_pcode,
                    border_generalization_warning,
                    distance_to_declared_gov_m,
                    source_url,
                    verified_date,
                    notes,
                    source_id
                FROM read_parquet('{_sql_path(PROC_ONCOLOGY)}')
                WHERE operational_status = 'Active'
                ORDER BY facility_id
            ) TO '{_sql_path(MART_FACT_ONCOLOGY)}' (FORMAT PARQUET, COMPRESSION 'ZSTD');
            """
        )

        # 6. fact_spatial_access (27 governorates, FKs: gov_pcode, source_id, dominant_nearest_facility_id)
        con.execute(
            f"""
            COPY (
                SELECT
                    gov_pcode,
                    worldpop_2025_pop,
                    centers_total_count,
                    centers_general_count,
                    pop_weighted_mean_dist_km,
                    pop_weighted_median_dist_km,
                    pop_weighted_p90_dist_km,
                    pct_pop_within_30km,
                    pct_pop_over_30km,
                    pct_pop_over_60km,
                    pct_pop_over_100km,
                    pop_over_60km,
                    pop_over_100km,
                    dominant_nearest_facility_id,
                    dominant_nearest_facility_gov_pcode,
                    dominant_facility_pop_share_pct,
                    is_cross_governorate_dominant,
                    pop_weighted_mean_dist_public_ngo_km,
                    pop_weighted_mean_dist_breast_km,
                    methodology_note,
                    source_id
                FROM read_parquet('{_sql_path(PROC_SPATIAL)}')
                ORDER BY gov_pcode
            ) TO '{_sql_path(MART_FACT_SPATIAL)}' (FORMAT PARQUET, COMPRESSION 'ZSTD');
            """
        )

        # Verify strict PK uniqueness & One-to-Many FK integrity across entire Star Schema
        _check_pk_unique(con, MART_DIM_GOV, "gov_pcode")
        _check_pk_unique(con, MART_DIM_CANCER, "cancer_id")
        _check_pk_unique(con, MART_DIM_SOURCE, "source_id")
        _check_pk_unique(con, MART_FACT_ONCOLOGY, "facility_id")
        _check_pk_unique(con, MART_FACT_SPATIAL, "gov_pcode")

        relationships = [
            ("dim_governorate", "source_id", "dim_data_source", "source_id", MART_DIM_GOV, MART_DIM_SOURCE, "Many-to-One"),
            ("dim_cancer_type", "source_id", "dim_data_source", "source_id", MART_DIM_CANCER, MART_DIM_SOURCE, "Many-to-One"),
            ("fact_cancer_burden", "cancer_id", "dim_cancer_type", "cancer_id", MART_FACT_BURDEN, MART_DIM_CANCER, "Many-to-One"),
            ("fact_cancer_burden", "source_id", "dim_data_source", "source_id", MART_FACT_BURDEN, MART_DIM_SOURCE, "Many-to-One"),
            ("fact_oncology_centers", "gov_pcode", "dim_governorate", "gov_pcode", MART_FACT_ONCOLOGY, MART_DIM_GOV, "Many-to-One"),
            ("fact_oncology_centers", "source_id", "dim_data_source", "source_id", MART_FACT_ONCOLOGY, MART_DIM_SOURCE, "Many-to-One"),
            ("fact_spatial_access", "gov_pcode", "dim_governorate", "gov_pcode", MART_FACT_SPATIAL, MART_DIM_GOV, "One-to-One"),
            ("fact_spatial_access", "source_id", "dim_data_source", "source_id", MART_FACT_SPATIAL, MART_DIM_SOURCE, "Many-to-One"),
            (
                "fact_spatial_access",
                "dominant_nearest_facility_id",
                "fact_oncology_centers",
                "facility_id",
                MART_FACT_SPATIAL,
                MART_FACT_ONCOLOGY,
                "Many-to-One",
            ),
        ]
        rel_manifest = []
        for f_tbl, f_col, d_tbl, d_col, f_path, d_path, card in relationships:
            orphans = _check_fk(con, f_path, f_col, d_path, d_col)
            rel_manifest.append(
                {
                    "from_table": f_tbl,
                    "from_column": f_col,
                    "to_table": d_tbl,
                    "to_column": d_col,
                    "cardinality": card,
                    "orphan_rows": orphans,
                    "status": "VALID",
                }
            )
    finally:
        con.close()

    tables_manifest = {
        "dim_governorate": {**_parquet_meta(MART_DIM_GOV), "table_type": "dimension", "primary_key": "gov_pcode", "foreign_keys": ["source_id"]},
        "dim_cancer_type": {**_parquet_meta(MART_DIM_CANCER), "table_type": "dimension", "primary_key": "cancer_id", "foreign_keys": ["source_id"]},
        "dim_data_source": {**_parquet_meta(MART_DIM_SOURCE), "table_type": "dimension", "primary_key": "source_id", "foreign_keys": []},
        "fact_cancer_burden": {
            **_parquet_meta(MART_FACT_BURDEN),
            "table_type": "fact",
            "primary_key": ["year", "cancer_id", "sex_code"],
            "foreign_keys": ["cancer_id", "source_id"],
            "geographic_grain": "National (Egypt only — never join to dim_governorate)",
        },
        "fact_spatial_access": {
            **_parquet_meta(MART_FACT_SPATIAL),
            "table_type": "fact",
            "primary_key": "gov_pcode",
            "foreign_keys": ["gov_pcode", "source_id", "dominant_nearest_facility_id"],
            "geographic_grain": "Governorate (Admin 1 — 27 Governorates)",
        },
        "fact_oncology_centers": {
            **_parquet_meta(MART_FACT_ONCOLOGY),
            "table_type": "fact",
            "primary_key": "facility_id",
            "foreign_keys": ["gov_pcode", "source_id"],
            "geographic_grain": "Facility (Point Coordinates)",
        },
    }

    manifest = {
        "schema_name": "egypt_cancer_intelligence_release1_mart",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "compression_standard": "ZSTD",
        "strict_source_separation_note": (
            "fact_cancer_burden is strictly National-level (IARC GLOBOCAN 2024) and has NO gov_pcode join key; "
            "dim_governorate.registry_coverage_status tracks 5-gov NCR scope with strictly NULL metrics for uncovered governorates."
        ),
        "tables": tables_manifest,
        "relationships": rel_manifest,
    }
    MART_MANIFEST_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Task 05 / Mart] Built 6 Star Schema ZSTD Parquet tables & {MART_MANIFEST_JSON.relative_to(PROJECT_ROOT).as_posix()} (0 orphan FKs)")
    return manifest


if __name__ == "__main__":
    run()
