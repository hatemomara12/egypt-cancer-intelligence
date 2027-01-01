"""Automated geospatial, mathematical, and provenance tests for Task 04: Spatial Accessibility."""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import geopandas as gpd
import pandas as pd
import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.gis.compute_accessibility import (  # noqa: E402
    DIM_DATA_SOURCE_PARQUET,
    DIM_GOVERNORATE_PARQUET,
    ONCOLOGY_PARQUET,
    OUT_FACT_ACCESS_PARQUET,
    OUT_MAP_GEOJSON,
    OUT_NATIONAL_ACCESS_PARQUET,
    OUT_REPORT_MD,
    SOURCE_ID_WORLDPOP,
)

RAW_DIR = PROJECT_ROOT / "data" / "raw"


def test_fact_spatial_accessibility_27_governorates_and_bounds() -> None:
    assert OUT_FACT_ACCESS_PARQUET.is_file()
    df = pd.read_parquet(OUT_FACT_ACCESS_PARQUET)
    dim_gov = pd.read_parquet(DIM_GOVERNORATE_PARQUET)

    assert len(df) == 27
    assert df["gov_pcode"].nunique() == 27
    assert set(df["gov_pcode"].tolist()) == set(dim_gov["gov_pcode"].tolist())

    # Positive WorldPop 2025 population and realistic straight-line distances in Egypt
    assert (df["worldpop_2025_pop"] > 0).all()
    assert (df["pop_weighted_mean_dist_km"] >= 0).all()
    assert (df["pop_weighted_mean_dist_km"] <= 600.0).all()
    assert (df["pop_weighted_median_dist_km"] >= 0).all()
    assert (df["pop_weighted_p90_dist_km"] >= df["pop_weighted_median_dist_km"]).all()

    # Percentage bounds & strict monotonicity: within_30 + over_30 == 100%, over_30 >= over_60 >= over_100
    for col in ("pct_pop_within_30km", "pct_pop_over_30km", "pct_pop_over_60km", "pct_pop_over_100km"):
        assert df[col].between(0.0, 100.0).all(), f"Out-of-range percentage in {col}"

    sum_30 = df["pct_pop_within_30km"] + df["pct_pop_over_30km"]
    assert ((sum_30 - 100.0).abs() <= 0.05).all(), f"within_30 + over_30 != 100%: {sum_30.describe()}"
    assert (df["pct_pop_over_30km"] >= df["pct_pop_over_60km"] - 0.02).all()
    assert (df["pct_pop_over_60km"] >= df["pct_pop_over_100km"] - 0.02).all()
    assert (df["pop_over_60km"] >= df["pop_over_100km"] - 1.0).all()

    # Cohort subset monotonicity: breast_care (superset) <= general_adult <= public_ngo_general (subset)
    assert (df["pop_weighted_mean_dist_breast_km"] <= df["pop_weighted_mean_dist_km"] + 0.02).all()
    assert (df["pop_weighted_mean_dist_km"] <= df["pop_weighted_mean_dist_public_ngo_km"] + 0.02).all()


def test_facility_counts_and_national_reconciliation() -> None:
    assert OUT_NATIONAL_ACCESS_PARQUET.is_file()
    gov_df = pd.read_parquet(OUT_FACT_ACCESS_PARQUET)
    nat_df = pd.read_parquet(OUT_NATIONAL_ACCESS_PARQUET)
    onc_df = pd.read_parquet(ONCOLOGY_PARQUET)

    assert len(nat_df) == 1
    nat = nat_df.iloc[0]

    # Active facility counts reconcile exactly with oncology_centers.parquet
    active = onc_df.loc[onc_df["operational_status"] == "Active"]
    general = active.loc[active["patient_scope"].isin(["All", "Adults"])]
    assert int(gov_df["centers_total_count"].sum()) == len(active)
    assert int(gov_df["centers_general_count"].sum()) == len(general)
    assert int(nat["active_centers_total"]) == len(active)
    assert int(nat["active_centers_general_adult"]) == len(general)

    # Governorate assigned populations sum to national assigned population
    assert abs(float(gov_df["worldpop_2025_pop"].sum()) - float(nat["worldpop_2025_assigned_pop"])) <= 50.0
    # Egypt 2025 WorldPop population sanity range (95M - 135M)
    assert 95_000_000 <= float(nat["worldpop_2025_assigned_pop"]) <= 135_000_000
    # >= 99% of populated WorldPop cells assigned within polygons or <= 2.5 km coastal snap
    assert float(nat["direct_assigned_pop_pct"]) + float(nat["coastal_snapped_pop_pct"]) >= 99.0

    # Dominant nearest facility IDs must all belong to active general_adult cohort
    assert set(gov_df["dominant_nearest_facility_id"].unique()).issubset(set(general["facility_id"].unique()))


def test_provenance_foreign_keys_and_zstd_compression() -> None:
    con = duckdb.connect(database=":memory:")
    try:
        for tbl_path in (OUT_FACT_ACCESS_PARQUET, OUT_NATIONAL_ACCESS_PARQUET):
            orphans = con.execute(
                f"""
                SELECT COUNT(*) FROM read_parquet('{tbl_path.as_posix()}') t
                LEFT JOIN read_parquet('{DIM_DATA_SOURCE_PARQUET.as_posix()}') s
                  ON t.source_id = s.source_id
                WHERE s.source_id IS NULL
                """
            ).fetchone()[0]
            assert orphans == 0, f"Orphan source_id in {tbl_path.name}"

        gov_orphans = con.execute(
            f"""
            SELECT COUNT(*) FROM read_parquet('{OUT_FACT_ACCESS_PARQUET.as_posix()}') f
            LEFT JOIN read_parquet('{DIM_GOVERNORATE_PARQUET.as_posix()}') g
              ON f.gov_pcode = g.gov_pcode
            WHERE g.gov_pcode IS NULL
            """
        ).fetchone()[0]
        assert gov_orphans == 0
    finally:
        con.close()

    dim_src = pd.read_parquet(DIM_DATA_SOURCE_PARQUET)
    assert SOURCE_ID_WORLDPOP in set(dim_src["source_id"].tolist())

    for pf_path in (OUT_FACT_ACCESS_PARQUET, OUT_NATIONAL_ACCESS_PARQUET, DIM_DATA_SOURCE_PARQUET):
        pf = pq.ParquetFile(pf_path)
        for rg in range(pf.num_row_groups):
            for c in range(pf.metadata.num_columns):
                assert pf.metadata.row_group(rg).column(c).compression == "ZSTD"


def test_interactive_map_geojson_and_narrative_report() -> None:
    assert OUT_MAP_GEOJSON.is_file() and OUT_MAP_GEOJSON.stat().st_size > 0
    gdf = gpd.read_file(OUT_MAP_GEOJSON)
    assert gdf.crs.to_epsg() == 4326
    assert len(gdf) == 27
    assert int((~gdf.geometry.is_valid).sum()) == 0
    for col in ("gov_pcode", "governorate_en", "worldpop_2025_pop", "pop_weighted_mean_dist_km", "pct_pop_over_60km"):
        assert col in gdf.columns

    assert OUT_REPORT_MD.is_file() and OUT_REPORT_MD.stat().st_size > 0
    md = OUT_REPORT_MD.read_text(encoding="utf-8")
    nat = pd.read_parquet(OUT_NATIONAL_ACCESS_PARQUET).iloc[0]
    assert f"{nat['pop_weighted_mean_dist_km']:.2f} km" in md
    assert "Straight-line (Euclidean)" in md
    assert "NOT road travel time" in md
    assert "EPSG:32636" in md
