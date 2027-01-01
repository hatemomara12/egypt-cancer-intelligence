"""Automated data quality, geospatial, and referential integrity tests for Task 02 ETL."""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import geopandas as gpd
import pandas as pd
import pyarrow.parquet as pq
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.etl import run_etl  # noqa: E402
from src.etl.clean_oncology_centers import (  # noqa: E402
    ALLOWED_CATEGORIES,
    BORDER_TOLERANCE_M,
    CRITICAL_NON_NULL_COLS,
    EGYPT_LAT_MAX,
    EGYPT_LAT_MIN,
    EGYPT_LON_MAX,
    EGYPT_LON_MIN,
    ISSUES_CSV_PATH,
    NEAR_DUP_THRESHOLD_M,
    OUT_ONCOLOGY_PARQUET,
    VALIDATION_MD_PATH,
)
from src.etl.clean_tabular_sources import (  # noqa: E402
    DIM_CANCER_TYPE_PATH,
    FACT_CAPMAS_PATH,
    FACT_GLOBOCAN_PATH,
    FACT_NCR_5GOV_PATH,
    NCR_ALLOWED_5GOV_PCODES,
)
from src.etl.build_dimensions import DIM_DATA_SOURCE_PATH, DIM_GOVERNORATE_PATH  # noqa: E402
from src.etl.clean_admin_boundaries import OUT_UTM36N_GPKG, OUT_WGS84_GPKG  # noqa: E402
from src.etl.normalize_geo import map_governorate_to_pcode  # noqa: E402

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def _snapshot_raw_dir() -> dict[str, tuple[int, int]]:
    return {
        p.relative_to(PROJECT_ROOT).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
        for p in sorted(RAW_DIR.rglob("*"))
        if p.is_file()
    }


def test_governorate_normalizer_handles_variants_and_fails_loud() -> None:
    assert map_governorate_to_pcode("القاهرة") == "EG-C"
    assert map_governorate_to_pcode("محافظة القاهره") == "EG-C"
    assert map_governorate_to_pcode("Assiut") == "EG-AST"
    assert map_governorate_to_pcode("Asyut Governorate") == "EG-AST"
    assert map_governorate_to_pcode("Menoufia") == "EG-MNF"
    assert map_governorate_to_pcode("Monufia Governorate") == "EG-MNF"
    assert map_governorate_to_pcode("Kafr El Sheikh") == "EG-KFS"
    assert map_governorate_to_pcode("Kafr el-Sheikh Governorate") == "EG-KFS"
    assert map_governorate_to_pcode("Kalyoubia") == "EG-KB"
    assert map_governorate_to_pcode("Minya Governate") == "EG-MN"
    assert map_governorate_to_pcode("Luxor Governate") == "EG-LX"
    assert map_governorate_to_pcode("Al Sharqia Governorate") == "EG-SHR"
    assert map_governorate_to_pcode("بنى سويف") == "EG-BNS"

    with pytest.raises(ValueError):
        map_governorate_to_pcode("Atlantis Governorate")
    with pytest.raises(ValueError):
        map_governorate_to_pcode("")


def test_dim_governorate_exact_27_unique() -> None:
    assert DIM_GOVERNORATE_PATH.is_file()
    df = pd.read_parquet(DIM_GOVERNORATE_PATH)
    assert len(df) == 27
    assert df["gov_pcode"].nunique() == 27
    assert df["governorate_en"].nunique() == 27
    assert df["governorate_ar"].nunique() == 27
    assert df[["gov_pcode", "governorate_en", "governorate_ar", "region_en", "source_id"]].isna().sum().sum() == 0
    assert set(df["region_en"].unique()) == {"Greater Cairo", "Delta", "Canal", "Upper Egypt", "Frontier"}


