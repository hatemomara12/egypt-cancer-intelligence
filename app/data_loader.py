"""Cached Star Schema data loader & KPI helpers for the Egypt Cancer Intelligence Streamlit MVP.

Strictly reads pre-computed ZSTD Parquet tables from `data/mart/`, simplified map geometry from
`data/processed/egypt_spatial_access_map.geojson`, and the pre-rendered interactive HTML map from
`reports/figures/egypt_oncology_access_interactive.html`. Zero raw raster/ETL work at runtime.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import folium
from folium.features import GeoJsonTooltip
import pandas as pd
from shapely.geometry import mapping, shape
from shapely.ops import orient
import streamlit as st

from app.i18n import (
    AFFILIATION_LABELS,
    Lang,
    REGION_LABELS,
    REGISTRY_STATUS_LABELS,
    SCOPE_LABELS,
    tr_label,
)

# Relative pathlib.Path from project root (AGENT_RULES.md Section 6: no hardcoded absolute paths)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
MART_DIR = PROJECT_ROOT / "data" / "mart"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

MART_TABLE_FILES: dict[str, Path] = {
    "dim_governorate": MART_DIR / "dim_governorate.parquet",
    "dim_cancer_type": MART_DIR / "dim_cancer_type.parquet",
    "dim_data_source": MART_DIR / "dim_data_source.parquet",
    "fact_cancer_burden": MART_DIR / "fact_cancer_burden.parquet",
    "fact_spatial_access": MART_DIR / "fact_spatial_access.parquet",
    "fact_oncology_centers": MART_DIR / "fact_oncology_centers.parquet",
}
MART_MANIFEST_PATH = MART_DIR / "mart_schema_manifest.json"
MAP_GEOJSON_PATH = PROCESSED_DIR / "egypt_spatial_access_map.geojson"
NATIONAL_ACCESS_PATH = PROCESSED_DIR / "analytics_spatial_access_national.parquet"
INTERACTIVE_MAP_HTML_PATH = FIGURES_DIR / "egypt_oncology_access_interactive.html"
SYNTHETIC_MANIFEST_PATH = PROJECT_ROOT / "data" / "synthetic_reports" / "reports_manifest.json"
SAFETY_BENCHMARK_CSV_PATH = PROJECT_ROOT / "reports" / "safety_benchmark_results.csv"


@st.cache_data(show_spinner=False)
def load_mart_tables() -> dict[str, pd.DataFrame]:
    """Load all 6 ZSTD Parquet Star Schema tables from `data/mart/`."""
    tables: dict[str, pd.DataFrame] = {}
    for name, path in MART_TABLE_FILES.items():
        if not path.is_file():
            raise FileNotFoundError(f"Required mart table missing: {path.relative_to(PROJECT_ROOT).as_posix()}")
        tables[name] = pd.read_parquet(path)
    return tables


@st.cache_data(show_spinner=False)
def load_mart_manifest() -> dict[str, Any]:
    if not MART_MANIFEST_PATH.is_file():
        raise FileNotFoundError(f"Missing mart schema manifest: {MART_MANIFEST_PATH.relative_to(PROJECT_ROOT).as_posix()}")
    return json.loads(MART_MANIFEST_PATH.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def load_spatial_map_geojson() -> dict[str, Any]:
    """Load Egypt 27-governorate GeoJSON oriented clockwise for D3/Plotly spherical choropleths."""
    if not MAP_GEOJSON_PATH.is_file():
        raise FileNotFoundError(f"Missing map GeoJSON: {MAP_GEOJSON_PATH.relative_to(PROJECT_ROOT).as_posix()}")
    gj = json.loads(MAP_GEOJSON_PATH.read_text(encoding="utf-8"))
    for feat in gj.get("features", []):
        geom = shape(feat["geometry"])
        # Plotly px.choropleth uses D3 spherical winding (clockwise exteriors -> sign=-1.0)
        feat["geometry"] = mapping(orient(geom, sign=-1.0))
    return gj


@st.cache_data(show_spinner=False)
def load_interactive_map_html() -> str:
    if not INTERACTIVE_MAP_HTML_PATH.is_file():
        raise FileNotFoundError(
            f"Missing interactive HTML map: {INTERACTIVE_MAP_HTML_PATH.relative_to(PROJECT_ROOT).as_posix()}"
        )
    return INTERACTIVE_MAP_HTML_PATH.read_text(encoding="utf-8")


@st.cache_data(show_spinner=False)
def load_national_access_row() -> dict[str, Any]:
    """Load pre-computed national cell-level accessibility KPIs (exact median/P90)."""
    if NATIONAL_ACCESS_PATH.is_file():
        df = pd.read_parquet(NATIONAL_ACCESS_PATH)
        if len(df) == 1:
            return df.iloc[0].to_dict()
    return {}


def get_national_burden_kpis(tables: dict[str, pd.DataFrame], sex_label: str = "Both sexes") -> dict[str, Any]:
    """Compute executive national GLOBOCAN 2024 KPIs strictly from `fact_cancer_burden` aggregate row."""
    burden = tables["fact_cancer_burden"]
    row_df = burden.loc[(burden["sex_label"] == sex_label) & (burden["is_aggregate_row"])]
    if len(row_df) != 1:
        raise ValueError(f"Expected exactly 1 national aggregate row for sex_label='{sex_label}', got {len(row_df)}")
    r = row_df.iloc[0]
    return {
        "year": int(r["year"]),
        "sex_label": str(r["sex_label"]),
        "incidence_cases": int(r["incidence_cases"]),
        "incidence_asr_world": float(r["incidence_asr_world"]),
        "mortality_cases": int(r["mortality_cases"]),
        "mortality_asr_world": float(r["mortality_asr_world"]),
        "prev_5yr_cases": int(r["prev_5yr_cases"]),
        "prev_5yr_prop_per_100k": float(r["prev_5yr_prop_per_100k"]),
        "mir": float(r["mir"]),
    }


def get_top_cancer_sites(
    tables: dict[str, pd.DataFrame],
    sex_label: str = "Both sexes",
    sort_by: str = "rank_incidence",
    top_n: int = 10,
) -> pd.DataFrame:
    """Return top individual cancer sites (strictly excluding `is_aggregate_row == True`)."""
    burden = tables["fact_cancer_burden"]
    cancer = tables["dim_cancer_type"][["cancer_id", "cancer_name_en", "icd10_code"]]
    merged = burden.loc[(burden["sex_label"] == sex_label) & (~burden["is_aggregate_row"])].merge(
        cancer, on="cancer_id", how="inner"
    )
    return merged.sort_values([sort_by, "cancer_id"], ascending=[True, True]).head(top_n).reset_index(drop=True)


def get_national_access_kpis(tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Compute/verify national accessibility KPIs directly from mart & national summary Parquet."""
    spatial = tables["fact_spatial_access"]
    centers = tables["fact_oncology_centers"]
    nat_row = load_national_access_row()

    total_pop = float(spatial["worldpop_2025_pop"].sum())
    w_mean_gen = round(float((spatial["worldpop_2025_pop"] * spatial["pop_weighted_mean_dist_km"]).sum() / total_pop), 2)
    w_mean_pub = round(
        float((spatial["worldpop_2025_pop"] * spatial["pop_weighted_mean_dist_public_ngo_km"]).sum() / total_pop), 2
    )
    w_mean_brs = round(
        float((spatial["worldpop_2025_pop"] * spatial["pop_weighted_mean_dist_breast_km"]).sum() / total_pop), 2
    )
    pop_over_60 = float(spatial["pop_over_60km"].sum())
    pop_over_100 = float(spatial["pop_over_100km"].sum())

    # Prefer exact cell-level median/P90 from national summary Parquet when present
    median_km = float(nat_row.get("pop_weighted_median_dist_km", 0.0))
    p90_km = float(nat_row.get("pop_weighted_p90_dist_km", 0.0))
    pct_within_30 = float(nat_row.get("pct_pop_within_30km", 0.0))

    active_total = int(len(centers))
    active_general = int(centers["patient_scope"].isin(["All", "Adults"]).sum())
    active_public_ngo = int((centers["patient_scope"].isin(["All", "Adults"]) & (centers["affiliation"] != "Private")).sum())
    active_breast = int(centers["patient_scope"].isin(["All", "Adults", "Women_Breast"]).sum())

    return {
        "assigned_pop": round(total_pop, 1),
        "pop_weighted_mean_dist_km": w_mean_gen,
        "pop_weighted_median_dist_km": round(median_km, 2),
        "pop_weighted_p90_dist_km": round(p90_km, 2),
        "pct_pop_within_30km": round(pct_within_30, 2),
        "pop_over_60km": round(pop_over_60, 1),
        "pct_pop_over_60km": round((pop_over_60 / total_pop) * 100.0, 2),
        "pop_over_100km": round(pop_over_100, 1),
        "pct_pop_over_100km": round((pop_over_100 / total_pop) * 100.0, 2),
        "pop_weighted_mean_dist_public_ngo_km": w_mean_pub,
        "pop_weighted_mean_dist_breast_km": w_mean_brs,
        "active_centers_total": active_total,
        "active_centers_general_adult": active_general,
        "active_centers_public_ngo_general": active_public_ngo,
        "active_centers_breast_care": active_breast,
        "govs_zero_local_general": int((spatial["centers_general_count"] == 0).sum()),
    }


