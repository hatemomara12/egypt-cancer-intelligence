"""Automated verification & bilingual headless AppTest suite for Task 06 & Task 07.5."""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.data_loader import (  # noqa: E402
    MART_TABLE_FILES,
    build_bilingual_access_map_html,
    build_registry_coverage_map_html,
    get_governorate_explorer_df,
    get_national_access_kpis,
    get_national_burden_kpis,
    get_top_cancer_sites,
    load_interactive_map_html,
    load_mart_manifest,
    load_mart_tables,
    load_spatial_map_geojson,
)


def test_data_loader_parity_with_mart_tables() -> None:
    tables = load_mart_tables()
    manifest = load_mart_manifest()
    gj = load_spatial_map_geojson()
    html = load_interactive_map_html()

    assert set(tables.keys()) == set(MART_TABLE_FILES.keys())
    assert len(manifest["tables"]) == 6
    assert len(gj["features"]) == 27
    assert len(html) > 50_000

    # Exact KPI parity against data/mart/
    burden_both = get_national_burden_kpis(tables, "Both sexes")
    assert burden_both["incidence_cases"] == 135938
    assert burden_both["mortality_cases"] == 80244
    assert burden_both["prev_5yr_cases"] == 315593

    # Top-10 sites strictly exclude aggregate rows
    top10 = get_top_cancer_sites(tables, "Both sexes", top_n=10)
    assert len(top10) == 10
    assert (~top10["is_aggregate_row"]).all()

    # Exact Spatial Accessibility KPI parity (GADM v4.1 + WorldPop 2025)
    access = get_national_access_kpis(tables)
    assert abs(access["pop_weighted_mean_dist_km"] - 22.41) <= 0.01
    assert abs(access["pop_weighted_median_dist_km"] - 15.80) <= 0.01
    assert access["active_centers_total"] == 28
    assert access["active_centers_general_adult"] == 25

    gov_df = get_governorate_explorer_df(tables)
    assert len(gov_df) == 27
    assert (gov_df["registry_coverage_status"] == "No_Published_Registry_Data").sum() == 22

    # Bilingual Folium maps render cleanly with CartoDB Positron tiles
    en_reg = build_registry_coverage_map_html("en")
    ar_reg = build_registry_coverage_map_html("ar")
    ar_acc = build_bilingual_access_map_html("ar")
    assert "basemaps.cartocdn.com/light_all" in en_reg
    assert "basemaps.cartocdn.com/light_all" in ar_reg
    # Folium JSON-escapes Arabic inside embedded GeoJSON payloads while keeping tooltip aliases / popups UTF-8
    assert ("البحيرة" in ar_reg) or (json.dumps("البحيرة").strip('"') in ar_reg)
    assert ("مراكز الأورام العامة" in ar_acc) or (json.dumps("مراكز الأورام العامة").strip('"') in ar_acc)


def test_no_hardcoded_absolute_paths_in_app_dir() -> None:
    app_dir = PROJECT_ROOT / "app"
    abs_path_re = re.compile(r"((?<![A-Za-z])[A-Za-z]:[\\/]|/(?:Users|home)/)")
    for py_file in sorted(app_dir.rglob("*.py")):
        content = py_file.read_text(encoding="utf-8")
        matches = abs_path_re.findall(content)
        assert not matches, f"Hardcoded absolute path found in {py_file.name}: {matches}"


def test_streamlit_headless_apptest_bilingual_smoke_and_interactions() -> None:
    app_file = PROJECT_ROOT / "app" / "main.py"
    assert app_file.is_file()

    # 1. English mode smoke + interactions
    t0 = time.perf_counter()
    at = AppTest.from_file(str(app_file), default_timeout=25)
    at.run()
    elapsed_s = time.perf_counter() - t0

    assert not at.exception, f"Uncaught Streamlit exception in English mode: {at.exception}"
    assert elapsed_s < 10.0, f"Initial Streamlit load too slow: {elapsed_s:.2f}s (threshold < 10s)"

    at.selectbox(key="burden_sex_filter").select("Females").run()
    assert not at.exception, f"Exception after selecting Females (EN): {at.exception}"

    at.radio(key="cohort_sensitivity_radio").set_value("Public & Charity Only (24)").run()
    assert not at.exception, f"Exception after cohort sensitivity toggle (EN): {at.exception}"

    at.selectbox(key="gov_spotlight").select("New Valley").run()
    assert not at.exception, f"Exception after selecting New Valley spotlight (EN): {at.exception}"

    # 2. Switch to Arabic (العربية) RTL mode & test Arabic filters
    at.radio(key="lang_selector").set_value("العربية").run()
    assert not at.exception, f"Uncaught Streamlit exception in Arabic mode: {at.exception}"

    at.selectbox(key="burden_sex_filter").select("الإناث").run()
    assert not at.exception, f"Exception after selecting الإناث (AR): {at.exception}"

    at.selectbox(key="gov_spotlight").select("الوادي الجديد").run()
    assert not at.exception, f"Exception after selecting الوادي الجديد spotlight (AR): {at.exception}"
