"""Step 2 of Task 03: 5-Governorate Egypt National Cancer Registry Context (`COVERAGE_ONLY` mode).

Strict Rule 2 Provenance & Zero Fabrication:
  - Covers 5 governorates only (Beheira, Damietta, Minya, Sohag, Luxor) -> `Published_5Gov_Registry`.
  - Remaining 22 governorates -> `No_Published_Registry_Data` with strictly `NULL` (NEVER `0`)
    for all registry metric columns.
  - When `fact_national_registry_5gov.parquet` is absent (`MISSING` in Task 02), runs in
    `COVERAGE_ONLY` mode and exports `data/processed/analytics_registry_coverage_27gov.parquet`
    (ZSTD) without fabricating any numeric registry rates or counts.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

DIM_GOVERNORATE_PATH = PROCESSED_DIR / "dim_governorate.parquet"
DIM_DATA_SOURCE_PATH = PROCESSED_DIR / "dim_data_source.parquet"
FACT_NCR_5GOV_PATH = PROCESSED_DIR / "fact_national_registry_5gov.parquet"

OUT_REGISTRY_COVERAGE_PATH = PROCESSED_DIR / "analytics_registry_coverage_27gov.parquet"

PUBLISHED_5GOV_PCODES = ("EG-BH", "EG-DT", "EG-MN", "EG-SHG", "EG-LX")


def _sql_path(p: Path) -> str:
    return p.as_posix().replace("'", "''")


def run() -> dict[str, Any]:
    if not DIM_GOVERNORATE_PATH.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing dim_governorate.parquet: {DIM_GOVERNORATE_PATH}")

    has_structured_ncr = FACT_NCR_5GOV_PATH.is_file()
    mode = "FULL_5GOV_AND_COVERAGE" if has_structured_ncr else "COVERAGE_ONLY"

    if not has_structured_ncr:
        print(
            "[Task 03 / Step 2] fact_national_registry_5gov.parquet is absent (MISSING in raw data) "
            "-> running in COVERAGE_ONLY mode (zero fabricated registry counts; NULL metrics for uncovered governorates)."
        )

    pcode_sql_list = ", ".join(f"'{p}'" for p in PUBLISHED_5GOV_PCODES)
    con = duckdb.connect(database=":memory:")
    try:
        con.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE analytics_registry_coverage_27gov AS
            SELECT
                g.gov_pcode,
                g.governorate_en,
                g.governorate_ar,
                g.region_en,
                CASE
                    WHEN g.gov_pcode IN ({pcode_sql_list}) THEN 'Published_5Gov_Registry'
                    ELSE 'No_Published_Registry_Data'
                END AS registry_coverage_status,
                (g.gov_pcode IN ({pcode_sql_list})) AS is_in_5gov_registry_scope,
                '{mode}' AS registry_analysis_mode,
                FALSE AS has_structured_registry_table,
                '2022-2024 (Published Scope)' AS registry_reference_period,
                CAST(NULL AS BIGINT) AS registry_reported_cases,
                CAST(NULL AS DOUBLE) AS registry_crude_incidence_rate,
                CAST(NULL AS DOUBLE) AS registry_asr_world,
                CASE
                    WHEN g.gov_pcode IN ({pcode_sql_list}) THEN
                        'Within published 5-governorate Egypt National Cancer Registry scope (2022-2024); '
                        'structured tabular export not yet ingested (COVERAGE_ONLY mode — metrics kept NULL).'
                    ELSE
                        'No Published Registry Data — NOT covered by the 5-governorate National Cancer Registry; '
                        'never extrapolate or substitute 0 (AGENT_RULES.md Section 2).'
                END AS coverage_limitation_note,
                g.source_id
            FROM read_parquet('{_sql_path(DIM_GOVERNORATE_PATH)}') g
            ORDER BY g.gov_pcode;
            """
        )

        # Verify exact 27-governorate invariant (5 covered + 22 uncovered, 0 non-null metrics in COVERAGE_ONLY)
        counts = con.execute(
            """
            SELECT
                COUNT(*) AS total_rows,
                COUNT(*) FILTER (WHERE registry_coverage_status = 'Published_5Gov_Registry') AS covered_5,
                COUNT(*) FILTER (WHERE registry_coverage_status = 'No_Published_Registry_Data') AS uncovered_22,
                COUNT(*) FILTER (
                    WHERE registry_coverage_status = 'No_Published_Registry_Data'
                      AND (
                          registry_reported_cases IS NOT NULL
                          OR registry_crude_incidence_rate IS NOT NULL
                          OR registry_asr_world IS NOT NULL
                      )
                ) AS bad_uncovered_non_null
            FROM analytics_registry_coverage_27gov
            """
        ).fetchone()

        total_rows, covered_5, uncovered_22, bad_non_null = counts
        if total_rows != 27 or covered_5 != 5 or uncovered_22 != 22 or bad_non_null != 0:
            raise RuntimeError(
                f"FAIL LOUD: Registry coverage invariant failed: total={total_rows}, "
                f"covered={covered_5}, uncovered={uncovered_22}, bad_non_null={bad_non_null}"
            )

        con.execute(
            f"COPY analytics_registry_coverage_27gov TO '{_sql_path(OUT_REGISTRY_COVERAGE_PATH)}' "
            "(FORMAT PARQUET, COMPRESSION 'ZSTD')"
        )
    finally:
        con.close()

    print(
        f"[Task 03 / Step 2] Wrote {OUT_REGISTRY_COVERAGE_PATH.relative_to(PROJECT_ROOT).as_posix()} "
        f"(27 rows: 5 Published_5Gov_Registry, 22 No_Published_Registry_Data, ZSTD)"
    )
    return {
        "mode": mode,
        "total_governorates": int(total_rows),
        "covered_governorates": int(covered_5),
        "uncovered_governorates": int(uncovered_22),
    }


if __name__ == "__main__":
    run()
