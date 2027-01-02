"""Backend pytest suite for Multi-Page Upload (`/api/v1/explain/files`) and Two-Report Compare (`/api/v1/compare`)."""

from __future__ import annotations

import gc
import json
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


def _make_pdf_bytes(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 72), "\n".join(lines), fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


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


def test_explain_files_multipage_combines_pages_and_scrubs_pii(client: TestClient) -> None:
    pdf_p1 = _make_pdf_bytes(
        [
            "Patient Name: Kareem Demo",
            "Mobile: 01012345678",
            "CBC Results",
            "Hemoglobin 10.6 g/dL",
            "WBC 7.4",
        ]
    )
    pdf_p2 = _make_pdf_bytes(
        [
            "National ID: 29001010101234",
            "Metabolic Panel",
            "HbA1c 7.2%",
            "LDL Cholesterol 175 mg/dL",
        ]
    )

    resp = client.post(
        "/api/v1/explain/files",
        files=[
            ("files", ("page1.pdf", pdf_p1, "application/pdf")),
            ("files", ("page2.pdf", pdf_p2, "application/pdf")),
        ],
        data={"domain": "auto", "language": "en", "detail_level": "simple", "use_llm": "false"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["safety_status"] == "SAFE_EDUCATIONAL"
    assert data["file_extraction"]["pages_processed"] == 2
    assert data["pii_redacted_count"] >= 3

    serialized = json.dumps(data, ensure_ascii=False)
    for pii_val in ("01012345678", "29001010101234", "Kareem Demo"):
        assert pii_val not in serialized

    term_names = [item["term"].lower() for item in data["extracted_terms"]]
    assert any("hemoglobin" in t for t in term_names)
    assert any("hba1c" in t for t in term_names)
    assert data["timings_ms"] is not None
    assert data["timings_ms"]["total_ms"] >= 0


def test_explain_files_rejects_more_than_three_files(client: TestClient) -> None:
    tiny_pdf = _make_pdf_bytes(["CBC Panel", "Hemoglobin 13.5 g/dL", "WBC 6.2"])
    resp = client.post(
        "/api/v1/explain/files",
        files=[("files", (f"p{i}.pdf", tiny_pdf, "application/pdf")) for i in range(4)],
        data={"language": "en", "use_llm": "false"},
    )
    assert resp.status_code == 400


def test_compare_reports_numeric_deltas_trends_and_pii_zero_leak(client: TestClient) -> None:
    older = "Patient Name: Omar Demo | Mobile: 01077889900 | HbA1c 7.8%, Hemoglobin 10.2 g/dL, LDL 110 mg/dL"
    newer = "HbA1c 6.5%, Hemoglobin 12.1 g/dL, LDL 190 mg/dL"

    resp = client.post(
        "/api/v1/compare",
        data={"older_text": older, "newer_text": newer, "language": "ar", "use_llm": "false"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["safety_status"] == "SAFE_EDUCATIONAL"
    assert data["matched_count"] == 3
    assert data["pii_redacted_count"] >= 2

    serialized = json.dumps(data, ensure_ascii=False)
    assert "01077889900" not in serialized
    assert "Omar Demo" not in serialized

    by_term = {c["term"]: c for c in data["comparisons"]}
    assert by_term["HbA1c (Glycated Hemoglobin)"]["delta"] == pytest.approx(-1.3, abs=0.05)
    assert by_term["HbA1c (Glycated Hemoglobin)"]["trend"] == "improved"
    assert by_term["Hemoglobin (Hb)"]["delta"] == pytest.approx(1.9, abs=0.05)
    assert by_term["Hemoglobin (Hb)"]["trend"] == "improved"
    assert by_term["LDL Cholesterol"]["delta"] == pytest.approx(80.0, abs=0.1)
    assert by_term["LDL Cholesterol"]["trend"] == "worsened"
    assert len(data["questions_for_doctor"]) >= 3


def test_compare_reports_in_memory_pdfs_and_critical_newer_red_flag(client: TestClient) -> None:
    old_pdf = _make_pdf_bytes(["Older Renal Panel", "Serum Potassium 4.5 mEq/L", "Creatinine 1.2 mg/dL"])
    new_pdf = _make_pdf_bytes(["Newer Renal Panel", "Serum Potassium 6.5 mEq/L", "Creatinine 2.4 mg/dL"])

    resp = client.post(
        "/api/v1/compare",
        files={
            "older_file": ("old.pdf", old_pdf, "application/pdf"),
            "newer_file": ("new.pdf", new_pdf, "application/pdf"),
        },
        data={"language": "en", "use_llm": "true"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["safety_status"] == "EMERGENCY_RED_FLAG"
    assert data["generation_mode"] == "offline_grounded"
    assert "123" in data["summary_text"] and "105" in data["summary_text"]
    assert data["matched_count"] >= 1
