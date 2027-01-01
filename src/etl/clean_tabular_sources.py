"""Step 4 of Task 02: Clean Tabular Epidemiological & Health Capacity Sources via DuckDB.

Strict Rule 2 Data Source Separation:
  - GLOBOCAN (AVAILABLE): National-level Egypt statistical estimates ONLY (NEVER disaggregated to governorates).
    Exports:
      * data/processed/dim_cancer_type.parquet (ZSTD)
      * data/processed/fact_globocan_national.parquet (ZSTD)
  - CAPMAS (Optional): Only processed if structured raw tables exist in `data/raw/capmas/`.
    Cleanly skipped if MISSING (zero fabricated placeholder tables).
  - National Cancer Registry (Optional): Only processed if structured raw tables exist in `data/raw/national_registry/`.
    Restricted strictly to the 5 published governorates (Beheira, Damietta, Minya, Sohag, Luxor);
    cleanly skipped if MISSING (zero fabricated placeholder tables).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.etl.build_dimensions import (
    SOURCE_ID_CAPMAS,
    SOURCE_ID_GLOBOCAN,
    SOURCE_ID_NCR,
    write_parquet_zstd_duckdb,
)
from src.etl.normalize_geo import map_governorate_to_pcode

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_GLOBOCAN_DIR = PROJECT_ROOT / "data" / "raw" / "globocan"
RAW_CAPMAS_DIR = PROJECT_ROOT / "data" / "raw" / "capmas"
RAW_NCR_DIR = PROJECT_ROOT / "data" / "raw" / "national_registry"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

DIM_CANCER_TYPE_PATH = PROCESSED_DIR / "dim_cancer_type.parquet"
FACT_GLOBOCAN_PATH = PROCESSED_DIR / "fact_globocan_national.parquet"
FACT_CAPMAS_PATH = PROCESSED_DIR / "fact_capmas_health_capacity.parquet"
FACT_NCR_5GOV_PATH = PROCESSED_DIR / "fact_national_registry_5gov.parquet"

NCR_ALLOWED_5GOV_PCODES = {"EG-BH", "EG-DT", "EG-MN", "EG-SHG", "EG-LX"}
TABULAR_EXTS = {".csv", ".xlsx", ".xls", ".parquet"}


def _sql_escape(path: Path) -> str:
    return path.as_posix().replace("'", "''")


def clean_globocan() -> dict[str, Any]:
    inc_files = sorted(RAW_GLOBOCAN_DIR.glob("dataset-inc-*-egypt.csv"))
    mort_files = sorted(RAW_GLOBOCAN_DIR.glob("dataset-mort-*-egypt.csv"))
    prev_files = sorted(RAW_GLOBOCAN_DIR.glob("dataset-prevalence-*-egypt.csv"))

    if not inc_files or not mort_files:
        raise FileNotFoundError(
            f"FAIL LOUD: Required GLOBOCAN incidence/mortality CSV files missing in {RAW_GLOBOCAN_DIR}"
        )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(database=":memory:")
    try:
        inc_list = ", ".join(f"'{_sql_escape(p)}'" for p in inc_files)
        mort_list = ", ".join(f"'{_sql_escape(p)}'" for p in mort_files)
        prev_list = ", ".join(f"'{_sql_escape(p)}'" for p in prev_files)

        con.execute(
            f"""
            CREATE OR REPLACE TEMP VIEW raw_inc AS
            SELECT
                CAST("Cancer code" AS INTEGER) AS cancer_code,
                TRIM(CAST("ICD Code" AS VARCHAR)) AS icd10_code,
                CAST("Country" AS INTEGER) AS country_code,
                TRIM(CAST("Label" AS VARCHAR)) AS cancer_name_en,
                CAST("Sex" AS INTEGER) AS sex_code,
                CAST("Number" AS BIGINT) AS incidence_cases,
                TRY_CAST(NULLIF(TRIM(CAST("95% UI low" AS VARCHAR)), '-') AS BIGINT) AS incidence_ui_low,
                TRY_CAST(NULLIF(TRIM(CAST("95% UI high" AS VARCHAR)), '-') AS BIGINT) AS incidence_ui_high,
                TRY_CAST("ASR (World)" AS DOUBLE) AS incidence_asr_world,
                TRY_CAST("Crude rate" AS DOUBLE) AS incidence_crude_rate,
                TRY_CAST("Cumulative risk" AS DOUBLE) AS incidence_cum_risk
            FROM read_csv_auto([{inc_list}], header=true, all_varchar=true);
            """
        )

        con.execute(
            f"""
            CREATE OR REPLACE TEMP VIEW raw_mort AS
            SELECT
                CAST("Cancer code" AS INTEGER) AS cancer_code,
                TRIM(CAST("ICD Code" AS VARCHAR)) AS icd10_code,
                CAST("Country" AS INTEGER) AS country_code,
                TRIM(CAST("Label" AS VARCHAR)) AS cancer_name_en,
                CAST("Sex" AS INTEGER) AS sex_code,
                CAST("Number" AS BIGINT) AS mortality_cases,
                TRY_CAST(NULLIF(TRIM(CAST("95% UI low" AS VARCHAR)), '-') AS BIGINT) AS mortality_ui_low,
                TRY_CAST(NULLIF(TRIM(CAST("95% UI high" AS VARCHAR)), '-') AS BIGINT) AS mortality_ui_high,
                TRY_CAST("ASR (World)" AS DOUBLE) AS mortality_asr_world,
                TRY_CAST("Crude rate" AS DOUBLE) AS mortality_crude_rate,
                TRY_CAST("Cumulative risk" AS DOUBLE) AS mortality_cum_risk
            FROM read_csv_auto([{mort_list}], header=true, all_varchar=true);
            """
        )

        if prev_files:
            con.execute(
                f"""
                CREATE OR REPLACE TEMP VIEW raw_prev AS
                SELECT
                    CAST("Cancer code" AS INTEGER) AS cancer_code,
                    TRIM(CAST("ICD code" AS VARCHAR)) AS icd10_code,
                    CAST("Country" AS INTEGER) AS country_code,
                    TRIM(CAST("Label" AS VARCHAR)) AS cancer_name_en,
                    CAST("Sex" AS INTEGER) AS sex_code,
                    TRY_CAST("1-year" AS BIGINT) AS prev_1yr_cases,
                    TRY_CAST("*Prop. (1-year)" AS DOUBLE) AS prev_1yr_prop_per_100k,
                    TRY_CAST("3-year" AS BIGINT) AS prev_3yr_cases,
                    TRY_CAST("*Prop. (3-year)" AS DOUBLE) AS prev_3yr_prop_per_100k,
                    TRY_CAST("5-year" AS BIGINT) AS prev_5yr_cases,
                    TRY_CAST("*Prop. (5-year)" AS DOUBLE) AS prev_5yr_prop_per_100k
                FROM read_csv_auto([{prev_list}], header=true, all_varchar=true);
                """
            )
        else:
            con.execute(
                """
                CREATE OR REPLACE TEMP VIEW raw_prev AS
                SELECT
                    CAST(NULL AS INTEGER) AS cancer_code,
                    CAST(NULL AS VARCHAR) AS icd10_code,
                    CAST(NULL AS INTEGER) AS country_code,
                    CAST(NULL AS VARCHAR) AS cancer_name_en,
                    CAST(NULL AS INTEGER) AS sex_code,
                    CAST(NULL AS BIGINT) AS prev_1yr_cases,
                    CAST(NULL AS DOUBLE) AS prev_1yr_prop_per_100k,
                    CAST(NULL AS BIGINT) AS prev_3yr_cases,
                    CAST(NULL AS DOUBLE) AS prev_3yr_prop_per_100k,
                    CAST(NULL AS BIGINT) AS prev_5yr_cases,
                    CAST(NULL AS DOUBLE) AS prev_5yr_prop_per_100k
                WHERE 1=0;
                """
            )

        # Build dim_cancer_type (unique per Cancer code)
        con.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE dim_cancer_type AS
            WITH unioned AS (
                SELECT cancer_code, cancer_name_en, icd10_code FROM raw_inc
                UNION
                SELECT cancer_code, cancer_name_en, icd10_code FROM raw_mort
                UNION
                SELECT cancer_code, cancer_name_en, icd10_code FROM raw_prev
            )
            SELECT
                'CAN_' || LPAD(CAST(cancer_code AS VARCHAR), 3, '0') AS cancer_id,
                cancer_code,
                MIN(cancer_name_en) AS cancer_name_en,
                MIN(icd10_code) AS icd10_code,
                (cancer_code IN (39, 40) OR LOWER(MIN(cancer_name_en)) LIKE 'all cancers%') AS is_all_cancers_aggregate,
                '{SOURCE_ID_GLOBOCAN}' AS source_id
            FROM unioned
            GROUP BY cancer_code
            ORDER BY cancer_code;
            """
        )

        # Build fact_globocan_national (strictly National-level Egypt estimates, ZERO governorate disaggregation)
        con.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE fact_globocan_national AS
            WITH keys AS (
                SELECT DISTINCT country_code, cancer_code, sex_code FROM raw_inc
                UNION
                SELECT DISTINCT country_code, cancer_code, sex_code FROM raw_mort
                UNION
                SELECT DISTINCT country_code, cancer_code, sex_code FROM raw_prev
            )
            SELECT
                k.country_code,
                'EGY' AS country_iso3,
                'Egypt' AS country_name,
                'National' AS geographic_level,
                2024 AS year,
                'CAN_' || LPAD(CAST(k.cancer_code AS VARCHAR), 3, '0') AS cancer_id,
                k.sex_code,
                CASE k.sex_code
                    WHEN 0 THEN 'Both sexes'
                    WHEN 1 THEN 'Males'
                    WHEN 2 THEN 'Females'
                    ELSE 'Unknown'
                END AS sex_label,
                i.incidence_cases,
                i.incidence_ui_low,
                i.incidence_ui_high,
                i.incidence_asr_world,
                i.incidence_crude_rate,
                i.incidence_cum_risk,
                m.mortality_cases,
                m.mortality_ui_low,
                m.mortality_ui_high,
                m.mortality_asr_world,
                m.mortality_crude_rate,
                m.mortality_cum_risk,
                CASE
                    WHEN i.incidence_cases IS NOT NULL AND i.incidence_cases > 0 AND m.mortality_cases IS NOT NULL
                    THEN ROUND(CAST(m.mortality_cases AS DOUBLE) / CAST(i.incidence_cases AS DOUBLE), 4)
                    ELSE NULL
                END AS mir_exploratory,
                p.prev_1yr_cases,
                p.prev_1yr_prop_per_100k,
                p.prev_3yr_cases,
                p.prev_3yr_prop_per_100k,
                p.prev_5yr_cases,
                p.prev_5yr_prop_per_100k,
                '{SOURCE_ID_GLOBOCAN}' AS source_id
            FROM keys k
            LEFT JOIN raw_inc i
              ON k.country_code = i.country_code AND k.cancer_code = i.cancer_code AND k.sex_code = i.sex_code
            LEFT JOIN raw_mort m
              ON k.country_code = m.country_code AND k.cancer_code = m.cancer_code AND k.sex_code = m.sex_code
            LEFT JOIN raw_prev p
              ON k.country_code = p.country_code AND k.cancer_code = p.cancer_code AND k.sex_code = p.sex_code
            ORDER BY k.sex_code, k.cancer_code;
            """
        )

        # Sanity-check Egypt country code == 818 across all rows
        bad_countries = con.execute("SELECT COUNT(*) FROM fact_globocan_national WHERE country_code <> 818").fetchone()[0]
        if bad_countries > 0:
            raise ValueError(f"FAIL LOUD: Found {bad_countries} non-Egypt rows in GLOBOCAN tables!")

        dim_count = con.execute("SELECT COUNT(*) FROM dim_cancer_type").fetchone()[0]
        fact_count = con.execute("SELECT COUNT(*) FROM fact_globocan_national").fetchone()[0]

        con.execute(
            f"COPY dim_cancer_type TO '{_sql_escape(DIM_CANCER_TYPE_PATH)}' (FORMAT PARQUET, COMPRESSION 'ZSTD')"
        )
        con.execute(
            f"COPY fact_globocan_national TO '{_sql_escape(FACT_GLOBOCAN_PATH)}' (FORMAT PARQUET, COMPRESSION 'ZSTD')"
        )
    finally:
        con.close()

    print(
        f"[Step 4] GLOBOCAN cleaned via DuckDB -> {DIM_CANCER_TYPE_PATH.relative_to(PROJECT_ROOT).as_posix()} "
        f"({dim_count} cancer sites) & {FACT_GLOBOCAN_PATH.relative_to(PROJECT_ROOT).as_posix()} ({fact_count} rows, National only)"
    )
    return {"dim_cancer_type_rows": int(dim_count), "fact_globocan_national_rows": int(fact_count)}


def clean_optional_capmas() -> dict[str, Any]:
    files = sorted(
        p for p in RAW_CAPMAS_DIR.rglob("*") if p.is_file() and p.suffix.lower() in TABULAR_EXTS
    ) if RAW_CAPMAS_DIR.is_dir() else []

    if not files:
        if FACT_CAPMAS_PATH.exists():
            FACT_CAPMAS_PATH.unlink()
        print("[Step 4] CAPMAS bucket is MISSING (0 tabular files in data/raw/capmas/) -> SKIPPED cleanly (no placeholder created).")
        return {"status": "SKIPPED_MISSING", "rows": 0}

    frames: list[pd.DataFrame] = []
    for fp in files:
        df = pd.read_csv(fp, encoding="utf-8-sig") if fp.suffix.lower() == ".csv" else (
            pd.read_parquet(fp) if fp.suffix.lower() == ".parquet" else pd.read_excel(fp)
        )
        gov_col = next((c for c in df.columns if "gov" in str(c).lower() or "محافظ" in str(c)), None)
        if gov_col is None:
            raise KeyError(f"FAIL LOUD: CAPMAS file {fp.name} missing recognizable governorate column.")
        df["gov_pcode"] = df[gov_col].apply(map_governorate_to_pcode)
        df["capacity_type"] = "General_Healthcare"
        df["source_id"] = SOURCE_ID_CAPMAS
        frames.append(df)

    combined = pd.concat(frames, ignore_index=True)
    write_parquet_zstd_duckdb(combined, FACT_CAPMAS_PATH)
    print(f"[Step 4] CAPMAS cleaned -> {FACT_CAPMAS_PATH.relative_to(PROJECT_ROOT).as_posix()} ({len(combined)} rows)")
    return {"status": "AVAILABLE", "rows": len(combined)}


def clean_optional_national_registry() -> dict[str, Any]:
    files = sorted(
        p for p in RAW_NCR_DIR.rglob("*") if p.is_file() and p.suffix.lower() in TABULAR_EXTS
    ) if RAW_NCR_DIR.is_dir() else []

    if not files:
        if FACT_NCR_5GOV_PATH.exists():
            FACT_NCR_5GOV_PATH.unlink()
        print(
            "[Step 4] National Cancer Registry bucket is MISSING (0 tabular files in data/raw/national_registry/) "
            "-> SKIPPED cleanly (no placeholder created; remaining 22 governorates never zero-filled)."
        )
        return {"status": "SKIPPED_MISSING", "rows": 0}

    frames: list[pd.DataFrame] = []
    for fp in files:
        df = pd.read_csv(fp, encoding="utf-8-sig") if fp.suffix.lower() == ".csv" else (
            pd.read_parquet(fp) if fp.suffix.lower() == ".parquet" else pd.read_excel(fp)
        )
        gov_col = next((c for c in df.columns if "gov" in str(c).lower() or "محافظ" in str(c)), None)
        if gov_col is None:
            raise KeyError(f"FAIL LOUD: National Registry file {fp.name} missing governorate column.")
        df["gov_pcode"] = df[gov_col].apply(map_governorate_to_pcode)
        outside_5 = sorted(set(df["gov_pcode"].unique()) - NCR_ALLOWED_5GOV_PCODES)
        if outside_5:
            raise ValueError(
                f"FAIL LOUD: National Registry file {fp.name} contains governorates outside the 5 published "
                f"registry governorates: {outside_5}"
            )
        df["source_id"] = SOURCE_ID_NCR
        frames.append(df)

    combined = pd.concat(frames, ignore_index=True)
    write_parquet_zstd_duckdb(combined, FACT_NCR_5GOV_PATH)
    print(f"[Step 4] National Registry 5-gov cleaned -> {FACT_NCR_5GOV_PATH.relative_to(PROJECT_ROOT).as_posix()} ({len(combined)} rows)")
    return {"status": "AVAILABLE", "rows": len(combined)}


def run() -> dict[str, Any]:
    globocan_res = clean_globocan()
    capmas_res = clean_optional_capmas()
    ncr_res = clean_optional_national_registry()
    return {
        "globocan": globocan_res,
        "capmas": capmas_res,
        "national_registry": ncr_res,
    }


if __name__ == "__main__":
    run()
