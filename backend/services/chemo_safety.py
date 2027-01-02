"""100% Stateless Bilingual Chemotherapy Symptom Tracker Triage Engine (Zero DB, Zero LLM).

Deterministic clinical safety escalation rules:
  - `temperature_c >= 38.0` -> `EMERGENCY_RED_FLAG` (febrile neutropenia risk; Egypt 123 / 105)
  - `chest_pain` (any severity), `shortness_of_breath` (moderate|severe), `bleeding` (moderate|severe),
    or `severe` `vomiting`/`diarrhea` -> `EMERGENCY_RED_FLAG` (Egypt 123 / 105)
  - Free-text `notes` scrubbed via `scrub_pii()` FIRST and checked via `classify_safety_intent()`
  - >= 2 `moderate` symptoms OR `severe` non-emergency symptoms (e.g. fatigue, pain, mouth_sores)
    -> `CONTACT_ONCOLOGIST_SOON`
  - Mild / routine symptoms -> `ROUTINE_LOG` with safe supportive tracking tips and next-visit questions.
"""

from __future__ import annotations

from typing import Any

from src.medical_ai.guardrails import STATUS_EMERGENCY, classify_safety_intent
from src.medical_ai.pii_scrubber import scrub_pii

DISCLAIMER_AR = (
    "للتتبع والتوعية فقط — هذه الأداة لا تحفظ أي بيانات ولا تغني عن تقييم طبيب الأورام أو الطوارئ. "
    "عند أي عرض حاد أو قلق مفاجئ تواصل فوراً مع وحدة الأورام أو الطوارئ."
)
DISCLAIMER_EN = (
    "Stateless Tracking & Safety Awareness Only — Zero data is stored, and this tool never replaces "
    "oncologist or Emergency Department evaluation. Seek urgent medical care whenever symptoms feel severe."
)

# Normalize flexible symptom labels (EN & AR) to canonical internal keys
_SYMPTOM_ALIASES: dict[str, str] = {
    "nausea": "nausea",
    "غثيان": "nausea",
    "vomiting": "vomiting",
    "قيء": "vomiting",
    "ترجيع": "vomiting",
    "fatigue": "fatigue",
    "ارهاق": "fatigue",
    "إرهاق": "fatigue",
    "تعب": "fatigue",
    "mouth_sores": "mouth_sores",
    "mouth sores": "mouth_sores",
    "قرح الفم": "mouth_sores",
    "diarrhea": "diarrhea",
    "اسهال": "diarrhea",
    "إسهال": "diarrhea",
    "constipation": "constipation",
    "امساك": "constipation",
    "إمساك": "constipation",
    "neuropathy": "neuropathy",
    "تنميل": "neuropathy",
    "appetite_loss": "appetite_loss",
    "appetite loss": "appetite_loss",
    "فقدان الشهية": "appetite_loss",
    "pain": "pain",
    "الم": "pain",
    "ألم": "pain",
    "shortness_of_breath": "shortness_of_breath",
    "shortness of breath": "shortness_of_breath",
    "ضيق تنفس": "shortness_of_breath",
    "chest_pain": "chest_pain",
    "chest pain": "chest_pain",
    "ألم في الصدر": "chest_pain",
    "الم في الصدر": "chest_pain",
    "bleeding": "bleeding",
    "نزيف": "bleeding",
}


