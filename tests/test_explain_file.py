"""Offline in-memory tests for `POST /api/v1/explain-file` (Zero disk fixtures, Zero real PHI).

Generates all PDFs and PNG images dynamically in RAM (`fitz` & `Pillow`) to verify:
  1. Digital PDF with fake Egyptian PII + LDL/HbA1c -> 200, `pdf_text`, >=2 PII redacted, 0 leaks, CARDIOMETABOLIC_OVERLAP
  2. Printed PNG image -> 200, `image_ocr`, non-empty explanation & clinic-ready Doctor Visit Summary
  3. Magic-byte spoofing (`report.pdf` with plain text) -> 415
  4. Oversized payload (> 5 MB) -> 413
  5. Blank unreadable white PNG -> 422 with helpful bilingual guidance
"""

from __future__ import annotations

import gc
import io
import json
import os
import sys
from pathlib import Path
from typing import Iterator

os.environ.setdefault("DISABLE_RATE_LIMIT", "1")

if sys.platform == "win32" and hasattr(os, "add_dll_directory"):
    for _dll_dir in (Path(sys.executable).resolve().parent, Path(sys.prefix).resolve()):
        if _dll_dir.is_dir():
            os.add_dll_directory(str(_dll_dir))

import fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.main import app, limiter  # noqa: E402
from backend.services.file_extractor import MAX_FILE_BYTES  # noqa: E402


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    limiter.enabled = False
    with TestClient(app) as test_client:
        yield test_client
    gc.collect()


def _make_digital_pdf_bytes(lines: list[str]) -> bytes:
    doc = fitz.open()
    try:
        page = doc.new_page(width=595, height=842)
        y = 72
        for line in lines:
            page.insert_text((50, y), line, fontsize=12)
            y += 22
        return doc.tobytes()
    finally:
        doc.close()


def _make_printed_png_bytes(lines: list[str], blank: bool = False) -> bytes:
    img = Image.new("RGB", (1100, 380), color=(255, 255, 255))
    buf = io.BytesIO()
    try:
        if not blank:
            draw = ImageDraw.Draw(img)
            try:
                font = ImageFont.load_default(size=34)
            except TypeError:
                font = ImageFont.load_default()
            y = 50
            for line in lines:
                draw.text((48, y), line, fill=(0, 0, 0), font=font)
                y += 68
        img.save(buf, format="PNG")
        return buf.getvalue()
    finally:
        img.close()
        buf.close()


def test_explain_file_digital_pdf_pii_zero_leak_and_combined_risk(client: TestClient) -> None:
    pdf_bytes = _make_digital_pdf_bytes(
        [
            "SYNTHETIC_DEMO_ONLY - Laboratory Report",
            "Patient Name: Tarek Hassan Mansour",
            "National ID: 28807150103456",
            "Mobile: 01023456789",
            "Email: tarek.demo@example.com",
            "Lipid Profile & Blood Sugar Summary:",
            "Total Cholesterol: 255 mg/dL",
            "LDL Cholesterol: 185 mg/dL",
            "HbA1c: 7.4%",
            "Fasting Blood Glucose: 148 mg/dL",
        ]
    )

    resp = client.post(
        "/api/v1/explain-file",
        files={"file": ("synthetic_lab.pdf", pdf_bytes, "application/pdf")},
        data={"domain": "auto", "language": "ar", "detail_level": "simple", "use_llm": "false"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["file_extraction"]["source_type"] == "pdf_text"
    assert data["file_extraction"]["pages_processed"] == 1
    assert data["file_extraction"]["extracted_char_count"] > 50
    assert data["safety_status"] == "SAFE_EDUCATIONAL"
    assert data["pii_redacted_count"] >= 3

    # Verify ZERO raw PII leaks anywhere in the serialized response JSON
    serialized = json.dumps(data, ensure_ascii=False)
    for raw_pii in ("Tarek Hassan Mansour", "28807150103456", "01023456789", "tarek.demo@example.com"):
        assert raw_pii not in serialized, f"PII leaked in /api/v1/explain-file response: {raw_pii}"

    pattern_ids = [g["pattern_id"] for g in data["combined_guidance"]]
    assert "CARDIOMETABOLIC_OVERLAP" in pattern_ids
    assert len(data["doctor_visit_summary"]["questions_for_doctor"]) >= 2


def test_explain_file_png_image_ocr_in_ram(client: TestClient) -> None:
    png_bytes = _make_printed_png_bytes(
        [
            "SYNTHETIC LAB SUMMARY",
            "AST 98 U/L",
            "ALT 112 U/L",
            "LDL 170 mg/dL",
        ]
    )

    resp = client.post(
        "/api/v1/explain-file",
        files={"file": ("lab_scan.png", png_bytes, "image/png")},
        data={"domain": "general", "language": "en", "detail_level": "simple", "use_llm": "false"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["file_extraction"]["source_type"] == "image_ocr"
    assert data["file_extraction"]["pages_processed"] == 1
    assert data["safety_status"] == "SAFE_EDUCATIONAL"
    assert len(data["response_text"].strip()) > 30
    assert len(data["doctor_visit_summary"]["questions_for_doctor"]) >= 2


def test_explain_file_rejects_magic_byte_spoofing(client: TestClient) -> None:
    fake_pdf = b"This is plain text pretending to be a PDF report, not real %PDF magic bytes."
    resp = client.post(
        "/api/v1/explain-file",
        files={"file": ("report.pdf", fake_pdf, "application/pdf")},
        data={"language": "en", "use_llm": "false"},
    )
    assert resp.status_code in {400, 415}


def test_explain_file_rejects_oversized_payload(client: TestClient) -> None:
    oversized = b"%PDF-1.4\n" + (b"0" * (MAX_FILE_BYTES + 1024))
    resp = client.post(
        "/api/v1/explain-file",
        files={"file": ("huge.pdf", oversized, "application/pdf")},
        data={"language": "en", "use_llm": "false"},
    )
    assert resp.status_code == 413


def test_explain_file_rejects_blank_unreadable_image_with_bilingual_guidance(client: TestClient) -> None:
    blank_png = _make_printed_png_bytes([], blank=True)

    resp_ar = client.post(
        "/api/v1/explain-file",
        files={"file": ("blank.png", blank_png, "image/png")},
        data={"language": "ar", "use_llm": "false"},
    )
    assert resp_ar.status_code == 422
    assert "صورة أوضح" in resp_ar.json()["detail"]

    resp_en = client.post(
        "/api/v1/explain-file",
        files={"file": ("blank.png", blank_png, "image/png")},
        data={"language": "en", "use_llm": "false"},
    )
    assert resp_en.status_code == 422
    assert "clearer" in resp_en.json()["detail"].lower()
