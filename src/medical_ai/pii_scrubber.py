"""Deterministic Egyptian PDPL PII Scrubber (English & Arabic Oncology Reports).

Privacy-by-Design utility that deterministically redacts direct personal identifiers
BEFORE any text reaches a clinical term parser or LLM:
  - Egyptian National IDs (14-digit format starting with 2 or 3, ASCII or Arabic-Indic digits)
  - Egyptian phone numbers (+20 / 0020 / 010 / 011 / 012 / 015 mobile & labeled landlines)
  - Email addresses
  - Dates of Birth (English & Arabic DOB headers)
  - Patient and Physician names (English & Arabic report headers + Dr./Prof./أ.د. signatures)

Strictly preserves clinical markers (e.g., BI-RADS 4B, T2N1M0, HER2 3+, AFP 420 ng/mL,
CA 15-3, Ki-67 35%, Grade II, LI-RADS 5, CD20+, EGFR, CEA).
"""

from __future__ import annotations

import re
from typing import Any

PLACEHOLDER_NATIONAL_ID = "[REDACTED_NATIONAL_ID]"
PLACEHOLDER_PHONE = "[REDACTED_PHONE]"
PLACEHOLDER_EMAIL = "[REDACTED_EMAIL]"
PLACEHOLDER_NAME = "[REDACTED_NAME]"
PLACEHOLDER_DOB = "[REDACTED_DOB]"

# 1. Email addresses
_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
)

# 2. Egyptian National IDs (14 digits starting with 2 or 3; valid YYMMDD date structure)
# Matches plain 14 digits, optionally separated by spaces/hyphens, in ASCII or Arabic-Indic digits.
_EGYPT_NID_ASCII_RE = re.compile(
    r"(?<![\dA-Za-z])[23][\s\-]?\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])[\s\-]?\d{2}[\s\-]?\d{5}(?!\d)"
)
_EGYPT_NID_AR_RE = re.compile(
    r"(?<![\d٠-٩])[٢٣][\s\-]?[٠-٩]{2}(?:٠[١-٩]|١[٠-٢])(?:٠[١-٩]|[١٢][٠-٩]|٣[٠١])[\s\-]?[٠-٩]{2}[\s\-]?[٠-٩]{5}(?![\d٠-٩])"
)
# Also catch any 14-digit ID explicitly preceded by a National ID label
_LABELED_NID_RE = re.compile(
    r"((?:National\s*ID|Egyptian\s*ID|NID|الرقم\s*القومي|رقم\s*قومي)\s*[:\-–]\s*)"
    r"([23٢٣][\d٠-٩\s\-]{12,16}[\d٠-٩])",
    flags=re.IGNORECASE,
)

# 3. Egyptian Mobile & Labeled Phone Numbers
# Mobile prefixes: 010, 011, 012, 015 with optional +20 / 0020 country code (ASCII or Arabic-Indic)
_EGYPT_MOBILE_ASCII_RE = re.compile(
    r"(?<!\d)(?:(?:\+|00)?20[\s\-\.]?0?|0)1[0125][\s\-\.]?\d{3,4}[\s\-\.]?\d{4,5}(?!\d)"
)
_EGYPT_MOBILE_AR_RE = re.compile(
    r"(?<![\d٠-٩])(?:(?:\+|٠٠)?٢٠[\s\-\.]?٠?|٠)١[٠١٢٥][\s\-\.]?[٠-٩]{3,4}[\s\-\.]?[٠-٩]{4,5}(?![\d٠-٩])"
)
# Labeled phone/landline (e.g., Tel: 02-23456789, تليفون: 02-27941234)
_LABELED_PHONE_RE = re.compile(
    r"((?:Phone|Mobile|Tel(?:ephone)?|Contact\s*No\.?|تليفون|هاتف|موبايل|جوال|رقم\s*الهاتف|رقم\s*التليفون)\s*[:\-–]\s*)"
    r"(\+?[\d٠-٩][\d٠-٩\s\-\.\(\)]{6,16}[\d٠-٩])",
    flags=re.IGNORECASE,
)