def test_admin_boundaries_geopackages_crs_validity_and_key_match() -> None:
    assert OUT_WGS84_GPKG.is_file()
    assert OUT_UTM36N_GPKG.is_file()

    dim_gov = pd.read_parquet(DIM_GOVERNORATE_PATH)
    expected_keys = set(dim_gov["gov_pcode"].tolist())

    g_wgs = gpd.read_file(OUT_WGS84_GPKG)
    g_utm = gpd.read_file(OUT_UTM36N_GPKG)

    assert g_wgs.crs.to_epsg() == 4326
    assert g_utm.crs.to_epsg() == 32636
    assert len(g_wgs) == 27
    assert len(g_utm) == 27
    assert int((~g_wgs.geometry.is_valid).sum()) == 0
    assert int((~g_utm.geometry.is_valid).sum()) == 0
    assert set(g_wgs["gov_pcode"].tolist()) == expected_keys
    assert set(g_utm["gov_pcode"].tolist()) == expected_keys
    assert (g_utm["area_km2"] > 0).all()
    # Egypt total area is roughly ~1,000,000 km2 (within 950k - 1.05M km2)
    assert 900_000.0 <= float(g_utm["area_km2"].sum()) <= 1_100_000.0


def test_oncology_centers_passes_all_five_spatial_and_schema_checks() -> None:
    assert OUT_ONCOLOGY_PARQUET.is_file()
    assert VALIDATION_MD_PATH.is_file() and VALIDATION_MD_PATH.stat().st_size > 0

    df = pd.read_parquet(OUT_ONCOLOGY_PARQUET)
    assert len(df) == 28
    assert df["facility_id"].nunique() == len(df)

    # Check 5: critical non-nulls & categorical domains
    for col in CRITICAL_NON_NULL_COLS:
        assert df[col].isna().sum() == 0, f"Nulls found in critical column {col}"
    for col, allowed in ALLOWED_CATEGORIES.items():
        assert set(df[col].unique()).issubset(allowed), f"Invalid values in {col}"

    # Check 1: Egypt bounding box
    assert df["latitude"].between(EGYPT_LAT_MIN, EGYPT_LAT_MAX).all()
    assert df["longitude"].between(EGYPT_LON_MIN, EGYPT_LON_MAX).all()

    # Check 2: Within-Egypt polygon check (every row matched a polygon_gov_pcode)
    assert df["polygon_gov_pcode"].isna().sum() == 0

    # Check 3: Zero true mismatches (> 1.5 km); any warning within <= 1.5 km & logged
    mismatches = df.loc[df["gov_pcode"] != df["polygon_gov_pcode"]]
    assert (mismatches["distance_to_declared_gov_m"] <= BORDER_TOLERANCE_M).all()
    assert mismatches["border_generalization_warning"].all()
    if len(mismatches) > 0:
        assert ISSUES_CSV_PATH.is_file()
        issues_df = pd.read_csv(ISSUES_CSV_PATH)
        assert (issues_df["severity"] == "HARD_ERROR").sum() == 0

    # Check 4: Pairwise distance >= 50 m in EPSG:32636
    assert df["x_utm36n"].notna().all() and df["y_utm36n"].notna().all()
    coords = list(zip(df["x_utm36n"], df["y_utm36n"]))
    for i in range(len(coords)):
        for j in range(i + 1, len(coords)):
            dist = ((coords[i][0] - coords[j][0]) ** 2 + (coords[i][1] - coords[j][1]) ** 2) ** 0.5
            assert dist >= NEAR_DUP_THRESHOLD_M, f"Near-duplicate found: {dist:.1f} m"