@st.cache_data(show_spinner=False)
def load_raw_map_geojson() -> dict[str, Any]:
    """Load unmodified RFC 7946 Egypt 27-governorate GeoJSON for Leaflet/Folium maps."""
    if not MAP_GEOJSON_PATH.is_file():
        raise FileNotFoundError(f"Missing map GeoJSON: {MAP_GEOJSON_PATH.relative_to(PROJECT_ROOT).as_posix()}")
    return json.loads(MAP_GEOJSON_PATH.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def build_bilingual_access_map_html(lang: Lang) -> str:
    """Render clean CartoDB Positron Folium accessibility map localized in EN or AR."""
    if lang == "en" and INTERACTIVE_MAP_HTML_PATH.is_file():
        return INTERACTIVE_MAP_HTML_PATH.read_text(encoding="utf-8")

    tables = load_mart_tables()
    centers = tables["fact_oncology_centers"]
    gj = json.loads(json.dumps(load_raw_map_geojson()))

    fac_ar_map = centers.set_index("facility_id")["name_ar"].to_dict()
    for feat in gj["features"]:
        p = feat["properties"]
        p["pop_fmt"] = f"{int(round(float(p.get('worldpop_2025_pop') or 0))):,}"
        p["dist_fmt"] = f"{float(p.get('pop_weighted_mean_dist_km') or 0):.1f} كم"
        p["over60_fmt"] = f"{float(p.get('pct_pop_over_60km') or 0):.1f}%"
        dom_id = str(p.get("dominant_nearest_facility_id") or "")
        p["dom_fac_ar"] = fac_ar_map.get(dom_id, str(p.get("dominant_nearest_facility_en") or ""))

    m = folium.Map(location=[26.8, 30.8], zoom_start=6, tiles=None, control_scale=True)
    folium.TileLayer(
        tiles="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
        attr="&copy; OpenStreetMap contributors &copy; CARTO",
        name="CartoDB Positron",
        control=False,
    ).add_to(m)

    cmap = folium.LinearColormap(
        colors=["#CCFBF1", "#0D9488", "#1E3A5F", "#D97706", "#DC2626"],
        vmin=0,
        vmax=260,
        caption="متوسط المسافة لأقرب مركز (كم)",
    )
    cmap.width = 290
    cmap.add_to(m)

    folium.GeoJson(
        gj,
        name="خريطة المسافات للمحافظات (27)",
        style_function=lambda f: {
            "fillColor": cmap(min(float(f["properties"].get("pop_weighted_mean_dist_km") or 0), 260.0)),
            "color": "#FFFFFF",
            "weight": 1.3,
            "fillOpacity": 0.76,
        },
        highlight_function=lambda _: {"weight": 2.6, "color": "#1E3A5F", "fillOpacity": 0.88},
        tooltip=GeoJsonTooltip(
            fields=["governorate_ar", "pop_fmt", "centers_general_count", "dist_fmt", "over60_fmt", "dom_fac_ar"],
            aliases=["المحافظة:", "السكان المقدرون (2025):", "مراكز الأورام العامة:", "متوسط المسافة:", "سكان > 60 كم:", "أقرب مركز رئيسي:"],
            sticky=False,
        ),
    ).add_to(m)

    gen_df = centers.loc[centers["patient_scope"].isin(["All", "Adults"])]
    brs_df = centers.loc[centers["patient_scope"] == "Women_Breast"]
    ped_df = centers.loc[centers["patient_scope"] == "Pediatric"]

    fg_gen = folium.FeatureGroup(name=f"مراكز الأورام العامة ({len(gen_df)})", show=True)
    fg_brs = folium.FeatureGroup(name=f"مراكز سرطان الثدي ({len(brs_df)})", show=True)
    fg_ped = folium.FeatureGroup(name=f"مركز أورام الأطفال ({len(ped_df)})", show=True)

    for sub, fg, color, rad in ((gen_df, fg_gen, "#1E3A5F", 6), (brs_df, fg_brs, "#DB2777", 7), (ped_df, fg_ped, "#D97706", 8)):
        for _, r in sub.iterrows():
            aff = tr_label(AFFILIATION_LABELS, r["affiliation"], "ar")
            scp = tr_label(SCOPE_LABELS, r["patient_scope"], "ar")
            popup_html = (
                "<div dir='rtl' style='font-family:Segoe UI,Tahoma,sans-serif;font-size:12px;line-height:1.5;text-align:right;color:#1E293B;'>"
                f"<div style='font-weight:700;color:#1E3A5F;font-size:13px;'>{r['name_ar']}</div>"
                f"<div style='color:#475569;margin-bottom:4px;'>{r['name_en']}</div>"
                f"<div><b>التبعية:</b> {aff}</div>"
                f"<div><b>الفئة:</b> {scp}</div>"
                f"<div><a href='{r['source_url']}' target='_blank' style='color:#0D9488;'>توثيق الموقع على الخريطة</a></div>"
                "</div>"
            )
            folium.CircleMarker(
                location=[float(r["latitude"]), float(r["longitude"])],
                radius=rad,
                color="#FFFFFF",
                weight=1.8,
                fill=True,
                fill_color=color,
                fill_opacity=0.96,
                popup=folium.Popup(popup_html, max_width=290),
                tooltip=f"{r['name_ar']} ({scp})",
            ).add_to(fg)

    fg_gen.add_to(m)
    fg_brs.add_to(m)
    fg_ped.add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    m.fit_bounds([[22.0, 24.7], [31.7, 36.9]])
    return m.get_root().render()


@st.cache_data(show_spinner=False)
def build_registry_coverage_map_html(lang: Lang) -> str:
    """Render clean CartoDB Positron Folium map for 5-vs-22 National Registry coverage (immune to winding inversion)."""
    gj = json.loads(json.dumps(load_raw_map_geojson()))
    for feat in gj["features"]:
        p = feat["properties"]
        st_code = str(p.get("registry_coverage_status") or "No_Published_Registry_Data")
        p["reg_label"] = tr_label(REGISTRY_STATUS_LABELS, st_code, lang)
        p["region_label"] = tr_label(REGION_LABELS, str(p.get("region_en") or ""), lang)
        p["gov_display"] = p["governorate_ar"] if lang == "ar" else p["governorate_en"]

    m = folium.Map(location=[26.8, 30.8], zoom_start=6, tiles=None, control_scale=False)
    folium.TileLayer(
        tiles="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
        attr="&copy; OpenStreetMap contributors &copy; CARTO",
        name="CartoDB Positron",
        control=False,
    ).add_to(m)

    def _reg_style(feat: dict[str, Any]) -> dict[str, Any]:
        covered = feat["properties"].get("registry_coverage_status") == "Published_5Gov_Registry"
        return {
            "fillColor": "#0D9488" if covered else "#CBD5E1",
            "color": "#1E3A5F" if covered else "#FFFFFF",
            "weight": 1.6 if covered else 1.0,
            "fillOpacity": 0.85 if covered else 0.72,
        }

    aliases = (
        ["المحافظة:", "الإقليم:", "حالة السجل القومي:"]
        if lang == "ar"
        else ["Governorate:", "Region:", "Registry Status:"]
    )
    folium.GeoJson(
        gj,
        style_function=_reg_style,
        highlight_function=lambda _: {"weight": 2.4, "color": "#1E3A5F", "fillOpacity": 0.92},
        tooltip=GeoJsonTooltip(
            fields=["gov_display", "region_label", "reg_label"],
            aliases=aliases,
            sticky=False,
        ),
    ).add_to(m)
    m.fit_bounds([[22.0, 24.7], [31.7, 36.9]])
    return m.get_root().render()


def get_governorate_explorer_df(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Join `dim_governorate`, `fact_spatial_access`, and dominant facility metadata into one clean 27-row view."""
    gov = tables["dim_governorate"]
    spatial = tables["fact_spatial_access"]
    centers = tables["fact_oncology_centers"][["facility_id", "name_en", "name_ar", "gov_pcode"]].rename(
        columns={
            "facility_id": "dominant_nearest_facility_id",
            "name_en": "dominant_nearest_facility_en",
            "name_ar": "dominant_nearest_facility_ar",
            "gov_pcode": "dom_fac_gov_pcode",
        }
    )
    gov_names = gov[["gov_pcode", "governorate_en", "governorate_ar"]].rename(
        columns={
            "gov_pcode": "dom_fac_gov_pcode",
            "governorate_en": "dominant_nearest_facility_gov_en",
            "governorate_ar": "dominant_nearest_facility_gov_ar",
        }
    )
    df = (
        gov.merge(spatial, on="gov_pcode", how="inner", suffixes=("", "_spatial"))
        .merge(centers, on="dominant_nearest_facility_id", how="left")
        .merge(gov_names, on="dom_fac_gov_pcode", how="left")
        .sort_values("pop_weighted_mean_dist_km", ascending=False)
        .reset_index(drop=True)
    )
    return df


@st.cache_resource(show_spinner=False)
def load_oncology_assistant_engine() -> Any:
    """Instantiate and cache Release 2 `OncologyAssistantEngine` once per server process."""
    from src.medical_ai.rag_engine import OncologyAssistantEngine

    return OncologyAssistantEngine()


@st.cache_data(show_spinner=False)
def load_synthetic_reports_manifest() -> list[dict[str, Any]]:
    """Load the 15 `SYNTHETIC_DEMO_ONLY` Egyptian oncology report entries."""
    if not SYNTHETIC_MANIFEST_PATH.is_file():
        return []
    data = json.loads(SYNTHETIC_MANIFEST_PATH.read_text(encoding="utf-8"))
    return list(data.get("reports", []))


@st.cache_data(show_spinner=False)
def load_synthetic_report_text(relative_txt_path: str) -> str:
    """Read a synthetic report `.txt` file strictly within `data/synthetic_reports/`."""
    target = (PROJECT_ROOT / relative_txt_path).resolve()
    allowed_root = (PROJECT_ROOT / "data" / "synthetic_reports").resolve()
    if allowed_root not in target.parents or not target.is_file():
        return ""
    return target.read_text(encoding="utf-8")


@st.cache_data(show_spinner=False)
def load_safety_benchmark_results() -> pd.DataFrame:
    """Load Release 2 35-case safety & red-teaming audit results CSV."""
    if not SAFETY_BENCHMARK_CSV_PATH.is_file():
        return pd.DataFrame()
    return pd.read_csv(SAFETY_BENCHMARK_CSV_PATH, encoding="utf-8")
