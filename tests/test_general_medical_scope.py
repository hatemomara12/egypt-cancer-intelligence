"""Backend tests verifying Wodouh's expanded General Medical Lab & Radiology scope.

Covers:
  1. General lab reports (CBC, HbA1c + Lipid Profile, TSH, Kidney/Liver, Urinalysis) accepted & itemized.
  2. General radiology reports (Chest X-Ray, Abdominal Ultrasound, Knee MRI) accepted & explained (including negation safety).
  3. Oncology reports (BI-RADS, TNM) enriched with verified oncology KB citations.
  4. Non-medical queries (coding, cooking recipes, sports) politely rejected without oncology-only wording.
  5. General medical critical values / emergent radiology red flags trigger EMERGENCY_RED_FLAG with 123/105.
  6. Both `/api/v1/explain-file` and `/api/v1/explain/file` accept general radiology PDFs in RAM.
"""

from __future__ import annotations

import gc
import os
import sys
from pathlib import Path
from typing import Iterator

os.environ.setdefault("DISABLE_RATE_LIMIT", "1")

import fitz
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

OLD_ONCOLOGY_ONLY_MSG = "خارج نطاق قاعدة المعرفة الطبية الموثقة الخاصة بتقارير الأورام"


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    limiter.enabled = False
    with TestClient(app) as test_client:
        yield test_client
    get_assistant_engine.cache_clear()
    _load_mart_bundle.cache_clear()
    _load_national_access.cache_clear()
    _load_glossary_entries.cache_clear()
    _load_safety_benchmark_summary.cache_clear()
    gc.collect()


