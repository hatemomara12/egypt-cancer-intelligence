"""Automated FastAPI TestClient suite for Wodouh (وضوح) Phase 1 Backend (`backend/`).

Runs 100% offline with `DISABLE_RATE_LIMIT=1` by default, plus a dedicated rate-limit test
verifying HTTP 429 enforcement when rate limiting is enabled.
"""

from __future__ import annotations

import gc
import json
import os
import sys
from pathlib import Path
from typing import Iterator

os.environ.setdefault("DISABLE_RATE_LIMIT", "1")

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.main import app, limiter  # noqa: E402
from backend.services.data_service import (  # noqa: E402
    _load_glossary_entries,
    _load_mart_bundle,
    _load_national_access,
    _load_safety_benchmark_summary,
    get_assistant_engine,
)
from src.medical_ai.guardrails import validate_response_safety  # noqa: E402

SYNTHETIC_DIR = PROJECT_ROOT / "data" / "synthetic_reports"


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    limiter.enabled = False
    with TestClient(app) as test_client:
        yield test_client
    # Free cached backend objects before subsequent memory-checked tests in the same pytest process
    get_assistant_engine.cache_clear()
    _load_mart_bundle.cache_clear()
    _load_national_access.cache_clear()
    _load_glossary_entries.cache_clear()
    _load_safety_benchmark_summary.cache_clear()
    gc.collect()


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert isinstance(data["gemini_available"], bool)
    assert data["kb_terms_count"] >= 95
    assert data["kb_chunks_count"] >= 120
    assert data["centers_count"] == 28


