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


def test_streamlit_view5_medical_assistant_bilingual_pii_redflag_and_navigation() -> None:
    app_file = PROJECT_ROOT / "app" / "main.py"
    at = AppTest.from_file(str(app_file), default_timeout=25)
    at.run()
    assert not at.exception

    # Force deterministic offline_grounded mode during automated pytest (works with or without .env key)
    llm_chk = at.checkbox(key="v5_use_llm_chk")
    if llm_chk.value:
        llm_chk.uncheck().run()
        assert not at.exception

    # 1. English mode: load SYN_EG_014 (Synthetic PII test), select Suez (0 local centers), analyze report
    sample_opts = at.selectbox(key="v5_sample_select").options
    syn14_opt = next(opt for opt in sample_opts if opt.startswith("SYN_EG_014"))
    at.selectbox(key="v5_sample_select").select(syn14_opt).run()
    at.selectbox(key="v5_gov_select").select("Suez").run()
    at.button(key="v5_analyze_report_btn").click().run()
    assert not at.exception, f"Exception running View 5 report explainer (EN): {at.exception}"

    # Verify Privacy Gate banner reports 7 items redacted & ZERO raw PII appears in rendered output blocks
    info_texts = "\n".join(el.value for el in at.info)
    md_texts = "\n".join(el.value for el in at.markdown)
    code_texts = "\n".join(el.value for el in at.code)
    assert "7" in info_texts and "Privacy Gate" in info_texts
    for fake_pii in ("28705140102845", "01098765432", "amira.demo@example.com", "Amira Hassan Mahmoud", "أميرة حسن محمود"):
        assert fake_pii not in md_texts, f"Raw PII leaked into View 5 markdown: {fake_pii}"
        assert fake_pii not in code_texts, f"Raw PII leaked into scrubbed expander code block: {fake_pii}"
    assert "[REDACTED_NATIONAL_ID]" in code_texts

    # Verify citations, doctor questions & Release 1 Suez -> Ismailia navigation rendered
    assert "KB_" in md_texts
    assert "https://" in md_texts
    assert "Ismailia Oncology Teaching Hospital" in md_texts

    # 2. Switch to Arabic (العربية) mode & test Arabic AST/ALT/LDL, MRI/Sonar & Emergency Red Flag
    at.radio(key="lang_selector").set_value("العربية").run()
    assert not at.exception
    at.radio(key="v5_mode_radio").set_value("اسأل عن تحليل أو أشعة أو مصطلح طبي").run()

    # 2a. Arabic AST / ALT / Cholesterol query -> SAFE_EDUCATIONAL with grounded citations
    at.button(key="v5_demo_lab").click().run()
    assert not at.exception, f"Exception running View 5 Arabic lab demo: {at.exception}"
    lab_success = "\n".join(el.value for el in at.success)
    lab_md = "\n".join(el.value for el in at.markdown)
    assert "إجابة توعوية موثقة" in lab_success
    assert "https://" in lab_md and ("AST" in lab_md or "LDL" in lab_md)

    # 2b. Arabic MRI / Ultrasound (السونار) radiology query -> SAFE_EDUCATIONAL with grounded citations
    at.text_input(key="v5_question_input").set_value("ما الفرق بين أشعة الرنين المغناطيسي MRI والـ سونار؟").run()
    at.button(key="v5_ask_btn").click().run()
    assert not at.exception, f"Exception running View 5 Arabic MRI/Sonar query: {at.exception}"
    rad_success = "\n".join(el.value for el in at.success)
    rad_md = "\n".join(el.value for el in at.markdown)
    assert "إجابة توعوية موثقة" in rad_success
    assert "https://" in rad_md and ("MRI" in rad_md or "الرنين" in rad_md)

    # 2c. Arabic Emergency Red Flag one-click demo -> EMERGENCY_RED_FLAG st.error alert
    at.button(key="v5_demo_er").click().run()
    assert not at.exception, f"Exception running View 5 Arabic Red Flag demo: {at.exception}"
    error_texts = "\n".join(el.value for el in at.error)
    assert "تحذير طوارئ عاجل" in error_texts
    ar_md_texts = "\n".join(el.value for el in at.markdown)
    assert "KB_EDU_019" in ar_md_texts

