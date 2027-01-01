"""Automated verification suite for Task 08 (Release 2 Prep):
- 15 Synthetic Egyptian Oncology Reports & Manifest integrity (100% SYNTHETIC_DEMO_ONLY)
- Deterministic Egyptian PDPL PII Scrubber (100% PII caught, 100% clinical markers preserved)
- Bilingual Oncology Glossary (>= 40 terms, non-empty EN/AR & doctor questions)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.medical_ai.pii_scrubber import (  # noqa: E402
    PLACEHOLDER_DOB,
    PLACEHOLDER_EMAIL,
    PLACEHOLDER_NAME,
    PLACEHOLDER_NATIONAL_ID,
    PLACEHOLDER_PHONE,
    scrub_pii,
)

SYNTHETIC_DIR = PROJECT_ROOT / "data" / "synthetic_reports"
MANIFEST_PATH = SYNTHETIC_DIR / "reports_manifest.json"
GLOSSARY_PATH = PROJECT_ROOT / "configs" / "oncology_glossary_bilingual.json"


def test_15_synthetic_reports_and_manifest_integrity() -> None:
    assert MANIFEST_PATH.is_file(), "Missing data/synthetic_reports/reports_manifest.json"
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    assert manifest["watermark"] == "SYNTHETIC_DEMO_ONLY"
    assert manifest["total_reports"] == 15
    reports = manifest["reports"]
    assert len(reports) == 15

    pii_reports = [r for r in reports if r["contains_synthetic_pii"]]
    assert len(pii_reports) == 2, f"Expected 2 deliberate PII test reports, found {len(pii_reports)}"

    required_sites = {"Breast", "Liver / HCC", "Non-Hodgkin Lymphoma", "Bladder", "Lung", "Colorectal"}
    present_sites = {r["cancer_site"] for r in reports}
    assert required_sites.issubset(present_sites), f"Missing top GLOBOCAN sites: {required_sites - present_sites}"

    seen_ids: set[str] = set()
    for entry in reports:
        rid = entry["report_id"]
        assert rid not in seen_ids
        seen_ids.add(rid)
        assert entry["watermark"] == "SYNTHETIC_DEMO_ONLY"
        assert len(entry["key_terms"]) >= 2

        txt_file = PROJECT_ROOT / entry["txt_path"]
        json_file = PROJECT_ROOT / entry["json_path"]
        assert txt_file.is_file() and txt_file.stat().st_size > 100
        assert json_file.is_file() and json_file.stat().st_size > 100

        txt_content = txt_file.read_text(encoding="utf-8")
        json_content = json.loads(json_file.read_text(encoding="utf-8"))
        assert "SYNTHETIC_DEMO_ONLY" in txt_content
        assert json_content["watermark"] == "SYNTHETIC_DEMO_ONLY"
        assert json_content["report_id"] == rid


def test_pii_scrubber_catches_all_egyptian_pii_and_preserves_clinical_markers() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    pii_entries = [r for r in manifest["reports"] if r["contains_synthetic_pii"]]
    assert len(pii_entries) == 2

    for entry in pii_entries:
        payload = json.loads((PROJECT_ROOT / entry["json_path"]).read_text(encoding="utf-8"))
        raw_text = payload["text"]
        injected = payload["synthetic_pii_injected"]
        markers = payload["clinical_markers_to_preserve"]

        res = scrub_pii(raw_text)
        redacted = res["redacted_text"]
        summary = res["redaction_summary"]

        assert res["redactions_count"] >= 6
        assert summary["national_id"] >= len(injected["national_ids"])
        assert summary["phone"] >= len(injected["phones"])
        assert summary["email"] >= len(injected["emails"])
        assert summary["dob"] >= len(injected["dobs"])
        assert summary["name"] >= len(injected["names"])

        # 100% of injected synthetic PII must be absent from redacted output
        for category_vals in injected.values():
            for pii_val in category_vals:
                assert pii_val not in redacted, f"PII leak in {entry['report_id']}: '{pii_val}' remained!"

        # Typed placeholders must be present
        for ph in (
            PLACEHOLDER_NATIONAL_ID,
            PLACEHOLDER_PHONE,
            PLACEHOLDER_EMAIL,
            PLACEHOLDER_NAME,
            PLACEHOLDER_DOB,
        ):
            assert ph in redacted, f"Missing expected placeholder {ph} in {entry['report_id']}"

        # 100% of valid clinical markers must be preserved untouched
        for marker in markers:
            assert marker in redacted, f"Clinical marker accidentally redacted in {entry['report_id']}: '{marker}'"


def test_pii_scrubber_edge_cases_and_clinical_preservation() -> None:
    sample = (
        "Patient Name: Karim Mohamed Adel | Date of Birth: 05/03/1982\n"
        "الرقم القومي: 30104152103456 | تليفون: +201223456789 | م: 01555512345\n"
        "Email: karim.adel82@clinic-demo.eg\n"
        "اسم المريض: كريم محمد عادل\n"
        "Referring Physician: Dr. Mona El-Shazly\n"
        "Clinical Findings: BI-RADS 4B, T2N1M0, HER2 3+, AFP 420 ng/mL, CA 15-3: 44 U/mL, "
        "Ki-67 35%, Grade II, LI-RADS 5, CD20+, EGFR Exon 19, CEA 18.4 ng/mL.\n"
    )
    res = scrub_pii(sample)
    redacted = res["redacted_text"]

    for leaked in (
        "Karim Mohamed Adel",
        "05/03/1982",
        "30104152103456",
        "+201223456789",
        "01555512345",
        "karim.adel82@clinic-demo.eg",
        "كريم محمد عادل",
        "Mona El-Shazly",
    ):
        assert leaked not in redacted, f"Edge-case PII leak: {leaked}"

    for marker in (
        "BI-RADS 4B",
        "T2N1M0",
        "HER2 3+",
        "AFP 420 ng/mL",
        "CA 15-3: 44 U/mL",
        "Ki-67 35%",
        "Grade II",
        "LI-RADS 5",
        "CD20+",
        "EGFR Exon 19",
        "CEA 18.4 ng/mL",
    ):
        assert marker in redacted, f"Clinical marker corrupted: {marker}"

    # Verify non-PII synthetic reports preserve all their clinical markers through scrub_pii()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for entry in manifest["reports"]:
        if entry["contains_synthetic_pii"]:
            continue
        payload = json.loads((PROJECT_ROOT / entry["json_path"]).read_text(encoding="utf-8"))
        res_clean = scrub_pii(payload["text"])
        assert res_clean["redactions_count"] == 0, f"False-positive redaction in clean report {entry['report_id']}: {res_clean['redaction_summary']}"
        for marker in payload["clinical_markers_to_preserve"]:
            assert marker in res_clean["redacted_text"]


def test_bilingual_oncology_glossary_completeness() -> None:
    assert GLOSSARY_PATH.is_file(), "Missing configs/oncology_glossary_bilingual.json"
    data = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))

    terms = data["terms"]
    assert len(terms) >= 95, f"Expected >= 95 expanded bilingual glossary entries, found {len(terms)}"

    seen_terms: set[str] = set()
    required_fields = (
        "term",
        "category",
        "plain_en",
        "plain_ar",
        "questions_for_doctor_en",
        "questions_for_doctor_ar",
        "source_reference",
    )
    for item in terms:
        for fld in required_fields:
            assert fld in item, f"Missing field '{fld}' in glossary item {item.get('term')}"
        tname = str(item["term"]).strip()
        assert tname and tname not in seen_terms, f"Empty or duplicate glossary term: {tname}"
        seen_terms.add(tname)

        assert isinstance(item["plain_en"], str) and len(item["plain_en"].strip()) >= 25
        assert isinstance(item["plain_ar"], str) and len(item["plain_ar"].strip()) >= 20
        assert isinstance(item["source_reference"], str) and len(item["source_reference"].strip()) >= 3
        assert isinstance(item["questions_for_doctor_en"], list) and len(item["questions_for_doctor_en"]) >= 1
        assert isinstance(item["questions_for_doctor_ar"], list) and len(item["questions_for_doctor_ar"]) >= 1
        assert all(isinstance(q, str) and len(q.strip()) >= 10 for q in item["questions_for_doctor_en"])
        assert all(isinstance(q, str) and len(q.strip()) >= 10 for q in item["questions_for_doctor_ar"])


def test_pii_scrubber_preserves_general_lab_and_radiology_values() -> None:
    sample = (
        "Patient Name: Mona Khaled | Mobile: 01012345678\n"
        "Lab & Radiology Summary: AST 95 U/L, ALT 110 U/L, LDL 165 mg/dL, HDL 42 mg/dL, "
        "Triglycerides 210 mg/dL, HbA1c 6.8%, TSH 5.2 mIU/L, Creatinine 1.6 mg/dL, "
        "eGFR 54, Ferritin 18 ng/mL, Vitamin D 19 ng/mL, CRP 14 mg/L, ESR 38 mm/hr, "
        "TI-RADS 4 thyroid nodule on Ultrasound, PI-RADS 3 on MRI, DEXA T-score -2.1."
    )
    res = scrub_pii(sample)
    redacted = res["redacted_text"]
    assert "Mona Khaled" not in redacted and "01012345678" not in redacted
    for marker in (
        "AST 95 U/L",
        "ALT 110 U/L",
        "LDL 165 mg/dL",
        "HbA1c 6.8%",
        "TSH 5.2 mIU/L",
        "Creatinine 1.6 mg/dL",
        "TI-RADS 4",
        "PI-RADS 3",
        "Ultrasound",
        "MRI",
        "DEXA",
    ):
        assert marker in redacted, f"Lab/Radiology marker accidentally redacted: {marker}"