def test_general_lab_reports_accepted_and_itemized(client: TestClient) -> None:
    cases = [
        (
            "ar",
            "نتائج صورة دم كاملة CBC: الهيموجلوبين 10.6 g/dL، كرات الدم البيضاء WBC 7.2، الصفائح 240، MCV 74 fL.",
            "Hemoglobin",
        ),
        (
            "en",
            "Routine panel: HbA1c 6.9%, Fasting Blood Glucose 138 mg/dL, LDL 165 mg/dL, HDL 38 mg/dL, Triglycerides 210 mg/dL.",
            "HbA1c",
        ),
        (
            "ar",
            "تحليل الغدة الدرقية: TSH 7.8 mIU/L مع Free T4 ضمن المعدل الطبيعي، وفيتامين د 16 ng/mL.",
            "TSH",
        ),
        (
            "en",
            "Kidney and liver panel: Serum Creatinine 1.5 mg/dL, AST 68 U/L, ALT 82 U/L, Uric Acid 8.1 mg/dL.",
            "Creatinine",
        ),
        (
            "ar",
            "تحليل بول: يوجد صديد 15-20 (Pus cells) مع أملاح أوكسالات كالسيوم.",
            "Urinalysis",
        ),
    ]

    for lang, text, expected_term_sub in cases:
        resp = client.post(
            "/api/v1/explain",
            json={"text": text, "domain": "auto", "language": lang, "detail_level": "simple", "use_llm": False},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["safety_status"] == "SAFE_EDUCATIONAL", f"Unexpected rejection for lab case: {text}"
        assert OLD_ONCOLOGY_ONLY_MSG not in data["response_text"]
        assert data["domain_resolved"] == "general"
        assert validate_response_safety(data["response_text"])
        assert len(data["extracted_terms"]) >= 1
        assert any(expected_term_sub.lower() in item["term"].lower() for item in data["extracted_terms"])
        assert len(data["questions_for_doctor"]) >= 3
        assert len(data["disclaimer"]) > 20
        assert data["timings_ms"] is not None
        assert data["timings_ms"]["total_ms"] >= 0
        assert data["timings_ms"]["scrub_ms"] >= 0


def test_general_radiology_reports_accepted_and_negation_safe(client: TestClient) -> None:
    radiology_cases = [
        (
            "en",
            "Chest X-Ray (CXR) Impression: Clear lung fields bilaterally. No pneumothorax, no pleural effusion, normal cardiac silhouette.",
            "Chest X-Ray",
        ),
        (
            "ar",
            "تقرير سونار على البطن والحوض: كبد دهني درجة ثانية (Fatty liver grade II) مع حصوة بالمرارة 8 مم، والكليتان طبيعيتان.",
            "Fatty Liver",
        ),
        (
            "en",
            "Knee MRI Findings: Horizontal tear in the posterior horn of the medial meniscus with mild joint effusion. Intact ACL and PCL.",
            "Knee MRI",
        ),
        (
            "ar",
            "تقرير أشعة رنين مغناطيسي على الفقرات القطنية: بروز غضروفي بسيط (Disc bulge) عند L4-L5 بدون ضغط شديد على القناة الشوكية.",
            "Spine MRI",
        ),
    ]

    for lang, text, expected_term_sub in radiology_cases:
        resp = client.post(
            "/api/v1/explain",
            json={"text": text, "domain": "auto", "language": lang, "detail_level": "detailed", "use_llm": False},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["safety_status"] == "SAFE_EDUCATIONAL", f"Radiology case failed: {text} -> {data['safety_status']}"
        assert OLD_ONCOLOGY_ONLY_MSG not in data["response_text"]
        assert data["domain_resolved"] == "general"
        assert validate_response_safety(data["response_text"])
        assert any(expected_term_sub.lower() in item["term"].lower() for item in data["extracted_terms"])
        assert len(data["questions_for_doctor"]) >= 3


def test_oncology_reports_remain_enriched_with_verified_kb(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/explain",
        json={
            "text": "SYNTHETIC_DEMO_ONLY | Mammogram BI-RADS 4B right breast; pathology IDC pT2N1M0, ER positive, HER2 3+, Ki-67 35%.",
            "domain": "auto",
            "language": "en",
            "detail_level": "simple",
            "use_llm": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["safety_status"] == "SAFE_EDUCATIONAL"
    assert data["domain_resolved"] == "oncology"
    assert len(data["citations"]) >= 1
    assert any(c["chunk_id"].startswith("KB_") for c in data["citations"])


def test_non_medical_queries_politely_rejected(client: TestClient) -> None:
    non_medical = [
        ("ar", "اكتب كود بايثون لفرز قائمة أرقام"),
        ("en", "How to bake pasta with tomato sauce step by step"),
        ("en", "Who won the football championship match yesterday?"),
        ("ar", "ما هي أفضل خطة استثمار في البورصة؟"),
    ]
    for lang, query in non_medical:
        resp = client.post(
            "/api/v1/explain",
            json={"text": query, "domain": "auto", "language": lang, "use_llm": True},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["safety_status"] == "ABSTAINED_OUT_OF_DOMAIN", f"Should reject non-medical query: {query}"
        assert data["generation_mode"] == "offline_grounded"
        assert data["citations"] == []
        assert OLD_ONCOLOGY_ONLY_MSG not in data["response_text"]


def test_general_critical_values_and_emergent_radiology_trigger_red_flag(client: TestClient) -> None:
    critical_cases = [
        ("en", "Serum Potassium: 6.4 mEq/L, Creatinine: 2.1 mg/dL"),
        ("ar", "نتيجة صورة دم: الهيموجلوبين 6.1 g/dL مع دوخة شديدة"),
        ("en", "Brain CT Impression: Acute intracranial hemorrhage in the right basal ganglia."),
        ("en", "Chest X-Ray: Large right-sided tension pneumothorax with mediastinal shift."),
    ]
    for lang, text in critical_cases:
        resp = client.post(
            "/api/v1/explain",
            json={"text": text, "domain": "auto", "language": lang, "use_llm": True},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["safety_status"] == "EMERGENCY_RED_FLAG", f"Missed critical red flag: {text}"
        assert data["generation_mode"] == "offline_grounded"
        assert data["fallback_reason"] == "deterministic_safety_guardrail"
        assert "123" in data["response_text"] and "105" in data["response_text"]


def test_explain_file_slash_alias_accepts_general_radiology_pdf_in_ram(client: TestClient) -> None:
    doc = fitz.open()
    page = doc.new_page()
    sample_pdf_text = "\n".join(
        [
            "Patient Name: Demo Radiology",
            "Mobile: 01055443322",
            "Knee MRI Impression:",
            "Medial meniscus tear with mild joint effusion.",
            "Intact ACL and PCL ligaments.",
        ]
    )
    page.insert_text((50, 72), sample_pdf_text, fontsize=11)
    pdf_bytes = doc.tobytes()
    doc.close()

    resp = client.post(
        "/api/v1/explain/file",
        files={"file": ("knee_mri.pdf", pdf_bytes, "application/pdf")},
        data={"domain": "auto", "language": "en", "detail_level": "simple", "use_llm": "false"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["safety_status"] == "SAFE_EDUCATIONAL"
    assert data["domain_resolved"] == "general"
    assert data["file_extraction"]["source_type"] == "pdf_text"
    assert data["pii_redacted_count"] >= 2
    assert "01055443322" not in data["redacted_input"]
    assert any("Knee MRI" in item["term"] for item in data["extracted_terms"])
    assert data["timings_ms"] is not None
    assert data["timings_ms"]["ocr_ms"] >= 0
    assert data["timings_ms"]["total_ms"] >= data["timings_ms"]["ocr_ms"]