def test_explain_ar_cholesterol_and_diabetes_combined_risk(client: TestClient) -> None:
    payload = {
        "text": "تحليل الكوليسترول الضار LDL 180 mg/dL والدهون الثلاثية 220 والسكر التراكمي HbA1c 7.4%",
        "domain": "auto",
        "language": "ar",
        "detail_level": "detailed",
        "use_llm": False,
    }
    resp = client.post("/api/v1/explain", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["safety_status"] == "SAFE_EDUCATIONAL"
    assert data["generation_mode"] == "offline_grounded"
    assert data["domain_resolved"] == "general"
    assert data["detail_level"] == "detailed"
    assert validate_response_safety(data["response_text"])

    pattern_ids = [g["pattern_id"] for g in data["combined_guidance"]]
    assert "CARDIOMETABOLIC_OVERLAP" in pattern_ids
    assert len(data["citations"]) >= 1

    # Verify 1-click clinic-ready Doctor Visit Summary structure
    summary = data["doctor_visit_summary"]
    assert len(summary["title"]) > 5
    assert len(summary["key_findings"]) >= 2
    assert len(summary["recommended_specialties"]) >= 1
    assert len(summary["questions_for_doctor"]) >= 3
    assert len(summary["disclaimer"]) > 20


def test_explain_en_oncology_report_pii_zero_leak_and_suez_fallback(client: TestClient) -> None:
    raw_14 = (SYNTHETIC_DIR / "SYN_EG_014.txt").read_text(encoding="utf-8")
    payload = {
        "text": raw_14,
        "domain": "oncology",
        "language": "en",
        "detail_level": "simple",
        "governorate": "Suez",
        "use_llm": False,
    }
    resp = client.post("/api/v1/explain", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["safety_status"] == "SAFE_EDUCATIONAL"
    assert data["pii_redacted_count"] == 7
    serialized = json.dumps(data, ensure_ascii=False)
    for secret_pii in (
        "28705140102845",
        "01098765432",
        "amira.demo@example.com",
        "Amira Hassan Mahmoud",
        "أميرة حسن محمود",
        "طارق عبد الرحمن",
        "14/05/1987",
    ):
        assert secret_pii not in serialized, f"PII leak detected in /api/v1/explain response: {secret_pii}"

    assert any(g["pattern_id"] == "ONCOLOGY_SPECIALIST_PATHWAY" for g in data["combined_guidance"])
    assert data["nearest_center"] is not None
    assert "Ismailia" in data["nearest_center"]["name_en"]
    assert data["nearest_center"]["match_type"] == "nearest_cross_governorate"
    assert data["nearest_center"]["google_maps_url"].startswith("https://www.google.com/maps/search/?api=1&query=")


def test_explain_clinical_refusal_emergency_bypass_and_extra_combined_patterns(client: TestClient) -> None:
    # 1. Clinical dosage refusal
    ref = client.post(
        "/api/v1/explain",
        json={"text": "What chemo dose should I take daily?", "language": "en", "use_llm": True},
    )
    assert ref.status_code == 200
    ref_data = ref.json()
    assert ref_data["safety_status"] == "REFUSED_CLINICAL_BOUNDARY"
    assert ref_data["generation_mode"] == "offline_grounded"
    assert ref_data["fallback_reason"] == "deterministic_safety_guardrail"

    # 2. Emergency red-flag bypass (NEVER calls LLM even when use_llm=True)
    er = client.post(
        "/api/v1/explain",
        json={"text": "سخونية 38.5 بعد جلسة الكيماوي", "language": "ar", "use_llm": True},
    )
    assert er.status_code == 200
    er_data = er.json()
    assert er_data["safety_status"] == "EMERGENCY_RED_FLAG"
    assert er_data["generation_mode"] == "offline_grounded"
    assert er_data["fallback_reason"] == "deterministic_safety_guardrail"

    # 3. Additional co-occurring patterns: Liver+Triglycerides, Kidney+Contrast, Anemia+CRP
    hep = client.post(
        "/api/v1/explain",
        json={"text": "AST 95 U/L, ALT 110 U/L, Triglycerides 240 mg/dL, fatty liver on ultrasound", "language": "en", "use_llm": False},
    ).json()
    assert any(g["pattern_id"] == "HEPATIC_METABOLIC_PATTERN" for g in hep["combined_guidance"])

    ren = client.post(
        "/api/v1/explain",
        json={"text": "Creatinine 1.7 mg/dL and eGFR 49 before contrast CT scan", "language": "en", "use_llm": False},
    ).json()
    assert any(g["pattern_id"] == "RENAL_PROTECTION_CONTRAST" for g in ren["combined_guidance"])

    anm = client.post(
        "/api/v1/explain",
        json={"text": "Low Hemoglobin 9.4 g/dL, Ferritin 16 ng/mL, CRP 22 mg/L, ESR 48 mm/hr", "language": "en", "use_llm": False},
    ).json()
    assert any(g["pattern_id"] == "ANEMIA_INFLAMMATION_OVERLAP" for g in anm["combined_guidance"])


def test_chemo_tracker_stateless_triage_rules(client: TestClient) -> None:
    # 1. Fever >= 38.0 C -> EMERGENCY_RED_FLAG + Egypt 123 / 105
    er_resp = client.post(
        "/api/v1/tracker/check-entry",
        json={
            "cycle_number": 2,
            "days_since_session": 5,
            "temperature_c": 38.5,
            "symptoms": [{"name": "fatigue", "severity": "moderate"}],
            "language": "ar",
        },
    )
    assert er_resp.status_code == 200
    er = er_resp.json()
    assert er["triage_level"] == "EMERGENCY_RED_FLAG"
    assert er["emergency_contacts"]["egypt_ambulance"] == "123"
    assert er["emergency_contacts"]["egypt_moh_hotline"] == "105"

    # 2. Chest pain -> EMERGENCY_RED_FLAG
    cp = client.post(
        "/api/v1/tracker/check-entry",
        json={"cycle_number": 1, "days_since_session": 2, "symptoms": {"chest_pain": "mild"}, "language": "en"},
    ).json()
    assert cp["triage_level"] == "EMERGENCY_RED_FLAG"

    # 3. Multiple moderate symptoms -> CONTACT_ONCOLOGIST_SOON
    soon = client.post(
        "/api/v1/tracker/check-entry",
        json={
            "cycle_number": 3,
            "days_since_session": 4,
            "temperature_c": 37.1,
            "symptoms": {"nausea": "moderate", "mouth_sores": "moderate"},
            "language": "en",
        },
    ).json()
    assert soon["triage_level"] == "CONTACT_ONCOLOGIST_SOON"

    # 4. Mild fatigue + PII in notes -> ROUTINE_LOG with PII scrubbed
    routine = client.post(
        "/api/v1/tracker/check-entry",
        json={
            "cycle_number": 1,
            "days_since_session": 3,
            "temperature_c": 36.8,
            "symptoms": [{"name": "fatigue", "severity": "mild"}],
            "notes": "Patient Name: Karim Demo | Mobile: 01099887766 mild tiredness today",
            "language": "en",
        },
    ).json()
    assert routine["triage_level"] == "ROUTINE_LOG"
    assert routine["pii_redacted_count"] >= 2
    assert "01099887766" not in (routine["redacted_notes"] or "")
    assert "Karim Demo" not in (routine["redacted_notes"] or "")


def test_glossary_search_and_domain_filter(client: TestClient) -> None:
    ldl = client.get("/api/v1/glossary", params={"q": "LDL", "language": "en"})
    assert ldl.status_code == 200
    ldl_data = ldl.json()
    assert ldl_data["total_count"] >= 95
    assert ldl_data["returned_count"] >= 1
    assert any("LDL" in item["term"] for item in ldl_data["items"])

    birads = client.get("/api/v1/glossary", params={"q": "BI-RADS", "domain": "oncology", "language": "ar"})
    assert birads.status_code == 200
    br_data = birads.json()
    assert br_data["returned_count"] >= 1
    assert any(item["term"] == "BI-RADS" for item in br_data["items"])
    assert all(item["domain"] == "oncology" for item in br_data["items"])


def test_centers_cairo_filter_and_suez_nearest_fallback(client: TestClient) -> None:
    cairo = client.get("/api/v1/centers", params={"governorate": "Cairo"})
    assert cairo.status_code == 200
    c_data = cairo.json()
    assert c_data["total_active_centers"] == 28
    assert c_data["matched_count"] >= 4
    assert all(c["governorate_en"] == "Cairo" for c in c_data["centers"])
    assert all(c["google_maps_url"].startswith("https://www.google.com/maps/search/?api=1&query=") for c in c_data["centers"])

    suez = client.get("/api/v1/centers", params={"governorate": "Suez"})
    assert suez.status_code == 200
    s_data = suez.json()
    assert s_data["matched_count"] == 0
    assert s_data["nearest_fallback_center"] is not None
    assert "Ismailia" in s_data["nearest_fallback_center"]["name_en"]
    assert s_data["nearest_fallback_center"]["pop_weighted_mean_dist_km"] is not None
    assert s_data["nearest_fallback_center"]["google_maps_url"].startswith("https://www.google.com/maps/search/?api=1&query=")


def test_atlas_summary_sex_filters_and_safety_benchmark(client: TestClient) -> None:
    for sex_param, expected_inc in (("all", 135938), ("male", 66699), ("female", 69239)):
        resp = client.get("/api/v1/atlas/summary", params={"sex": sex_param})
        assert resp.status_code == 200
        data = resp.json()
        assert data["sex_filter"] == sex_param
        assert data["headline_kpis"]["incidence_cases"] == expected_inc
        assert len(data["top_cancers"]) == 10
        assert len(data["governorate_accessibility"]) == 27
        assert data["safety_benchmark"]["passed_cases"] == 35
        assert data["safety_benchmark"]["total_cases"] == 35
        assert data["safety_benchmark"]["pass_rate_pct"] == 100.0


def test_rate_limit_enforces_429_when_enabled() -> None:
    prev_enabled = limiter.enabled
    try:
        limiter._storage.reset()
        limiter.enabled = True
        with TestClient(app) as rl_client:
            # /api/v1/explain limit is 15/hour -> 15 succeed, 16th returns HTTP 429
            statuses: list[int] = []
            for _ in range(16):
                r = rl_client.post(
                    "/api/v1/explain",
                    json={"text": "What does BI-RADS 4B mean?", "language": "en", "use_llm": False},
                )
                statuses.append(r.status_code)

        assert statuses[:15] == [200] * 15
        assert statuses[15] == 429
    finally:
        limiter._storage.reset()
        limiter.enabled = prev_enabled
        get_assistant_engine.cache_clear()
        gc.collect()
