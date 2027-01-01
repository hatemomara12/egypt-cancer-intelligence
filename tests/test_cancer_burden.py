"""Automated verification tests for Task 03: National Cancer Burden & 5-Governorate Context Analysis."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analytics.analyze_globocan import (  # noqa: E402
    DIM_DATA_SOURCE_PATH,
    OUT_BENCHMARKS_PATH,
    OUT_SITE_METRICS_PATH,
)
from src.analytics.analyze_registry_context import (  # noqa: E402
    DIM_GOVERNORATE_PATH,
    OUT_REGISTRY_COVERAGE_PATH,
    PUBLISHED_5GOV_PCODES,
)
from src.analytics.run_burden_analysis import REPORT_MD_PATH  # noqa: E402


def test_aggregates_excluded_from_rankings_and_shares_do_not_double_count() -> None:
    assert OUT_SITE_METRICS_PATH.is_file()
    df = pd.read_parquet(OUT_SITE_METRICS_PATH)
    assert "is_aggregate_row" in df.columns

    agg = df.loc[df["is_aggregate_row"]]
    sites = df.loc[~df["is_aggregate_row"]]
    assert len(agg) == 3  # Both sexes, Males, Females
    assert len(sites) > 0

    # Aggregate rows must NEVER appear in rankings
    for rank_col in ("rank_incidence", "rank_mortality", "rank_prev_5yr", "rank_mir"):
        assert agg[rank_col].isna().all(), f"Aggregate row received non-null rank in {rank_col}"

    # Site-level share sums per sex must not double-count aggregates (<= 100.5%)
    for sex_code, grp in sites.groupby("sex_code"):
        inc_sum = float(grp["incidence_share_pct"].sum())
        mort_sum = float(grp["mortality_share_pct"].sum())
        assert 99.0 <= inc_sum <= 100.5, f"sex={sex_code} incidence_share_pct sum={inc_sum}"
        assert 99.0 <= mort_sum <= 100.5, f"sex={sex_code} mortality_share_pct sum={mort_sum}"


def test_reconciliation_site_sums_match_national_aggregates() -> None:
    df = pd.read_parquet(OUT_SITE_METRICS_PATH)
    for sex_code, grp in df.groupby("sex_code"):
        agg = grp.loc[grp["is_aggregate_row"]]
        sites = grp.loc[~grp["is_aggregate_row"]]
        assert len(agg) == 1
        for col in ("incidence_cases", "mortality_cases", "prev_5yr_cases"):
            agg_val = int(agg[col].iloc[0])
            site_sum = int(sites[col].sum())
            residual_pct = abs(agg_val - site_sum) / agg_val * 100.0 if agg_val > 0 else 0.0
            assert residual_pct <= 1.0, f"sex={sex_code} {col}: agg={agg_val} vs sites={site_sum}"

    # Cross-sex check: Males + Females == Both sexes for aggregate totals
    agg_all = df.loc[df["is_aggregate_row"]].set_index("sex_code")
    for col in ("incidence_cases", "mortality_cases", "prev_5yr_cases"):
        assert int(agg_all.loc[1, col]) + int(agg_all.loc[2, col]) == int(agg_all.loc[0, col])


def test_mir_validity_bounds_and_exceeds_one_flagging() -> None:
    df = pd.read_parquet(OUT_SITE_METRICS_PATH)
    valid_mir = df["mir"].dropna()
    assert len(valid_mir) == len(df)
    assert (valid_mir >= 0.0).all(), "Negative MIR detected"
    assert all(math.isfinite(v) for v in valid_mir), "Non-finite (inf/NaN) MIR detected"

    # Any MIR > 1.0 must be preserved (not clamped) and flagged EXCEEDS_ONE_REVIEW
    gt_one = df.loc[df["mir"] > 1.0]
    assert len(gt_one) == 3, "Expected Unspecified sites (CAN_038) to have MIR > 1.0 across all 3 sex strata"
    assert (gt_one["mir_flag"] == "EXCEEDS_ONE_REVIEW").all()
    assert set(gt_one["cancer_id"].unique()) == {"CAN_038"}

    ok_rows = df.loc[df["mir"] <= 1.0]
    assert (ok_rows["mir_flag"] == "OK").all()

    # Rule 5 methodological note attached to every row
    assert df["mir_methodology_note"].str.contains("Exploratory", case=False).all()
    assert df["mir_methodology_note"].str.contains("NOT direct patient survival", case=False).all()


def test_strict_national_separation_source_fk_and_zstd() -> None:
    df = pd.read_parquet(OUT_SITE_METRICS_PATH)
    assert set(df["geographic_level"].unique()) == {"National"}
    assert {"gov_pcode", "governorate_en", "governorate_ar"}.isdisjoint(set(df.columns))
    assert not OUT_BENCHMARKS_PATH.exists(), "Benchmarks Parquet should not be fabricated for Egypt-only source"

    con = duckdb.connect(database=":memory:")
    try:
        for tbl_path in (OUT_SITE_METRICS_PATH, OUT_REGISTRY_COVERAGE_PATH):
            orphans = con.execute(
                f"""
                SELECT COUNT(*) FROM read_parquet('{tbl_path.as_posix()}') t
                LEFT JOIN read_parquet('{DIM_DATA_SOURCE_PATH.as_posix()}') s
                  ON t.source_id = s.source_id
                WHERE s.source_id IS NULL
                """
            ).fetchone()[0]
            assert orphans == 0, f"Orphan source_id found in {tbl_path.name}"
    finally:
        con.close()

    # Verify ZSTD compression on both Task 03 Parquet deliverables
    for pf_path in (OUT_SITE_METRICS_PATH, OUT_REGISTRY_COVERAGE_PATH):
        pf = pq.ParquetFile(pf_path)
        for rg in range(pf.num_row_groups):
            for c in range(pf.metadata.num_columns):
                assert pf.metadata.row_group(rg).column(c).compression == "ZSTD"


def test_registry_coverage_27gov_exact_5_vs_22_and_strict_nulls() -> None:
    assert OUT_REGISTRY_COVERAGE_PATH.is_file()
    df = pd.read_parquet(OUT_REGISTRY_COVERAGE_PATH)
    dim_gov = pd.read_parquet(DIM_GOVERNORATE_PATH)

    assert len(df) == 27
    assert df["gov_pcode"].nunique() == 27
    assert set(df["gov_pcode"].tolist()) == set(dim_gov["gov_pcode"].tolist())

    covered = df.loc[df["registry_coverage_status"] == "Published_5Gov_Registry"]
    uncovered = df.loc[df["registry_coverage_status"] == "No_Published_Registry_Data"]
    assert len(covered) == 5
    assert len(uncovered) == 22
    assert set(covered["gov_pcode"].tolist()) == set(PUBLISHED_5GOV_PCODES)

    # Strictly NULL (never 0) for all registry metric columns on the 22 uncovered governorates
    metric_cols = ["registry_reported_cases", "registry_crude_incidence_rate", "registry_asr_world"]
    for col in metric_cols:
        assert uncovered[col].isna().all(), f"Uncovered governorates contain non-null value in {col}"
        # In COVERAGE_ONLY mode, covered governorates must also remain NULL (zero fabricated numbers)
        if (df["registry_analysis_mode"] == "COVERAGE_ONLY").all():
            assert covered[col].isna().all(), f"COVERAGE_ONLY mode must not fabricate values in {col}"


def test_narrative_report_exists_and_matches_parquet_totals() -> None:
    assert REPORT_MD_PATH.is_file() and REPORT_MD_PATH.stat().st_size > 0
    md = REPORT_MD_PATH.read_text(encoding="utf-8")

    df = pd.read_parquet(OUT_SITE_METRICS_PATH)
    both_agg = df.loc[(df["sex_code"] == 0) & (df["is_aggregate_row"])].iloc[0]

    assert f"{int(both_agg['incidence_cases']):,}" in md
    assert f"{int(both_agg['mortality_cases']):,}" in md
    assert f"{int(both_agg['prev_5yr_cases']):,}" in md
    assert "EXCEEDS_ONE_REVIEW" in md
    assert "Published_5Gov_Registry" in md
    assert "No_Published_Registry_Data" in md
    assert "NOT direct patient survival" in md
