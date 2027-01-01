"""Automated verification tests for Task 05: Star Schema Mart & Publication-Ready Visuals."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd
from PIL import Image
import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

MART_DIR = PROJECT_ROOT / "data" / "mart"
FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

EXPECTED_MART_TABLES = {
    "dim_governorate.parquet": 27,
    "dim_cancer_type.parquet": 36,
    "dim_data_source.parquet": 4,
    "fact_cancer_burden.parquet": 99,
    "fact_spatial_access.parquet": 27,
    "fact_oncology_centers.parquet": 28,
}

EXPECTED_PNG_FIGURES = [
    "01_globocan_top10_incidence_mortality.png",
    "02_globocan_sex_and_mir.png",
    "03_spatial_access_distance_by_gov.png",
    "04_spatial_access_headcount_over60km.png",
    "05_registry_coverage_map.png",
    "06_egypt_oncology_access_choropleth.png",
]


def test_all_six_mart_parquet_files_exist_zstd_and_exact_row_counts() -> None:
    manifest_path = MART_DIR / "mart_schema_manifest.json"
    assert manifest_path.is_file() and manifest_path.stat().st_size > 0
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(manifest["tables"]) == 6

    for fname, expected_rows in EXPECTED_MART_TABLES.items():
        fp = MART_DIR / fname
        assert fp.is_file(), f"Missing mart table: {fp}"
        pf = pq.ParquetFile(fp)
        assert pf.metadata.num_rows == expected_rows, f"{fname}: expected {expected_rows} rows, got {pf.metadata.num_rows}"
        for rg in range(pf.num_row_groups):
            for c in range(pf.metadata.num_columns):
                codec = pf.metadata.row_group(rg).column(c).compression
                assert codec == "ZSTD", f"{fname} col {c} uses {codec}, expected ZSTD"


def test_mart_one_to_many_pk_and_zero_orphan_foreign_keys() -> None:
    con = duckdb.connect(database=":memory:")
    try:
        # 100% unique non-null PKs in all dimension & entity tables
        pk_checks = [
            ("dim_governorate.parquet", "gov_pcode"),
            ("dim_cancer_type.parquet", "cancer_id"),
            ("dim_data_source.parquet", "source_id"),
            ("fact_oncology_centers.parquet", "facility_id"),
            ("fact_spatial_access.parquet", "gov_pcode"),
        ]
        for fname, pk in pk_checks:
            fp = (MART_DIR / fname).as_posix()
            total, uniq, nulls = con.execute(
                f"SELECT COUNT(*), COUNT(DISTINCT {pk}), COUNT(*) FILTER (WHERE {pk} IS NULL) FROM read_parquet('{fp}')"
            ).fetchone()
            assert total == uniq and nulls == 0, f"PK failure in {fname}.{pk}: total={total}, uniq={uniq}, nulls={nulls}"

        # Zero orphan foreign keys across all fact -> dim relationships
        fk_checks = [
            ("dim_governorate.parquet", "source_id", "dim_data_source.parquet", "source_id"),
            ("dim_cancer_type.parquet", "source_id", "dim_data_source.parquet", "source_id"),
            ("fact_cancer_burden.parquet", "cancer_id", "dim_cancer_type.parquet", "cancer_id"),
            ("fact_cancer_burden.parquet", "source_id", "dim_data_source.parquet", "source_id"),
            ("fact_oncology_centers.parquet", "gov_pcode", "dim_governorate.parquet", "gov_pcode"),
            ("fact_oncology_centers.parquet", "source_id", "dim_data_source.parquet", "source_id"),
            ("fact_spatial_access.parquet", "gov_pcode", "dim_governorate.parquet", "gov_pcode"),
            ("fact_spatial_access.parquet", "source_id", "dim_data_source.parquet", "source_id"),
            ("fact_spatial_access.parquet", "dominant_nearest_facility_id", "fact_oncology_centers.parquet", "facility_id"),
        ]
        for f_name, f_col, d_name, d_col in fk_checks:
            fp = (MART_DIR / f_name).as_posix()
            dp = (MART_DIR / d_name).as_posix()
            orphans = con.execute(
                f"""
                SELECT COUNT(*) FROM read_parquet('{fp}') f
                LEFT JOIN read_parquet('{dp}') d ON f.{f_col} = d.{d_col}
                WHERE f.{f_col} IS NOT NULL AND d.{d_col} IS NULL
                """
            ).fetchone()[0]
            assert orphans == 0, f"Orphan FK: {f_name}.{f_col} -> {d_name}.{d_col} ({orphans})"
    finally:
        con.close()

    # Strict source separation & NULL uncovered registry check inside mart
    dim_gov = pd.read_parquet(MART_DIR / "dim_governorate.parquet")
    uncovered = dim_gov.loc[dim_gov["registry_coverage_status"] == "No_Published_Registry_Data"]
    assert len(uncovered) == 22
    assert uncovered["registry_reported_cases"].isna().all()

    burden = pd.read_parquet(MART_DIR / "fact_cancer_burden.parquet")
    assert set(burden["geographic_level"].unique()) == {"National"}
    assert "gov_pcode" not in burden.columns


def test_all_six_png_charts_exist_valid_and_300_dpi() -> None:
    for fname in EXPECTED_PNG_FIGURES:
        fp = FIGURES_DIR / fname
        assert fp.is_file(), f"Missing PNG chart: {fp}"
        assert fp.stat().st_size > 20_000, f"PNG chart suspiciously small ({fp.stat().st_size} B): {fname}"
        with Image.open(fp) as img:
            assert img.format == "PNG", f"Expected PNG format for {fname}, got {img.format}"
            w, h = img.size
            assert w >= 1800 and h >= 1400, f"{fname} dimensions too small for 300 DPI publication figure: {w}x{h}"
            dpi = img.info.get("dpi")
            assert dpi is not None and round(dpi[0]) >= 299 and round(dpi[1]) >= 299, f"{fname} DPI={dpi}, expected 300"


def test_interactive_html_map_exists_and_has_toggleable_layers() -> None:
    html_path = FIGURES_DIR / "egypt_oncology_access_interactive.html"
    assert html_path.is_file() and html_path.stat().st_size > 50_000
    text = html_path.read_text(encoding="utf-8")
    assert "General/Adult Centers (25)" in text
    assert "Women_Breast Centers (2)" in text
    assert "Pediatric Center (1)" in text
    assert "approximate geographic accessibility" in text
