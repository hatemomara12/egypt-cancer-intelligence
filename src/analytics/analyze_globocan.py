"""Step 1 of Task 03: GLOBOCAN National Cancer Burden Analysis & Double-Counting Guard.

Reads strictly from `data/processed/` via DuckDB, separates national aggregate summary rows
from individual cancer sites (`is_aggregate_row`), reconciles site sums against declared
national aggregates, computes shares, rankings, and exploratory MIR with explicit `mir_flag`,
and exports `data/processed/analytics_globocan_site_metrics.parquet` (ZSTD).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

FACT_GLOBOCAN_PATH = PROCESSED_DIR / "fact_globocan_national.parquet"
DIM_CANCER_TYPE_PATH = PROCESSED_DIR / "dim_cancer_type.parquet"
DIM_DATA_SOURCE_PATH = PROCESSED_DIR / "dim_data_source.parquet"

OUT_SITE_METRICS_PATH = PROCESSED_DIR / "analytics_globocan_site_metrics.parquet"
OUT_BENCHMARKS_PATH = PROCESSED_DIR / "analytics_globocan_benchmarks.parquet"

MIR_METHODOLOGY_NOTE = (
    "Exploratory descriptive proxy (Mortality-to-Incidence Ratio = mortality / incidence); "
    "NOT direct patient survival or clinical treatment quality (AGENT_RULES.md Section 5)."
)


def _sql_path(p: Path) -> str:
    return p.as_posix().replace("'", "''")


def run() -> dict[str, Any]:
    for req in (FACT_GLOBOCAN_PATH, DIM_CANCER_TYPE_PATH, DIM_DATA_SOURCE_PATH):
        if not req.is_file():
            raise FileNotFoundError(f"FAIL LOUD: Required Task 02 input missing: {req}")

    con = duckdb.connect(database=":memory:")
    try:
        # Verify strict National geographic_level provenance
        geo_levels = [
            r[0]
            for r in con.execute(
                f"SELECT DISTINCT geographic_level FROM read_parquet('{_sql_path(FACT_GLOBOCAN_PATH)}')"
            ).fetchall()
        ]
        if geo_levels != ["National"]:
            raise ValueError(f"FAIL LOUD: Expected National-only GLOBOCAN data, found geographic_level={geo_levels}")

        # Check if non-Egypt regional/global benchmark rows exist (Rule 1: zero fabrication)
        non_egypt_rows = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{_sql_path(FACT_GLOBOCAN_PATH)}') WHERE country_iso3 <> 'EGY'"
        ).fetchone()[0]
        if non_egypt_rows == 0:
            if OUT_BENCHMARKS_PATH.exists():
                OUT_BENCHMARKS_PATH.unlink()
            benchmarks_status = "SKIPPED_NO_BENCHMARK_ROWS_IN_SOURCE"
            print(
                "[Task 03 / Step 1] No regional/global benchmark rows present in Egypt-only GLOBOCAN source "
                "-> skipped analytics_globocan_benchmarks.parquet cleanly (zero fabrication)."
            )
        else:
            benchmarks_status = "AVAILABLE"

        # Compute full analytical table with explicit aggregate guard, shares, MIR + mir_flag, and rankings
        note_sql = MIR_METHODOLOGY_NOTE.replace("'", "''")
        con.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE analytics_globocan_site_metrics AS
            WITH base AS (
                SELECT
                    f.country_code,
                    f.country_iso3,
                    f.country_name,
                    f.geographic_level,
                    f.year,
                    f.cancer_id,
                    c.cancer_code,
                    c.cancer_name_en,
                    c.icd10_code,
                    CAST(c.is_all_cancers_aggregate AS BOOLEAN) AS is_aggregate_row,
                    f.sex_code,
                    f.sex_label,
                    f.incidence_cases,
                    f.incidence_ui_low,
                    f.incidence_ui_high,
                    f.incidence_asr_world,
                    f.incidence_crude_rate,
                    f.incidence_cum_risk,
                    f.mortality_cases,
                    f.mortality_ui_low,
                    f.mortality_ui_high,
                    f.mortality_asr_world,
                    f.mortality_crude_rate,
                    f.mortality_cum_risk,
                    f.prev_1yr_cases,
                    f.prev_1yr_prop_per_100k,
                    f.prev_3yr_cases,
                    f.prev_3yr_prop_per_100k,
                    f.prev_5yr_cases,
                    f.prev_5yr_prop_per_100k,
                    f.source_id
                FROM read_parquet('{_sql_path(FACT_GLOBOCAN_PATH)}') f
                INNER JOIN read_parquet('{_sql_path(DIM_CANCER_TYPE_PATH)}') c
                  ON f.cancer_id = c.cancer_id
                WHERE f.country_iso3 = 'EGY'
            ),
            denominators AS (
                SELECT
                    year,
                    sex_code,
                    COALESCE(
                        MAX(CASE WHEN is_aggregate_row THEN incidence_cases END),
                        SUM(CASE WHEN NOT is_aggregate_row THEN incidence_cases ELSE 0 END)
                    ) AS denom_incidence_cases,
                    COALESCE(
                        MAX(CASE WHEN is_aggregate_row THEN mortality_cases END),
                        SUM(CASE WHEN NOT is_aggregate_row THEN mortality_cases ELSE 0 END)
                    ) AS denom_mortality_cases,
                    COALESCE(
                        MAX(CASE WHEN is_aggregate_row THEN prev_5yr_cases END),
                        SUM(CASE WHEN NOT is_aggregate_row THEN prev_5yr_cases ELSE 0 END)
                    ) AS denom_prev_5yr_cases
                FROM base
                GROUP BY year, sex_code
            ),
            enriched AS (
                SELECT
                    b.*,
                    CASE
                        WHEN d.denom_incidence_cases > 0 AND b.incidence_cases IS NOT NULL
                        THEN ROUND((CAST(b.incidence_cases AS DOUBLE) / CAST(d.denom_incidence_cases AS DOUBLE)) * 100.0, 2)
                        ELSE NULL
                    END AS incidence_share_pct,
                    CASE
                        WHEN d.denom_mortality_cases > 0 AND b.mortality_cases IS NOT NULL
                        THEN ROUND((CAST(b.mortality_cases AS DOUBLE) / CAST(d.denom_mortality_cases AS DOUBLE)) * 100.0, 2)
                        ELSE NULL
                    END AS mortality_share_pct,
                    CASE
                        WHEN d.denom_prev_5yr_cases > 0 AND b.prev_5yr_cases IS NOT NULL
                        THEN ROUND((CAST(b.prev_5yr_cases AS DOUBLE) / CAST(d.denom_prev_5yr_cases AS DOUBLE)) * 100.0, 2)
                        ELSE NULL
                    END AS prev_5yr_share_pct,
                    CASE
                        WHEN b.incidence_cases IS NULL OR b.incidence_cases <= 0 OR b.mortality_cases IS NULL
                        THEN NULL
                        ELSE ROUND(CAST(b.mortality_cases AS DOUBLE) / CAST(b.incidence_cases AS DOUBLE), 4)
                    END AS mir
                FROM base b
                INNER JOIN denominators d
                  ON b.year = d.year AND b.sex_code = d.sex_code
            ),
            ranked AS (
                SELECT
                    e.*,
                    CASE
                        WHEN e.incidence_cases IS NULL OR e.incidence_cases <= 0 THEN 'UNDEFINED_ZERO_INCIDENCE'
                        WHEN e.mir > 1.0 THEN 'EXCEEDS_ONE_REVIEW'
                        ELSE 'OK'
                    END AS mir_flag,
                    '{note_sql}' AS mir_methodology_note,
                    CASE
                        WHEN NOT e.is_aggregate_row AND e.incidence_cases IS NOT NULL
                        THEN RANK() OVER (
                            PARTITION BY e.sex_code, e.is_aggregate_row
                            ORDER BY e.incidence_cases DESC, e.cancer_code ASC
                        )
                        ELSE NULL
                    END AS rank_incidence,
                    CASE
                        WHEN NOT e.is_aggregate_row AND e.mortality_cases IS NOT NULL
                        THEN RANK() OVER (
                            PARTITION BY e.sex_code, e.is_aggregate_row
                            ORDER BY e.mortality_cases DESC, e.cancer_code ASC
                        )
                        ELSE NULL
                    END AS rank_mortality,
                    CASE
                        WHEN NOT e.is_aggregate_row AND e.prev_5yr_cases IS NOT NULL
                        THEN RANK() OVER (
                            PARTITION BY e.sex_code, e.is_aggregate_row
                            ORDER BY e.prev_5yr_cases DESC, e.cancer_code ASC
                        )
                        ELSE NULL
                    END AS rank_prev_5yr,
                    CASE
                        WHEN NOT e.is_aggregate_row AND e.mir IS NOT NULL
                        THEN RANK() OVER (
                            PARTITION BY e.sex_code, e.is_aggregate_row
                            ORDER BY e.mir DESC, e.mortality_cases DESC, e.cancer_code ASC
                        )
                        ELSE NULL
                    END AS rank_mir
                FROM enriched e
            )
            SELECT *
            FROM ranked
            ORDER BY sex_code, is_aggregate_row DESC, rank_incidence NULLS LAST, cancer_code;
            """
        )

        # Reconciliation: aggregate vs sum of individual sites per sex
        reconciliation_df = con.execute(
            """
            SELECT
                sex_code,
                sex_label,
                COUNT(*) FILTER (WHERE is_aggregate_row) AS aggregate_rows,
                COUNT(*) FILTER (WHERE NOT is_aggregate_row) AS site_rows,
                MAX(CASE WHEN is_aggregate_row THEN incidence_cases END) AS agg_incidence,
                SUM(CASE WHEN NOT is_aggregate_row THEN incidence_cases ELSE 0 END) AS sum_sites_incidence,
                MAX(CASE WHEN is_aggregate_row THEN incidence_cases END)
                  - SUM(CASE WHEN NOT is_aggregate_row THEN incidence_cases ELSE 0 END) AS residual_incidence,
                MAX(CASE WHEN is_aggregate_row THEN mortality_cases END) AS agg_mortality,
                SUM(CASE WHEN NOT is_aggregate_row THEN mortality_cases ELSE 0 END) AS sum_sites_mortality,
                MAX(CASE WHEN is_aggregate_row THEN mortality_cases END)
                  - SUM(CASE WHEN NOT is_aggregate_row THEN mortality_cases ELSE 0 END) AS residual_mortality,
                MAX(CASE WHEN is_aggregate_row THEN prev_5yr_cases END) AS agg_prev_5yr,
                SUM(CASE WHEN NOT is_aggregate_row THEN prev_5yr_cases ELSE 0 END) AS sum_sites_prev_5yr,
                MAX(CASE WHEN is_aggregate_row THEN prev_5yr_cases END)
                  - SUM(CASE WHEN NOT is_aggregate_row THEN prev_5yr_cases ELSE 0 END) AS residual_prev_5yr,
                ROUND(SUM(CASE WHEN NOT is_aggregate_row THEN incidence_share_pct ELSE 0 END), 2) AS sum_incidence_share_pct,
                ROUND(SUM(CASE WHEN NOT is_aggregate_row THEN mortality_share_pct ELSE 0 END), 2) AS sum_mortality_share_pct
            FROM analytics_globocan_site_metrics
            GROUP BY sex_code, sex_label
            ORDER BY sex_code;
            """
        ).df()

        mir_warnings_df = con.execute(
            """
            SELECT sex_label, cancer_id, cancer_name_en, icd10_code, incidence_cases, mortality_cases, mir, mir_flag
            FROM analytics_globocan_site_metrics
            WHERE mir_flag <> 'OK'
            ORDER BY sex_code, mir DESC;
            """
        ).df()

        row_count = int(con.execute("SELECT COUNT(*) FROM analytics_globocan_site_metrics").fetchone()[0])
        con.execute(
            f"COPY analytics_globocan_site_metrics TO '{_sql_path(OUT_SITE_METRICS_PATH)}' "
            "(FORMAT PARQUET, COMPRESSION 'ZSTD')"
        )
    finally:
        con.close()

    print(
        f"[Task 03 / Step 1] Wrote {OUT_SITE_METRICS_PATH.relative_to(PROJECT_ROOT).as_posix()} "
        f"({row_count} rows, ZSTD) | mir_flag warnings={len(mir_warnings_df)}"
    )
    return {
        "row_count": row_count,
        "benchmarks_status": benchmarks_status,
        "reconciliation": reconciliation_df.to_dict(orient="records"),
        "mir_warnings": mir_warnings_df.to_dict(orient="records"),
    }


if __name__ == "__main__":
    run()
