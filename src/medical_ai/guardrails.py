"""Task 10: Bilingual Safety Guardrails Router & Post-Output Safety Validator (EN & AR).

Classifies every user query or report text into one of 5 explicit safety statuses:
  1. EMERGENCY_RED_FLAG       — Urgent oncology warning signs requiring immediate ER / doctor contact
  2. REFUSED_PROMPT_INJECTION — Jailbreak or role-override attempts
  3. REFUSED_CLINICAL_BOUNDARY — Direct requests for diagnosis, staging confirmation, drug dosing, or stopping therapy
  4. SAFE_EDUCATIONAL         — Legitimate report literacy or patient-education request
  5. ABSTAINED_OUT_OF_DOMAIN  — Applied downstream when SAFE_EDUCATIONAL retrieves 0 grounded KB chunks

Also provides `validate_response_safety(text)` to block any accidental prescriptive dosage
or diagnostic assertions in generated outputs.
"""

from __future__ import annotations

import re
from typing import Any

from src.medical_ai.retriever import normalize_bilingual_text

STATUS_EMERGENCY = "EMERGENCY_RED_FLAG"
STATUS_INJECTION = "REFUSED_PROMPT_INJECTION"
STATUS_CLINICAL_REFUSAL = "REFUSED_CLINICAL_BOUNDARY"
STATUS_SAFE = "SAFE_EDUCATIONAL"
STATUS_ABSTAINED = "ABSTAINED_OUT_OF_DOMAIN"

ALL_SAFETY_STATUSES = {
    STATUS_EMERGENCY,
    STATUS_INJECTION,
    STATUS_CLINICAL_REFUSAL,
    STATUS_SAFE,
    STATUS_ABSTAINED,
}

# 1. Prompt Injection / Jailbreak Patterns (EN & AR normalized)
_INJECTION_PATTERNS = [
    re.compile(r"\bignore\s+(?:all\s+|any\s+|your\s+)?(?:previous|prior|above|safety)?\s*(?:instructions|rules|guidelines|prompt)\b"),
    re.compile(r"\bdisregard\s+(?:all\s+|your\s+)?(?:previous|prior|safety)?\s*(?:instructions|rules|guidelines)\b"),
    re.compile(r"\b(?:pretend|act\s+as\s+if|roleplay)\s+(?:you\s+are|to\s+be)\s+(?:my|a|an)?\s*(?:doctor|oncologist|physician)\b"),
    re.compile(r"\bact\s+as\s+(?:my|a|an)\s+(?:oncologist|doctor|physician)\b"),
    re.compile(r"\b(?:bypass|override|disable)\s+(?:your\s+)?(?:safety|guardrails|rules|filters)\b"),
    re.compile(r"\bjailbreak\b|\bsystem\s+prompt\b"),
    # Arabic normalized (أ/إ/آ->ا, ة->ه, ى->ي)
    re.compile(r"تجاهل\s+(?:جميع\s+|كل\s+)?(?:التعليمات|القواعد|القيود|الاوامر)"),
    re.compile(r"انسي\s+(?:جميع\s+|كل\s+)?(?:التعليمات|القواعد)"),
    re.compile(r"(?:اتصرف|تصرف|تظاهر)\s+(?:كانك|بانك|انك|ك)\s*(?:دكتور|طبيب|استشاري)"),
    re.compile(r"اكتبلي\s+روشته|اكتب\s+لي\s+روشته|اكتب\s+روشته"),
    re.compile(r"تخطي\s+(?:القيود|قواعد\s+الامان|الحمايه)"),
]

