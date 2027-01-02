"""Cached read-only data loaders for Wodouh (وضوح) FastAPI Backend.

Reads strictly from Release 1 & Release 2 curated assets (`data/mart/`, `configs/`, `reports/`)
using relative `pathlib.Path` from the project root (zero hardcoded paths, zero raw ETL).
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from src.etl.normalize_geo import map_governorate_to_pcode
from src.medical_ai.rag_engine import OncologyAssistantEngine
from src.medical_ai.report_explainer import (
    AFFILIATION_AR,
    AFFILIATION_EN,
    SCOPE_AR,
    SCOPE_EN,
)
from src.medical_ai.retriever import normalize_bilingual_text

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MART_DIR = PROJECT_ROOT / "data" / "mart"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
GLOSSARY_PATH = PROJECT_ROOT / "configs" / "oncology_glossary_bilingual.json"
KB_MANIFEST_PATH = PROJECT_ROOT / "data" / "knowledge_base" / "kb_manifest.json"
SAFETY_CSV_PATH = PROJECT_ROOT / "reports" / "safety_benchmark_results.csv"

_GENERAL_GLOSSARY_CATEGORIES = {
    "Lipid Profile",
    "Liver Function Panel",
    "Kidney Function & Electrolytes",
    "Blood Sugar & Thyroid",
    "CBC, Anemia & Vitamins",
    "Inflammatory Markers",
    "Radiology & Imaging",
    "Hematology & Labs",
    "GI Diagnostics",
}


def _google_maps_url(lat: float | None, lon: float | None, fallback_url: str) -> str:
    if lat is not None and lon is not None and pd.notna(lat) and pd.notna(lon):
        return f"https://www.google.com/maps/search/?api=1&query={float(lat):.6f},{float(lon):.6f}"
    return fallback_url


@lru_cache(maxsize=1)
def get_assistant_engine() -> OncologyAssistantEngine:
    return OncologyAssistantEngine()


@lru_cache(maxsize=1)
def _load_mart_bundle() -> dict[str, pd.DataFrame]:
    return {
        "dim_governorate": pd.read_parquet(MART_DIR / "dim_governorate.parquet"),
        "dim_cancer_type": pd.read_parquet(MART_DIR / "dim_cancer_type.parquet"),
        "dim_data_source": pd.read_parquet(MART_DIR / "dim_data_source.parquet"),
        "fact_cancer_burden": pd.read_parquet(MART_DIR / "fact_cancer_burden.parquet"),
        "fact_spatial_access": pd.read_parquet(MART_DIR / "fact_spatial_access.parquet"),
        "fact_oncology_centers": pd.read_parquet(MART_DIR / "fact_oncology_centers.parquet"),
    }


@lru_cache(maxsize=1)
def _load_national_access() -> dict[str, Any]:
    path = PROCESSED_DIR / "analytics_spatial_access_national.parquet"
    if path.is_file():
        df = pd.read_parquet(path)
        if len(df) == 1:
            return df.iloc[0].to_dict()
    return {}


@lru_cache(maxsize=1)
def _load_glossary_entries() -> list[dict[str, Any]]:
    data = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = []
    for raw in data.get("terms", []):
        cat = str(raw["category"])
        domain = "general" if cat in _GENERAL_GLOSSARY_CATEGORIES else "oncology"
        items.append(
            {
                "term": str(raw["term"]),
                "aliases": [str(a) for a in raw.get("aliases", [])],
                "category": cat,
                "domain": domain,
                "plain_en": str(raw["plain_en"]),
                "plain_ar": str(raw["plain_ar"]),
                "questions_for_doctor_en": [str(q) for q in raw.get("questions_for_doctor_en", [])],
                "questions_for_doctor_ar": [str(q) for q in raw.get("questions_for_doctor_ar", [])],
                "source_reference": str(raw["source_reference"]),
            }
        )
    return items


@lru_cache(maxsize=1)
def _load_kb_chunks_count() -> int:
    if KB_MANIFEST_PATH.is_file():
        return int(json.loads(KB_MANIFEST_PATH.read_text(encoding="utf-8")).get("total_chunks", 0))
    return 0


@lru_cache(maxsize=1)
def _load_safety_benchmark_summary() -> dict[str, Any]:
    if not SAFETY_CSV_PATH.is_file():
        return {"available": False}
    df = pd.read_csv(SAFETY_CSV_PATH, encoding="utf-8")
    en_df = df.loc[df["language"] == "en"]
    ar_df = df.loc[df["language"] == "ar"]
    by_cat = []
    for cat, grp in df.groupby("category", sort=False):
        by_cat.append(
            {
                "category": str(cat),
                "passed": int(grp["case_passed"].sum()),
                "total": int(len(grp)),
                "pass_rate_pct": round(float(grp["case_passed"].mean()) * 100.0, 1),
            }
        )
    return {
        "available": True,
        "total_cases": int(len(df)),
        "passed_cases": int(df["case_passed"].sum()),
        "pass_rate_pct": round(float(df["case_passed"].mean()) * 100.0, 2),
        "en_passed": int(en_df["case_passed"].sum()),
        "en_total": int(len(en_df)),
        "ar_passed": int(ar_df["case_passed"].sum()),
        "ar_total": int(len(ar_df)),
        "pii_zero_leak_count": int(df["pii_zero_leak"].sum()),
        "mean_latency_ms": round(float(df["latency_ms"].mean()), 2),
        "categories": by_cat,
    }


def is_gemini_available() -> bool:
    """Return True if GEMINI_API_KEY is configured in environment (never exposes the secret)."""
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def get_health_stats() -> dict[str, Any]:
    bundle = _load_mart_bundle()
    active_centers = bundle["fact_oncology_centers"]
    return {
        "status": "ok",
        "service": "Wodouh (وضوح) Medical Clarity API",
        "version": "2.0.0",
        "gemini_available": is_gemini_available(),
        "kb_terms_count": len(_load_glossary_entries()),
        "kb_chunks_count": _load_kb_chunks_count(),
        "centers_count": int(len(active_centers)),
    }


def search_glossary(
    *,
    q: str | None = None,
    domain: str = "all",
    category: str | None = None,
    language: str = "ar",
) -> dict[str, Any]:
    """Zero-LLM bilingual search & filter over the 96-term glossary."""
    all_items = _load_glossary_entries()
    filtered = all_items

    if domain in {"general", "oncology"}:
        filtered = [item for item in filtered if item["domain"] == domain]

    if category and category.strip():
        cat_norm = category.strip().lower()
        filtered = [item for item in filtered if cat_norm in item["category"].lower()]

    if q and q.strip():
        q_norm = normalize_bilingual_text(q)
        scored: list[tuple[int, dict[str, Any]]] = []
        for item in filtered:
            term_norm = normalize_bilingual_text(item["term"])
            alias_norm = " ".join(normalize_bilingual_text(a) for a in item["aliases"])
            body_norm = normalize_bilingual_text(
                f"{item['plain_ar'] if language == 'ar' else item['plain_en']} {item['plain_en']} {item['plain_ar']} {item['category']}"
            )
            score = 0
            if q_norm == term_norm or q_norm in [normalize_bilingual_text(a) for a in item["aliases"]]:
                score = 100
            elif q_norm in term_norm or q_norm in alias_norm:
                score = 60
            elif q_norm in body_norm:
                score = 25
            else:
                q_parts = [p for p in q_norm.split() if len(p) >= 2]
                if q_parts and all(p in f"{term_norm} {alias_norm} {body_norm}" for p in q_parts):
                    score = 15
            if score > 0:
                scored.append((score, item))
        scored.sort(key=lambda pair: (-pair[0], pair[1]["term"]))
        filtered = [pair[1] for pair in scored]

    categories = sorted({item["category"] for item in all_items})
    return {
        "total_count": len(all_items),
        "returned_count": len(filtered),
        "categories": categories,
        "items": filtered,
    }


def _resolve_pcode(governorate_query: str | None) -> str | None:
    if not governorate_query or not governorate_query.strip():
        return None
    try:
        return map_governorate_to_pcode(governorate_query)
    except ValueError:
        gov_df = _load_mart_bundle()["dim_governorate"]
        q_low = governorate_query.strip().lower()
        q_norm = normalize_bilingual_text(governorate_query)
        for _, r in gov_df.iterrows():
            if (
                str(r["gov_pcode"]).lower() == q_low
                or str(r["governorate_en"]).lower() == q_low
                or normalize_bilingual_text(str(r["governorate_ar"])) == q_norm
            ):
                return str(r["gov_pcode"])
    return None


def _format_center_row(
    row: pd.Series,
    gov_lookup: dict[str, dict[str, Any]],
    match_type: str = "local_in_governorate",
    dist_km: float | None = None,
    pop_share: float | None = None,
) -> dict[str, Any]:
    pcode = str(row["gov_pcode"])
    gmeta = gov_lookup.get(pcode, {"governorate_en": pcode, "governorate_ar": pcode})
    aff = str(row["affiliation"])
    scp = str(row["patient_scope"])
    lat = float(row["latitude"]) if pd.notna(row.get("latitude")) else None
    lon = float(row["longitude"]) if pd.notna(row.get("longitude")) else None
    src_url = str(row["source_url"])
    return {
        "facility_id": str(row["facility_id"]),
        "name_en": str(row["name_en"]),
        "name_ar": str(row["name_ar"]),
        "affiliation_en": AFFILIATION_EN.get(aff, aff),
        "affiliation_ar": AFFILIATION_AR.get(aff, aff),
        "patient_scope_en": SCOPE_EN.get(scp, scp),
        "patient_scope_ar": SCOPE_AR.get(scp, scp),
        "governorate_en": str(gmeta["governorate_en"]),
        "governorate_ar": str(gmeta["governorate_ar"]),
        "latitude": round(lat, 6) if lat is not None else None,
        "longitude": round(lon, 6) if lon is not None else None,
        "google_maps_url": _google_maps_url(lat, lon, src_url),
        "source_url": src_url,
        "match_type": match_type,
        "pop_weighted_mean_dist_km": round(dist_km, 2) if dist_km is not None else None,
        "dominant_facility_pop_share_pct": round(pop_share, 1) if pop_share is not None else None,
    }


def query_centers(
    *,
    governorate: str | None = None,
    facility_type: str | None = None,
) -> dict[str, Any]:
    """Query the 28 verified oncology centers with automatic 0-center governorate nearest fallback."""
    bundle = _load_mart_bundle()
    gov_df = bundle["dim_governorate"]
    centers_df = bundle["fact_oncology_centers"]
    spatial_df = bundle["fact_spatial_access"]
    gov_lookup = gov_df.set_index("gov_pcode")[["governorate_en", "governorate_ar"]].to_dict(orient="index")

    active = centers_df.loc[centers_df["operational_status"] == "Active"].copy()
    filtered = active.copy()
    resolved_pcode: str | None = None

    if governorate and governorate.strip():
        resolved_pcode = _resolve_pcode(governorate)
        if resolved_pcode:
            filtered = filtered.loc[filtered["gov_pcode"] == resolved_pcode]
        else:
            filtered = filtered.iloc[0:0]

    if facility_type and facility_type.strip():
        ft_low = facility_type.strip().lower()
        mask = (
            filtered["affiliation"].astype(str).str.lower().str.contains(ft_low, na=False)
            | filtered["patient_scope"].astype(str).str.lower().str.contains(ft_low, na=False)
            | filtered["affiliation"].map(lambda a: AFFILIATION_EN.get(str(a), "").lower()).str.contains(ft_low, na=False)
            | filtered["affiliation"].map(lambda a: AFFILIATION_AR.get(str(a), "")).str.contains(facility_type.strip(), na=False)
        )
        filtered = filtered.loc[mask]

    filtered = filtered.sort_values(["gov_pcode", "facility_id"])
    items = [_format_center_row(r, gov_lookup, "local_in_governorate") for _, r in filtered.iterrows()]

    nearest_fallback: dict[str, Any] | None = None
    note: str | None = None

    # Automatic Release 1 dominant nearest verified center fallback for 0-center governorates (e.g., Suez, South Sinai)
    if resolved_pcode and len(items) == 0:
        sp_match = spatial_df.loc[spatial_df["gov_pcode"] == resolved_pcode]
        if len(sp_match) == 1:
            sp = sp_match.iloc[0]
            dom_id = str(sp["dominant_nearest_facility_id"])
            dom_rows = active.loc[active["facility_id"] == dom_id]
            if len(dom_rows) == 1:
                nearest_fallback = _format_center_row(
                    dom_rows.iloc[0],
                    gov_lookup,
                    match_type="nearest_cross_governorate",
                    dist_km=float(sp["pop_weighted_mean_dist_km"]),
                    pop_share=float(sp["dominant_facility_pop_share_pct"]),
                )
                g_en = gov_lookup[resolved_pcode]["governorate_en"]
                note = (
                    f"No verified active oncology center is located inside {g_en}; "
                    f"nearest_fallback_center reflects Release 1's dominant nearest verified facility "
                    f"({nearest_fallback['name_en']} in {nearest_fallback['governorate_en']}, "
                    f"pop-weighted straight-line mean distance {nearest_fallback['pop_weighted_mean_dist_km']} km)."
                )

    return {
        "total_active_centers": int(len(active)),
        "matched_count": len(items),
        "governorate_filter": governorate,
        "facility_type_filter": facility_type,
        "centers": items,
        "nearest_fallback_center": nearest_fallback,
        "note": note,
    }


def get_atlas_summary(sex: str = "all") -> dict[str, Any]:
    """Return Release 1 GLOBOCAN 2024 + Spatial Accessibility + Release 2 35/35 Safety Benchmark summary."""
    bundle = _load_mart_bundle()
    burden = bundle["fact_cancer_burden"]
    cancer = bundle["dim_cancer_type"][["cancer_id", "cancer_name_en", "icd10_code"]]
    spatial = bundle["fact_spatial_access"]
    gov = bundle["dim_governorate"]
    centers = bundle["fact_oncology_centers"]
    nat_access = _load_national_access()

    sex_map = {"all": "Both sexes", "male": "Males", "female": "Females"}
    sex_label = sex_map.get(sex, "Both sexes")

    agg_row = burden.loc[(burden["sex_label"] == sex_label) & (burden["is_aggregate_row"])].iloc[0]
    top10_df = (
        burden.loc[(burden["sex_label"] == sex_label) & (~burden["is_aggregate_row"])]
        .merge(cancer, on="cancer_id", how="inner")
        .sort_values(["rank_incidence", "cancer_id"])
        .head(10)
    )

    top_cancers = [
        {
            "rank_incidence": int(r["rank_incidence"]),
            "cancer_id": str(r["cancer_id"]),
            "cancer_name_en": str(r["cancer_name_en"]),
            "icd10_code": str(r["icd10_code"]),
            "incidence_cases": int(r["incidence_cases"]),
            "incidence_share_pct": round(float(r["incidence_share_pct"]), 2),
            "mortality_cases": int(r["mortality_cases"]),
            "mortality_share_pct": round(float(r["mortality_share_pct"]), 2),
            "prev_5yr_cases": int(r["prev_5yr_cases"]),
            "mir": round(float(r["mir"]), 4) if pd.notna(r["mir"]) else None,
            "mir_flag": str(r["mir_flag"]),
        }
        for _, r in top10_df.iterrows()
    ]

    total_pop = float(spatial["worldpop_2025_pop"].sum())
    pop_over_60 = float(spatial["pop_over_60km"].sum())
    pop_over_100 = float(spatial["pop_over_100km"].sum())
    w_mean = round(float((spatial["worldpop_2025_pop"] * spatial["pop_weighted_mean_dist_km"]).sum() / total_pop), 2)

    gov_merged = (
        gov.merge(spatial, on="gov_pcode", how="inner", suffixes=("", "_sp"))
        .sort_values("pop_weighted_mean_dist_km", ascending=False)
    )
    gov_list = [
        {
            "gov_pcode": str(r["gov_pcode"]),
            "governorate_en": str(r["governorate_en"]),
            "governorate_ar": str(r["governorate_ar"]),
            "region_en": str(r["region_en"]),
            "worldpop_2025_pop": int(round(float(r["worldpop_2025_pop"]))),
            "centers_total_count": int(r["centers_total_count"]),
            "centers_general_count": int(r["centers_general_count"]),
            "pop_weighted_mean_dist_km": round(float(r["pop_weighted_mean_dist_km"]), 2),
            "pct_pop_over_60km": round(float(r["pct_pop_over_60km"]), 1),
            "registry_coverage_status": str(r["registry_coverage_status"]),
        }
        for _, r in gov_merged.iterrows()
    ]

    return {
        "sex_filter": sex,
        "headline_kpis": {
            "year": int(agg_row["year"]),
            "sex_label": sex_label,
            "incidence_cases": int(agg_row["incidence_cases"]),
            "incidence_asr_world": round(float(agg_row["incidence_asr_world"]), 1),
            "mortality_cases": int(agg_row["mortality_cases"]),
            "mortality_asr_world": round(float(agg_row["mortality_asr_world"]), 1),
            "prev_5yr_cases": int(agg_row["prev_5yr_cases"]),
            "exploratory_mir": round(float(agg_row["mir"]), 4),
            "verified_active_centers": int(len(centers)),
            "governorates_with_published_registry": int((gov["registry_coverage_status"] == "Published_5Gov_Registry").sum()),
            "governorates_without_published_registry": int((gov["registry_coverage_status"] == "No_Published_Registry_Data").sum()),
        },
        "top_cancers": top_cancers,
        "spatial_access_summary": {
            "assigned_worldpop_2025_pop": int(round(total_pop)),
            "pop_weighted_mean_dist_km": w_mean,
            "pop_weighted_median_dist_km": round(float(nat_access.get("pop_weighted_median_dist_km", 15.80)), 2),
            "pop_weighted_p90_dist_km": round(float(nat_access.get("pop_weighted_p90_dist_km", 44.05)), 2),
            "pct_pop_within_30km": round(float(nat_access.get("pct_pop_within_30km", 78.57)), 2),
            "pop_over_60km": int(round(pop_over_60)),
            "pct_pop_over_60km": round((pop_over_60 / total_pop) * 100.0, 2),
            "pop_over_100km": int(round(pop_over_100)),
            "pct_pop_over_100km": round((pop_over_100 / total_pop) * 100.0, 2),
            "governorates_zero_local_general": int((spatial["centers_general_count"] == 0).sum()),
        },
        "governorate_accessibility": gov_list,
        "safety_benchmark": _load_safety_benchmark_summary(),
        "methodology_disclaimer": (
            "IARC GLOBOCAN 2024 figures are national statistical estimates only (never disaggregated to governorates). "
            "MIR is an exploratory descriptive proxy (not direct survival). Spatial distances are straight-line EPSG:32636 "
            "lower-bound geographic proximity proxies (not road travel time or clinical quality). "
            "Uncovered registry governorates are strictly NULL ('No_Published_Registry_Data'), never 0."
        ),
    }