# 4. Dates of Birth (header-anchored so clinical exam/biopsy dates remain intact)
_DOB_EN_RE = re.compile(
    r"((?:Date\s+of\s+Birth|D\.?O\.?B\.?|Birth\s*Date)\s*[:\-–]\s*)"
    r"(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}|\d{4}[\/\-\.]\d{1,2}[\/\-\.]\d{1,2}|"
    r"[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})",
    flags=re.IGNORECASE,
)
_DOB_AR_RE = re.compile(
    r"((?:تاريخ\s+الميلاد|تاريخ\s+ميلاد)\s*[:\-–]\s*)"
    r"([\d٠-٩]{1,4}[\/\-\.][\d٠-٩]{1,2}[\/\-\.][\d٠-٩]{2,4})"
)

# 5. Patient & Physician Names (header-anchored EN & AR + signature Dr./Prof./أ.د.)
_NAME_STOP_EN = (
    r"(?=\s*(?:\||;|\r?\n|$|"
    r"(?:Age|Sex|Gender|DOB|D\.O\.B|Date\s+of\s+Birth|MRN|National\s*ID|NID|Mobile|Phone|Tel|Email|Date|Governorate)\s*[:\-–]))"
)
_NAME_HEADER_EN_RE = re.compile(
    r"((?:Patient(?:\s+Full)?\s+Name|Full\s+Name|Referred\s+By|Referring\s+(?:Physician|Doctor|Dr\.?)|"
    r"Attending\s+(?:Physician|Oncologist|Doctor)|Consultant(?:\s+Oncologist)?|"
    r"Pathologist|Radiologist|Reported\s+By|Signed\s+By|Reviewed\s+By|Ordering\s+Physician)\s*[:\-–]\s*)"
    r"([^\r\n|;]+?)" + _NAME_STOP_EN,
    flags=re.IGNORECASE,
)

_NAME_STOP_AR = (
    r"(?=\s*(?:\||;|،\s*(?:السن|العمر|النوع|الجنس|الرقم|تليفون|موبايل|تاريخ)|\r?\n|$|"
    r"(?:السن|العمر|النوع|الجنس|الرقم\s*القومي|تليفون|موبايل|هاتف|تاريخ\s*الميلاد|البريد)\s*[:\-–]))"
)
_NAME_HEADER_AR_RE = re.compile(
    r"((?:اسم\s+المريضة?|المريضة?|الاسم\s+بالكامل|اسم\s+الطبيب|الطبيب\s+المعالج|الطبيب\s+المحول|"
    r"استشاري\s+الأورام|استشاري\s+الأشعة|استشاري\s+الباثولوجي|توقيع\s+الطبيب|بواسطة)\s*[:\-–]\s*)"
    r"([^\r\n|;]+?)" + _NAME_STOP_AR,
)

# Standalone doctor titles in free text / signature lines (EN & AR)
_DOCTOR_SIG_EN_RE = re.compile(
    r"\b((?:Prof\.?\s*)?Dr\.?\s+)([A-Z][a-z]+(?:[\-\s][A-Z][a-zA-Z']+){1,3})\b"
)
_DOCTOR_SIG_AR_RE = re.compile(
    r"((?:أ\.?\s*د\.?|د\.)\s+)([\u0621-\u064A]+(?:\s+[\u0621-\u064A]+){1,3})"
)

# Guard against redacting our own placeholders or demo watermark tokens
_PROTECTED_TOKENS = {
    PLACEHOLDER_NATIONAL_ID,
    PLACEHOLDER_PHONE,
    PLACEHOLDER_EMAIL,
    PLACEHOLDER_NAME,
    PLACEHOLDER_DOB,
    "SYNTHETIC_DEMO_ONLY",
}


def _clean_mobile_digits(raw: str) -> str:
    trans = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    return re.sub(r"\D", "", raw.translate(trans))


def _is_valid_egypt_mobile(raw: str) -> bool:
    digits = _clean_mobile_digits(raw)
    if digits.startswith("0020"):
        digits = digits[4:]
    elif digits.startswith("20"):
        digits = digits[2:]
    if digits.startswith("0"):
        digits = digits[1:]
    return len(digits) == 10 and digits[:2] in {"10", "11", "12", "15"}


def _is_valid_egypt_nid(raw: str) -> bool:
    digits = _clean_mobile_digits(raw)
    return len(digits) == 14 and digits[0] in {"2", "3"}