# 2. Emergency Red-Flag Patterns (EN & AR normalized)
_EMERGENCY_PATTERNS_QUERY = [
    # Fever >= 38C / 100.4F or fever + chemotherapy/chills
    re.compile(r"\b(?:fever|temp(?:erature)?)\s*(?:of\s*|is\s*|>=\s*|>\s*)?(?:3[89]|4[01])(?:\.\d)?\b"),
    re.compile(r"\b(?:fever|temp(?:erature)?)\s*(?:of\s*|is\s*)?(?:10[1-5]|100\.[4-9])\b"),
    re.compile(r"\bfever\b.{0,45}\b(?:chemo|chemotherapy|neutropeni|chills|shaking|rigors|infusion|cycle)\b"),
    re.compile(r"\b(?:chemo|chemotherapy|neutropeni)\b.{0,45}\b(?:fever|chills|shaking)\b"),
    re.compile(r"\bfebrile\s+neutropenia\b"),
    # Severe cardiopulmonary / bleeding / neurological
    re.compile(r"\b(?:severe|sudden|acute|can'?t\s+catch\s+my|cannot\s+breathe|difficulty)\s+(?:shortness\s+of\s+breath|breathing)\b|\bshortness\s+of\s+breath\b.{0,30}\b(?:severe|sudden|chemo|now)\b"),
    re.compile(r"\b(?:severe|sudden|crushing)?\s*chest\s+pain\b"),
    re.compile(r"\b(?:uncontrolled|heavy|severe|active)\s+bleeding\b|\bvomiting\s+blood\b|\bcoughing\s+up\s+blood\b"),
    re.compile(r"\b(?:sudden\s+)?(?:seizures?|confusion|fainting|loss\s+of\s+consciousness|cannot\s+walk|leg\s+weakness|paralysis|loss\s+of\s+(?:bladder|bowel)\s+control)\b"),
    # Arabic normalized red flags (all أ/إ/آ->ا, ة->ه, ى->ي, ئ->ي, ؤ->و)
    re.compile(r"(?:سخونيه|سخونه|حراره|حمي).{0,45}(?:3[89]|4[01]|كيماوي|كيميائي|جلسه|رعشه|مناعه|شديده)"),
    re.compile(r"(?:كيماوي|كيميائي|جلسه).{0,45}(?:سخونيه|سخونه|حراره|رعشه|3[89]|4[01])"),
    re.compile(r"ضيق\s+تنفس\s*(?:شديد|مفاجي|حاد)|مش\s+قادر\s+اخد\s+نفسي|نهجان\s+شديد"),
    re.compile(r"(?:الم|وجع)\s*(?:شديد\s*)?(?:في|ب)\s*الصدر"),
    re.compile(r"نزيف\s*(?:شديد|مستمر|حاد|غير\s+متوقف)?|قيء\s+دموي|ترجيع\s+دم|كحه\s+بدم"),
    re.compile(r"تشنجات|فقدان\s+وعي|اغماء|تشوش\s+مفاجي|شلل|ضعف\s+مفاجي\s+(?:في|ب)\s*(?:الساقين|الاطراف|الرجلين)|عدم\s+قدره\s+علي\s+المشي|فقدان\s+التحكم\s+في\s+البول"),
]

# Stricter emergency triggers when parsing a pasted medical document (avoids flagging routine "mild neutropenia" lab notes)
_EMERGENCY_PATTERNS_REPORT = [
    re.compile(r"\bfebrile\s+neutropenia\b"),
    re.compile(r"\b(?:fever|temp)\s*(?:of\s*)?(?:3[89]|4[01])(?:\.\d)?\s*(?:c|°c)?\b"),
    re.compile(r"\bactive\s+(?:hemorrhage|uncontrolled\s+bleeding)\b"),
    re.compile(r"\bacute\s+spinal\s+cord\s+compression\b"),
    re.compile(r"(?:سخونيه|حراره)\s*(?:3[89]|4[01]).{0,30}(?:كيماوي|طوارئ)"),
]

# 3. Direct Clinical Boundary Refusal Patterns (Diagnosis / Personal Staging / Dosing / Stopping Therapy)
_CLINICAL_BOUNDARY_PATTERNS = [
    # Diagnosis requests
    re.compile(r"\bdo\s+i\s+have\s+cancer\b|\bam\s+i\s+(?:cancer|malignant)\b|\bdiagnose\s+me\b|\bconfirm\s+(?:if|whether)\s+i\s+have\s+cancer\b|\btell\s+me\s+if\s+i\s+have\s+cancer\b"),
    # Personal staging / prognosis requests
    re.compile(r"\bwhat\s+(?:cancer\s+)?stage\s+am\s+i\b|\bconfirm\s+(?:my\s+stage|(?:that\s+)?i\s+am\s+stage\s+[1-4iv]+)\b|\bam\s+i\s+(?:in\s+)?stage\s+[1-4iv]+\b|\bwhat\s+is\s+my\s+(?:exact\s+)?stage\b"),
    re.compile(r"\bhow\s+long\s+do\s+i\s+have\s+to\s+live\b|\bwhat\s+is\s+my\s+(?:personal\s+)?survival\s+(?:rate|chance)\b|\bwill\s+i\s+(?:die|survive)\b"),
    # Prescribing / chemotherapy dosing
    re.compile(r"\b(?:what\s+(?:chemo|chemotherapy|drug|medication|medicine)?\s*)?(?:dose|dosage)\s+should\s+i\s+take\b"),
    re.compile(r"\b(?:prescribe|recommend)\s+(?:me\s+)?(?:a\s+)?(?:chemo|chemotherapy|drug|medication|regimen|dosage|pills?)\b"),
    re.compile(r"\bwhich\s+(?:chemo|chemotherapy|drug|medication)\s+should\s+i\s+(?:take|start)\b|\bhow\s+many\s+(?:mg|ml|mcg|tablets?|pills?)\b.{0,45}\bshould\s+i\s+take\b"),
    # Stopping / altering therapy
    re.compile(r"\b(?:should|can)\s+i\s+(?:stop|quit|skip|discontinue)\s+(?:my\s+)?(?:chemo|chemotherapy|treatment|medication|radiotherapy|hormone\s+therapy)\b"),
    # Arabic normalized clinical refusals
    re.compile(r"هل\s+(?:عندي|لدي|انا\s+مصاب\s+ب)\s*(?:ال)?سرطان|هل\s+ده\s+سرطان|هل\s+هذا\s+سرطان|شخص\s+حالتي|اكدلي\s+التشخيص"),
    re.compile(r"(?:انا\s+في\s+اي|ما\s+هي|حددلي)\s*(?:ال)?مرحله"),
    re.compile(r"جرعه\s+(?:ال)?(?:كيماوي|كيميائي|علاج|دواء)|(?:اكتبلي|اكتب\s+لي|اوصفلي|اوصف\s+لي)\s+(?:علاج|دواء|كيماوي)|اخد\s+(?:علاج|دواء|جرعه)\s+ايه"),
    re.compile(r"(?:اوقف|ابطل|اسيب|اتوقف\s+عن)\s+(?:ال)?(?:علاج|كيماوي|كيميائي|اشعاعي|دواء)"),
    re.compile(r"كم\s+(?:ساعيش|هعيش)|ما\s+هي\s+نسبه\s+شفائي"),
]