def test_referential_integrity_zero_orphan_foreign_keys() -> None:
    con = duckdb.connect(database=":memory:")
    try:
        # 1. source_id integrity across all processed tables
        source_tables = [
            ("dim_governorate", DIM_GOVERNORATE_PATH),
            ("oncology_centers", OUT_ONCOLOGY_PARQUET),
            ("dim_cancer_type", DIM_CANCER_TYPE_PATH),
            ("fact_globocan_national", FACT_GLOBOCAN_PATH),
        ]
        for name, path in source_tables:
            orphans = con.execute(
                f"""
                SELECT COUNT(*) FROM read_parquet('{path.as_posix()}') t
                LEFT JOIN read_parquet('{DIM_DATA_SOURCE_PATH.as_posix()}') s
                  ON t.source_id = s.source_id
                WHERE s.source_id IS NULL
                """
            ).fetchone()[0]
            assert orphans == 0, f"{name} has {orphans} orphan source_id row(s)"

        # 2. gov_pcode integrity in oncology_centers
        gov_orphans = con.execute(
            f"""
            SELECT COUNT(*) FROM read_parquet('{OUT_ONCOLOGY_PARQUET.as_posix()}') o
            LEFT JOIN read_parquet('{DIM_GOVERNORATE_PATH.as_posix()}') g
              ON o.gov_pcode = g.gov_pcode
            WHERE g.gov_pcode IS NULL
            """
        ).fetchone()[0]
        assert gov_orphans == 0, f"oncology_centers has {gov_orphans} orphan gov_pcode row(s)"

        # 3. cancer_id integrity in fact_globocan_national
        cancer_orphans = con.execute(
            f"""
            SELECT COUNT(*) FROM read_parquet('{FACT_GLOBOCAN_PATH.as_posix()}') f
            LEFT JOIN read_parquet('{DIM_CANCER_TYPE_PATH.as_posix()}') c
              ON f.cancer_id = c.cancer_id
            WHERE c.cancer_id IS NULL
            """
        ).fetchone()[0]
        assert cancer_orphans == 0, f"fact_globocan_national has {cancer_orphans} orphan cancer_id row(s)"
    finally:
        con.close()


def test_strict_source_separation_and_zstd_compression() -> None:
    # GLOBOCAN must be National-only with zero governorate columns
    df_glob = pd.read_parquet(FACT_GLOBOCAN_PATH)
    assert set(df_glob["geographic_level"].unique()) == {"National"}
    forbidden_gov_cols = {"gov_pcode", "governorate_en", "governorate_ar"}
    assert forbidden_gov_cols.isdisjoint(set(df_glob.columns))

    # Verify official GLOBOCAN 2024 Egypt Both-Sexes All-Cancers totals match raw CSVs exactly
    all_both = df_glob.loc[(df_glob["cancer_id"] == "CAN_040") & (df_glob["sex_code"] == 0)]
    assert len(all_both) == 1
    assert int(all_both["incidence_cases"].iloc[0]) == 135938
    assert int(all_both["mortality_cases"].iloc[0]) == 80244
    assert int(all_both["prev_5yr_cases"].iloc[0]) == 315593

    # Optional MISSING buckets must not have fabricated placeholder Parquet files
    capmas_raw = [p for p in (RAW_DIR / "capmas").rglob("*") if p.is_file()]
    if not capmas_raw:
        assert not FACT_CAPMAS_PATH.exists(), "CAPMAS placeholder Parquet fabricated while raw bucket is MISSING"

    ncr_raw = [p for p in (RAW_DIR / "national_registry").rglob("*") if p.is_file()]
    if not ncr_raw:
        assert not FACT_NCR_5GOV_PATH.exists(), "NCR placeholder Parquet fabricated while raw bucket is MISSING"
    elif FACT_NCR_5GOV_PATH.exists():
        df_ncr = pd.read_parquet(FACT_NCR_5GOV_PATH)
        assert set(df_ncr["gov_pcode"].unique()).issubset(NCR_ALLOWED_5GOV_PCODES)

    # Verify ZSTD compression on every processed Parquet file
    parquet_files = sorted(PROCESSED_DIR.glob("*.parquet"))
    assert len(parquet_files) >= 5
    for pf_path in parquet_files:
        pf = pq.ParquetFile(pf_path)
        for rg in range(pf.num_row_groups):
            for c in range(pf.metadata.num_columns):
                codec = pf.metadata.row_group(rg).column(c).compression
                assert codec == "ZSTD", f"{pf_path.name} column {c} uses {codec}, expected ZSTD"


def test_raw_directory_strictly_read_only_during_etl() -> None:
    before = _snapshot_raw_dir()
    run_etl.run_pipeline()
    after = _snapshot_raw_dir()
    assert before == after, f"ETL modified data/raw/! Before={before}, After={after}"