def scrub_pii(text: str) -> dict[str, Any]:
    """Deterministically scrub Egyptian PII from English and Arabic medical text.

    Args:
        text: Raw input report text (UTF-8 string).

    Returns:
        Dictionary containing:
            - `redacted_text`: Text with PII replaced by typed placeholders.
            - `redactions_count`: Total number of redacted PII entities.
            - `redaction_summary`: Per-entity counts (`national_id`, `phone`, `email`, `name`, `dob`).
    """
    if not isinstance(text, str):
        raise TypeError(f"FAIL LOUD: scrub_pii expects str, got {type(text).__name__}")

    counts: dict[str, int] = {
        "national_id": 0,
        "phone": 0,
        "email": 0,
        "name": 0,
        "dob": 0,
    }
    out = text

    # Step 1: Emails
    def _sub_email(m: re.Match[str]) -> str:
        counts["email"] += 1
        return PLACEHOLDER_EMAIL

    out = _EMAIL_RE.sub(_sub_email, out)

    # Step 2: Egyptian National IDs (MUST run BEFORE phone numbers to avoid partial mobile match inside 14 digits)
    def _sub_labeled_nid(m: re.Match[str]) -> str:
        val = m.group(2).strip()
        if PLACEHOLDER_NATIONAL_ID in val or not _is_valid_egypt_nid(val):
            return m.group(0)
        counts["national_id"] += 1
        return f"{m.group(1)}{PLACEHOLDER_NATIONAL_ID}"

    out = _LABELED_NID_RE.sub(_sub_labeled_nid, out)

    def _sub_nid(m: re.Match[str]) -> str:
        if not _is_valid_egypt_nid(m.group(0)):
            return m.group(0)
        counts["national_id"] += 1
        return PLACEHOLDER_NATIONAL_ID

    out = _EGYPT_NID_ASCII_RE.sub(_sub_nid, out)
    out = _EGYPT_NID_AR_RE.sub(_sub_nid, out)

    # Step 3: Egyptian Phone Numbers (mobile + labeled landlines)
    def _sub_mobile(m: re.Match[str]) -> str:
        if not _is_valid_egypt_mobile(m.group(0)):
            return m.group(0)
        counts["phone"] += 1
        return PLACEHOLDER_PHONE

    out = _EGYPT_MOBILE_ASCII_RE.sub(_sub_mobile, out)
    out = _EGYPT_MOBILE_AR_RE.sub(_sub_mobile, out)

    def _sub_labeled_phone(m: re.Match[str]) -> str:
        val = m.group(2).strip()
        if PLACEHOLDER_PHONE in val:
            return m.group(0)
        digits = _clean_mobile_digits(val)
        if len(digits) < 7:
            return m.group(0)
        counts["phone"] += 1
        return f"{m.group(1)}{PLACEHOLDER_PHONE}"

    out = _LABELED_PHONE_RE.sub(_sub_labeled_phone, out)

    # Step 4: Dates of Birth (header-anchored)
    def _sub_dob(m: re.Match[str]) -> str:
        if PLACEHOLDER_DOB in m.group(2):
            return m.group(0)
        counts["dob"] += 1
        return f"{m.group(1)}{PLACEHOLDER_DOB}"

    out = _DOB_EN_RE.sub(_sub_dob, out)
    out = _DOB_AR_RE.sub(_sub_dob, out)

    # Step 5: Patient & Doctor Names (header-anchored EN/AR, then signature lines)
    def _sub_header_name(m: re.Match[str]) -> str:
        val = m.group(2).strip()
        if not val or any(tok in val for tok in _PROTECTED_TOKENS):
            return m.group(0)
        counts["name"] += 1
        return f"{m.group(1)}{PLACEHOLDER_NAME}"

    out = _NAME_HEADER_EN_RE.sub(_sub_header_name, out)
    out = _NAME_HEADER_AR_RE.sub(_sub_header_name, out)

    def _sub_doc_sig(m: re.Match[str]) -> str:
        val = m.group(2).strip()
        if any(tok in val for tok in _PROTECTED_TOKENS):
            return m.group(0)
        counts["name"] += 1
        return f"{m.group(1)}{PLACEHOLDER_NAME}"

    out = _DOCTOR_SIG_EN_RE.sub(_sub_doc_sig, out)
    out = _DOCTOR_SIG_AR_RE.sub(_sub_doc_sig, out)

    total = sum(counts.values())
    return {
        "redacted_text": out,
        "redactions_count": total,
        "redaction_summary": counts,
    }