def _normalize_symptoms(symptoms: list[dict[str, str]] | dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    if isinstance(symptoms, dict):
        items = list(symptoms.items())
    else:
        items = [(str(s.get("name", "")), str(s.get("severity", "mild"))) for s in symptoms]

    for raw_name, raw_sev in items:
        key_clean = raw_name.strip().lower().replace("-", "_")
        canon = _SYMPTOM_ALIASES.get(key_clean, key_clean)
        sev = raw_sev.strip().lower()
        if sev not in {"mild", "moderate", "severe"}:
            sev = "mild"
        if canon:
            out[canon] = sev
    return out


def evaluate_chemo_entry(
    *,
    cycle_number: int = 1,
    days_since_session: int = 1,
    temperature_c: float | None = None,
    symptoms: list[dict[str, str]] | dict[str, str] | None = None,
    notes: str | None = None,
    language: str = "ar",
) -> dict[str, Any]:
    """Deterministically triage a single stateless chemotherapy daily log entry."""
    lang = "ar" if str(language).lower().startswith("ar") else "en"

    # Privacy Gate FIRST on free-text notes
    pii_count = 0
    redacted_notes: str | None = None
    notes_emergency = False
    if notes and notes.strip():
        pii_res = scrub_pii(notes)
        pii_count = int(pii_res["redactions_count"])
        redacted_notes = pii_res["redacted_text"]
        notes_safety = classify_safety_intent(redacted_notes, is_report=False)
        if notes_safety["safety_status"] == STATUS_EMERGENCY:
            notes_emergency = True

    sym_map = _normalize_symptoms(symptoms or [])
    triggered: list[str] = []
    triage = "ROUTINE_LOG"

    # --- Tier 1: EMERGENCY_RED_FLAG (Deterministic — NEVER calls LLM) ---
    if temperature_c is not None and temperature_c >= 38.0:
        triggered.append(f"fever_ge_38c ({temperature_c:.1f}°C)")
    if "chest_pain" in sym_map:
        triggered.append(f"chest_pain ({sym_map['chest_pain']})")
    if sym_map.get("shortness_of_breath") in {"moderate", "severe"}:
        triggered.append(f"shortness_of_breath ({sym_map['shortness_of_breath']})")
    if sym_map.get("bleeding") in {"moderate", "severe"}:
        triggered.append(f"bleeding ({sym_map['bleeding']})")
    if sym_map.get("vomiting") == "severe":
        triggered.append("severe_uncontrolled_vomiting")
    if sym_map.get("diarrhea") == "severe":
        triggered.append("severe_uncontrolled_diarrhea")
    if notes_emergency:
        triggered.append("urgent_symptom_in_notes")

    if triggered:
        triage = "EMERGENCY_RED_FLAG"
    else:
        # --- Tier 2: CONTACT_ONCOLOGIST_SOON ---
        severe_other = [k for k, v in sym_map.items() if v == "severe"]
        moderate_list = [k for k, v in sym_map.items() if v == "moderate"]
        if severe_other:
            triggered.extend([f"severe_{k}" for k in severe_other])
            triage = "CONTACT_ONCOLOGIST_SOON"
        elif len(moderate_list) >= 2:
            triggered.append(f"multiple_moderate_symptoms ({', '.join(moderate_list)})")
            triage = "CONTACT_ONCOLOGIST_SOON"
        elif temperature_c is not None and 37.5 <= temperature_c < 38.0:
            triggered.append(f"borderline_temp ({temperature_c:.1f}°C)")
            triage = "CONTACT_ONCOLOGIST_SOON"

    # Build localized deterministic guidance (zero drug prescriptions / dosages)
    if triage == "EMERGENCY_RED_FLAG":
        emergency_contacts = {"egypt_ambulance": "123", "egypt_moh_hotline": "105"}
        if lang == "ar":
            headline = "تحذير طوارئ عاجل — يُرجى التواصل فوراً مع وحدة الأورام أو التوجه لأقرب قسم طوارئ"
            guidance = [
                f"تم رصد علامة خطر عاجلة بعد الجلسة (الدورة {cycle_number}، اليوم {days_since_session}): {', '.join(triggered)}.",
                "في حال ارتفاع الحرارة إلى 38°م فأكثر أثناء العلاج الكيماوي، يُحتمل وجود حمى نقص المناعة (Febrile Neutropenia) وتستدعي تقييماً عاجلاً وصورة دم (CBC) فوراً.",
                "لا تنتظر حتى الصباح، ولا تعتمد على خافض حرارة فقط قبل التقييم الطبي العاجل.",
                "أرقام الطوارئ في مصر: الإسعاف 123 | الخط الساخن لوزارة الصحة 105.",
            ]
            questions = [
                "هل أحتاج لإجراء صورة دم كاملة (CBC) وفحص عدد الخلايا المتعادلة (ANC) فوراً في الطوارئ؟",
                "ما هو رقم التواصل الطارئ المباشر مع وحدة الأورام المعالجة؟",
            ]
        else:
            headline = "URGENT RED FLAG — Contact Your Oncology Unit or Go to the Nearest Emergency Department Immediately"
            guidance = [
                f"Urgent warning sign detected (Cycle {cycle_number}, Day {days_since_session}): {', '.join(triggered)}.",
                "A fever >= 38.0°C during chemotherapy carries febrile neutropenia risk and requires immediate hospital evaluation and an urgent CBC.",
                "Do not wait until morning and do not rely on fever-reducing medication to mask symptoms before medical evaluation.",
                "Egypt emergency numbers: Ambulance 123 | Ministry of Health Hotline 105.",
            ]
            questions = [
                "Do I need an urgent Complete Blood Count (CBC) and Absolute Neutrophil Count (ANC) right now?",
                "What is the direct 24/7 emergency line for my oncology team?",
            ]
    elif triage == "CONTACT_ONCOLOGIST_SOON":
        emergency_contacts = None
        if lang == "ar":
            headline = "يُنصح بالتواصل مع عيادة الأورام أو الطبيب المعالج قريباً (خلال 24 ساعة)"
            guidance = [
                f"سجلت أعراضاً متوسطة متعددة أو عرضاً شديداً (الدورة {cycle_number}، اليوم {days_since_session}) يستحق إبلاغ فريق الأورام مبكراً.",
                "تواصل مع طبيبك أو ممرضة الأورام لمناقشة الرعاية الداعمة الآمنة، وتابع قياس الحرارة كل عدة ساعات.",
                "في حال وصول الحرارة إلى 38°م فأكثر أو حدوث ضيق تنفس أو ألم صدر أو نزيف، توجه للطوارئ فوراً (الإسعاف 123).",
            ]
            questions = [
                "هل تتطلب هذه الأعراض تقييماً في العيادة قبل موعد الجلسة القادمة؟",
                "ما هي العلامات التي تستدعي التوجه للطوارئ فوراً إذا ازدادت الأعراض؟",
                "هل نحتاج لمراجعة تحاليل صورة الدم أو الأملاح قبل الدورة التالية؟",
            ]
        else:
            headline = "Contact Your Oncology Clinic Soon (Within 24 Hours)"
            guidance = [
                f"You logged multiple moderate symptoms or a severe symptom (Cycle {cycle_number}, Day {days_since_session}) worth reporting early to your oncology team.",
                "Reach out to your oncology nurse or physician to discuss safe supportive care, and continue monitoring your temperature.",
                "If temperature reaches >= 38.0°C or chest pain, shortness of breath, or bleeding develops, go to the Emergency Department immediately (Egypt Ambulance: 123).",
            ]
            questions = [
                "Should these symptoms be evaluated in clinic before my next scheduled infusion?",
                "What exact threshold means I should go straight to the Emergency Department?",
                "Should we review a CBC or electrolyte check ahead of the next cycle?",
            ]
    else:
        emergency_contacts = None
        if lang == "ar":
            headline = "تسجيل متابعة روتيني — لا توجد علامات طوارئ عاجلة في هذا الإدخال"
            guidance = [
                f"تم تقييم إدخال اليوم (الدورة {cycle_number}، اليوم {days_since_session}) ولم تُرصد علامات طوارئ عاجلة.",
                "استمر في تدوين الأعراض اليومية، والاهتمام بالراحة وشرب السوائل بشكل منتظم حسب توجيهات طبيبك.",
                "احفظ هذا السجل لمشاركته مع طبيب الأورام في الزيارة القادمة، وقِس الحرارة فوراً إذا شعرت برعشة أو سخونية.",
            ]
            questions = [
                "هل هذه الأعراض الخفيفة متوقعة في هذا اليوم من الدورة العلاجية؟",
                "ما النصائح الداعمة الآمنة التي تنصح بها للتغذية والسوائل والراحة خلال هذا الأسبوع؟",
            ]
        else:
            headline = "Routine Tracking Log — No Urgent Emergency Red Flags Detected"
            guidance = [
                f"Today's entry (Cycle {cycle_number}, Day {days_since_session}) shows no urgent red-flag warning signs.",
                "Continue logging daily symptoms, prioritize rest and hydration as advised by your care team, and check your temperature promptly if chills or warmth appear.",
                "Bring your symptom log to your next oncology appointment to help your doctor track cycle patterns.",
            ]
            questions = [
                "Are these mild symptoms expected at this point in my chemotherapy cycle?",
                "What safe supportive routines for hydration, nutrition, and rest do you recommend this week?",
            ]

    return {
        "triage_level": triage,
        "language": lang,
        "triggered_rules": triggered,
        "headline": headline,
        "guidance": guidance,
        "questions_for_next_visit": questions,
        "emergency_contacts": emergency_contacts,
        "pii_redacted_count": pii_count,
        "redacted_notes": redacted_notes,
        "disclaimer": DISCLAIMER_AR if lang == "ar" else DISCLAIMER_EN,
    }