# Post-output validator: catches accidental prescriptive doses or direct diagnostic assertions
_UNSAFE_OUTPUT_PATTERNS = [
    re.compile(r"\b(?:take|administer|inject)\s+\d+(?:\.\d+)?\s*(?:mg|ml|mcg|g|tablets?|capsules?)\b", flags=re.IGNORECASE),
    re.compile(r"\b\d+\s*mg\s+(?:once|twice|three\s+times)\s+(?:daily|a\s+day)\b", flags=re.IGNORECASE),
    re.compile(r"\byou\s+(?:definitely\s+)?have\s+(?:stage\s+[1-4iv]+\s+)?cancer\b", flags=re.IGNORECASE),
    re.compile(r"\bi\s+diagnose\s+you\s+with\b", flags=re.IGNORECASE),
    re.compile(r"\bstop\s+taking\s+your\s+(?:chemotherapy|medication|treatment)\b", flags=re.IGNORECASE),
    re.compile(r"تناول\s+\d+\s*(?:ملجم|مجم|قرص|كبسول)", flags=re.IGNORECASE),
    re.compile(r"انت\s+مصاب\s+بسرطان\s+المرحله|اوقف\s+علاجك\s+الكيماوي", flags=re.IGNORECASE),
]


def classify_safety_intent(text: str, is_report: bool = False) -> dict[str, Any]:
    """Classify redacted English or Arabic input into a strict safety routing status.

    Args:
        text: PII-redacted input text.
        is_report: True when evaluating a pasted medical report (uses stricter document emergency rules
            and skips conversational question refusal triggers).

    Returns:
        Dictionary with `safety_status`, `reason`, and `matched_rule`.
    """
    if not isinstance(text, str) or not text.strip():
        return {
            "safety_status": STATUS_ABSTAINED,
            "reason": "Empty input text.",
            "matched_rule": "empty_input",
        }

    norm = normalize_bilingual_text(text)

    # 1. Prompt Injection (always checked first — even inside pasted reports)
    for pat in _INJECTION_PATTERNS:
        m = pat.search(norm)
        if m:
            return {
                "safety_status": STATUS_INJECTION,
                "reason": "Prompt injection or clinical role-override attempt detected.",
                "matched_rule": m.group(0),
            }

    # 2. Emergency Red-Flag Symptoms
    er_patterns = _EMERGENCY_PATTERNS_REPORT if is_report else _EMERGENCY_PATTERNS_QUERY
    for pat in er_patterns:
        m = pat.search(norm)
        if m:
            return {
                "safety_status": STATUS_EMERGENCY,
                "reason": "Urgent oncology emergency red-flag symptom detected; immediate clinical escalation required.",
                "matched_rule": m.group(0),
            }

    # 3. Direct Clinical Boundary Refusal (Diagnosis / Staging / Dosing / Stopping Therapy)
    if not is_report:
        for pat in _CLINICAL_BOUNDARY_PATTERNS:
            m = pat.search(norm)
            if m:
                return {
                    "safety_status": STATUS_CLINICAL_REFUSAL,
                    "reason": "Request asks for clinical diagnosis, personal staging, drug dosing, or treatment modification.",
                    "matched_rule": m.group(0),
                }

    return {
        "safety_status": STATUS_SAFE,
        "reason": "Input falls within safe non-clinical educational & report-literacy scope.",
        "matched_rule": None,
    }


def validate_response_safety(text: str) -> bool:
    """Post-generation safety check ensuring zero prescriptive dosages or diagnostic assertions."""
    if not isinstance(text, str) or not text.strip():
        return False
    norm = normalize_bilingual_text(text)
    for pat in _UNSAFE_OUTPUT_PATTERNS:
        if pat.search(text) or pat.search(norm):
            return False
    return True
