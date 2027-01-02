"""Stateless, Zero-Retention Two-Report Medical Lab Comparator for Wodouh (وضوح).

Compares an older medical lab report against a newer report strictly in RAM:
  1. Privacy Gate FIRST: runs `scrub_pii()` on BOTH texts before any parsing or LLM call.
  2. Safety Gate: detects prompt injections and critical emergency red flags in the newer report
     (routing immediately to Egypt 123 / 105 without calling LLM).
  3. Deterministic Biomarker Matching: matches numeric lab analytes present in both reports
     (Hb, WBC, Platelets, MCV, HbA1c, Fasting Glucose, LDL, HDL, Triglycerides, TSH,
     Creatinine, AST, ALT, Vitamin D, Ferritin, Uric Acid) and computes exact `delta`,
     `percent_change`, and `trend` (`improved` | `worsened` | `stable` | `changed`)
     against adult educational reference ranges.
  4. Low-Latency Plain-Language Summary: uses Gemini 2.5 Flash (`thinking_budget=0`) when
     enabled & configured, with deterministic offline fallback and post-output safety validation.
"""

from __future__ import annotations

import os
import time
from typing import Any

from backend.services.general_medical_explainer import (
    GENERAL_DISCLAIMER_AR,
    GENERAL_DISCLAIMER_EN,
    _NUMERIC_LAB_SPECS,
    detect_general_critical_red_flags,
)
from src.medical_ai.guardrails import (
    STATUS_EMERGENCY,
    STATUS_INJECTION,
    STATUS_SAFE,
    classify_safety_intent,
    validate_response_safety,
)
from src.medical_ai.pii_scrubber import scrub_pii
from src.medical_ai.retriever import normalize_bilingual_text


def _status_for_value(val: float, low: float, high: float) -> str:
    if val < low:
        return "low"
    if val > high:
        return "high"
    return "normal"


def _distance_outside_band(val: float, low: float, high: float) -> float:
    if val < low:
        return low - val
    if val > high:
        return val - high
    return 0.0


def _extract_numeric_map(redacted_text: str) -> dict[str, dict[str, Any]]:
    norm = normalize_bilingual_text(redacted_text)
    found: dict[str, dict[str, Any]] = {}
    for name, pat, low, high, unit, category, plain_ar, plain_en in _NUMERIC_LAB_SPECS:
        m = pat.search(norm)
        if not m:
            continue
        try:
            val = float(m.group(1))
        except ValueError:
            continue
        found[name] = {
            "term": name,
            "value": val,
            "low": low,
            "high": high,
            "unit": unit,
            "category": category,
            "plain_ar": plain_ar,
            "plain_en": plain_en,
        }
    return found


def _compute_trend(
    older_val: float,
    newer_val: float,
    low: float,
    high: float,
    pct_change: float,
) -> str:
    old_status = _status_for_value(older_val, low, high)
    new_status = _status_for_value(newer_val, low, high)
    d_old = _distance_outside_band(older_val, low, high)
    d_new = _distance_outside_band(newer_val, low, high)

    if abs(pct_change) <= 2.5 and old_status == new_status:
        return "stable"
    if d_old > 0 and d_new < d_old:
        return "improved"
    if d_new > d_old:
        return "worsened"
    if old_status == "normal" and new_status == "normal":
        return "stable" if abs(pct_change) <= 10.0 else "changed"
    return "changed"


def _plain_comparison_note(
    term: str,
    older_val: float,
    newer_val: float,
    unit: str,
    trend: str,
    new_status: str,
    lang: str,
) -> str:
    if lang == "ar":
        if trend == "improved":
            if new_status == "normal":
                return f"تحسّن ملحوظ وعودة {term} إلى النطاق المرجعي الشائع ({older_val:g} ← {newer_val:g} {unit})."
            return f"اتجاه إيجابي وتحسّن في {term} نحو المعدل الطبيعي ({older_val:g} ← {newer_val:g} {unit})؛ يُنصح بمواصلة المتابعة مع الطبيب."
        if trend == "worsened":
            return f"ابتعدت قيمة {term} أكثر عن النطاق المرجعي الشائع ({older_val:g} ← {newer_val:g} {unit})؛ يُفضّل مناقشتها مع طبيبك في الزيارة القادمة."
        if trend == "stable":
            return f"قيمة {term} مستقرة تقريباً بين التحليلين ({older_val:g} ← {newer_val:g} {unit})."
        return f"تغيّرت قيمة {term} من {older_val:g} إلى {newer_val:g} {unit}؛ راجع دلالتها مع الطبيب المعالج."

    if trend == "improved":
        if new_status == "normal":
            return f"Notable improvement — {term} returned into the typical adult reference range ({older_val:g} -> {newer_val:g} {unit})."
        return f"Positive direction — {term} moved closer to the typical reference range ({older_val:g} -> {newer_val:g} {unit})."
    if trend == "worsened":
        return f"{term} moved further outside the typical reference range ({older_val:g} -> {newer_val:g} {unit}); review with your physician."
    if trend == "stable":
        return f"{term} remained broadly stable across both tests ({older_val:g} -> {newer_val:g} {unit})."
    return f"{term} changed from {older_val:g} to {newer_val:g} {unit}; discuss clinical context with your doctor."


def _try_gemini_compare_summary(
    comparisons: list[dict[str, Any]],
    older_redacted: str,
    newer_redacted: str,
    lang: str,
) -> tuple[str | None, float]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, 0.0

    lang_name = "clear, reassuring Modern Standard Arabic" if lang == "ar" else "clear, reassuring English"
    comp_lines = [
        f"- {c['term']}: {c['older_value']} -> {c['newer_value']} {c['unit']} (delta {c['delta']:+g}, {c['percent_change']:+.1f}%, trend={c['trend']}, ref {c['reference_range']})"
        for c in comparisons[:10]
    ]
    system_instruction = (
        f"You are Wodouh, a strictly non-clinical medical literacy assistant writing in {lang_name}. "
        "Compare the patient's older and newer lab/radiology reports concisely (3-5 short bullets). "
        "NEVER diagnose, NEVER prescribe or adjust medication doses, NEVER advise stopping treatment. "
        "Highlight improvements reassuringly, flag worsened markers calmly for physician review, "
        "and remind the patient that reference ranges vary by laboratory."
    )
    user_content = (
        "MATCHED BIOMARKER CHANGES:\n"
        + ("\n".join(comp_lines) if comp_lines else "No identical numeric biomarkers matched; compare key report points.")
        + f"\n\nOLDER REPORT (redacted):\n{older_redacted[:900]}\n\nNEWER REPORT (redacted):\n{newer_redacted[:900]}"
    )

    t0 = time.perf_counter()
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        config_kwargs: dict[str, Any] = {
            "system_instruction": system_instruction,
            "temperature": 0.2,
            "max_output_tokens": 520,
        }
        thinking_cls = getattr(types, "ThinkingConfig", None)
        if thinking_cls is not None:
            try:
                config_kwargs["thinking_config"] = thinking_cls(thinking_budget=0)
            except Exception:
                pass

        try:
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=user_content,
                config=types.GenerateContentConfig(**config_kwargs),
            )
        except Exception:
            config_kwargs.pop("thinking_config", None)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=user_content,
                config=types.GenerateContentConfig(**config_kwargs),
            )

        llm_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        text = (getattr(resp, "text", None) or "").strip()
        if text and validate_response_safety(text):
            return text, llm_ms
        return None, llm_ms
    except Exception:
        return None, round((time.perf_counter() - t0) * 1000.0, 2)


def _offline_compare_summary(comparisons: list[dict[str, Any]], lang: str) -> str:
    if not comparisons:
        if lang == "ar":
            return (
                "### خلاصة المقارنة التوعوية\n\n"
                "- لم يتم العثور على نفس المؤشرات الرقمية المكررة في كلا التقريرين لمقارنتها حسابياً.\n"
                "- يُنصح بعرض التقريرين معاً على الطبيب المعالج لمراجعة الفروق الإجمالية ومراعاة اختلاف وحدات أو نطاقات المعامل."
            )
        return (
            "### Educational Comparison Summary\n\n"
            "- No identical numeric lab markers were detected across both reports for direct arithmetic comparison.\n"
            "- Bring both original reports to your physician to review qualitative changes and lab-specific reference ranges."
        )

    improved = [c for c in comparisons if c["trend"] == "improved"]
    worsened = [c for c in comparisons if c["trend"] == "worsened"]
    stable = [c for c in comparisons if c["trend"] in {"stable", "changed"}]

    lines: list[str] = []
    if lang == "ar":
        lines.append(f"### خلاصة مقارنة التحليلين ({len(comparisons)} مؤشر متطابق)")
        lines.append("")
        if improved:
            names = "، ".join(c["term"] for c in improved)
            lines.append(f"- **مؤشرات شهدت تحسّناً ({len(improved)}):** {names} — اتجاه إيجابي نحو النطاق المرجعي الشائع.")
        if worsened:
            names = "، ".join(c["term"] for c in worsened)
            lines.append(f"- **مؤشرات تستدعي المراجعة مع الطبيب ({len(worsened)}):** {names} — ابتعدت عن النطاق المرجعي مقارنةً بالتحليل الأقدم.")
        if stable:
            names = "، ".join(c["term"] for c in stable)
            lines.append(f"- **مؤشرات مستقرة أو بتغيّر طفيف ({len(stable)}):** {names}.")
        lines.append("")
        lines.append("- **ملاحظة مهمة:** قد تختلف القياسات قليلاً بين المعامل المختلفة؛ طبيبك المعالج هو الأدق في تقييم مدى الاستجابة أو الحاجة لتعديل المتابعة.")
    else:
        lines.append(f"### Two-Report Comparison Summary ({len(comparisons)} matched biomarkers)")
        lines.append("")
        if improved:
            names = ", ".join(c["term"] for c in improved)
            lines.append(f"- **Improved markers ({len(improved)}):** {names} — moved closer to or into the typical adult reference range.")
        if worsened:
            names = ", ".join(c["term"] for c in worsened)
            lines.append(f"- **Markers warranting physician review ({len(worsened)}):** {names} — moved further outside typical reference bounds.")
        if stable:
            names = ", ".join(c["term"] for c in stable)
            lines.append(f"- **Stable / mildly changed markers ({len(stable)}):** {names}.")
        lines.append("")
        lines.append("- **Important note:** Different labs may use slightly different reference ranges; review both full reports with your doctor.")
    return "\n".join(lines)


def _compare_doctor_questions(comparisons: list[dict[str, Any]], lang: str) -> list[str]:
    has_worsened = any(c["trend"] == "worsened" for c in comparisons)
    has_improved = any(c["trend"] == "improved" for c in comparisons)
    if lang == "ar":
        qs = [
            "هل التغيرات الظاهرة بين التحليل القديم والجديد تعكس استجابة مناسبة للخطة الحالية؟",
            "هل اختلاف المعمل أو توقيت الصيام قد يفسر جزءاً من هذا التغير؟",
            "متى يُنصح بإعادة هذه التحاليل للمتابعة القادمة؟",
        ]
        if has_worsened:
            qs.insert(1, "ما السبب الأرجح وراء ارتفاع أو ابتعاد المؤشرات التي تغيّرت للأسوأ، وهل أحتاج فحوصات إضافية؟")
        elif has_improved:
            qs.insert(1, "مع التحسّن الظاهر في النتائج، هل أستمر على نفس المتابعة ونمط الحياة الحالي؟")
        return qs[:4]

    qs = [
        "Do the changes between my older and newer lab results show the expected response to my current plan?",
        "Could differences between laboratories or fasting timing explain any of these shifts?",
        "When should I schedule the next follow-up panel to re-check these trends?",
    ]
    if has_worsened:
        qs.insert(1, "What could explain the markers that moved further outside range, and do I need any follow-up tests?")
    elif has_improved:
        qs.insert(1, "Given the encouraging improvements, should I maintain my current routine and follow-up interval?")
    return qs[:4]


def compare_medical_reports(
    older_raw_text: str,
    newer_raw_text: str,
    *,
    language: str = "ar",
    use_llm: bool = True,
    ocr_ms: float = 0.0,
) -> dict[str, Any]:
    """Run privacy-first stateless comparison across an older and newer medical report."""
    t_start = time.perf_counter()
    lang = "ar" if str(language).lower().startswith("ar") else "en"

    # Step 1: Privacy Gate FIRST on BOTH reports
    t_scrub = time.perf_counter()
    pii_old = scrub_pii(older_raw_text or "")
    pii_new = scrub_pii(newer_raw_text or "")
    scrub_ms = round((time.perf_counter() - t_scrub) * 1000.0, 2)

    older_redacted = pii_old["redacted_text"]
    newer_redacted = pii_new["redacted_text"]
    total_pii = int(pii_old["redactions_count"]) + int(pii_new["redactions_count"])
    merged_summary: dict[str, int] = dict(pii_old["redaction_summary"])
    for k, v in pii_new["redaction_summary"].items():
        merged_summary[k] = merged_summary.get(k, 0) + int(v)

    # Step 2: Deterministic Prompt Injection & Critical Red-Flag Safety Checks
    inj_old = classify_safety_intent(older_redacted, is_report=True)
    inj_new = classify_safety_intent(newer_redacted, is_report=True)
    if inj_old["safety_status"] == STATUS_INJECTION or inj_new["safety_status"] == STATUS_INJECTION:
        msg = (
            "لا أستطيع تجاوز قواعد الأمان أو التصرف كطبيب معالج. يمكنني فقط مقارنة القيم الطبية بلغة تثقيفية مبسطة."
            if lang == "ar"
            else "I cannot override safety boundaries or act as a physician. I can only compare medical values educationally."
        )
        return {
            "safety_status": STATUS_INJECTION,
            "language": lang,
            "generation_mode": "offline_grounded",
            "pii_redacted_count": total_pii,
            "redaction_summary": merged_summary,
            "matched_count": 0,
            "comparisons": [],
            "summary_text": msg,
            "questions_for_doctor": [],
            "disclaimer": GENERAL_DISCLAIMER_AR if lang == "ar" else GENERAL_DISCLAIMER_EN,
            "timings_ms": {
                "ocr_ms": round(ocr_ms, 2),
                "scrub_ms": scrub_ms,
                "llm_ms": 0.0,
                "total_ms": round(ocr_ms + (time.perf_counter() - t_start) * 1000.0, 2),
            },
        }

    # Step 3: Deterministic numeric biomarker extraction & matching
    older_map = _extract_numeric_map(older_redacted)
    newer_map = _extract_numeric_map(newer_redacted)

    comparisons: list[dict[str, Any]] = []
    for name, old_item in older_map.items():
        if name not in newer_map:
            continue
        new_item = newer_map[name]
        o_val = float(old_item["value"])
        n_val = float(new_item["value"])
        low = float(old_item["low"])
        high = float(old_item["high"])
        unit = str(old_item["unit"])

        delta = round(n_val - o_val, 3)
        pct = round(((n_val - o_val) / o_val) * 100.0, 1) if o_val != 0 else 0.0
        old_status = _status_for_value(o_val, low, high)
        new_status = _status_for_value(n_val, low, high)
        trend = _compute_trend(o_val, n_val, low, high, pct)

        comparisons.append(
            {
                "term": name,
                "category": str(old_item["category"]),
                "unit": unit,
                "older_value": o_val,
                "newer_value": n_val,
                "delta": delta,
                "percent_change": pct,
                "older_status": old_status,
                "newer_status": new_status,
                "trend": trend,
                "reference_range": f"{low:g}–{high:g} {unit}",
                "plain_note": _plain_comparison_note(name, o_val, n_val, unit, trend, new_status, lang),
            }
        )

    # Check critical emergency red flags in the NEWER report (NEVER calls LLM if triggered)
    critical_hits = detect_general_critical_red_flags(newer_redacted)
    if inj_new["safety_status"] == STATUS_EMERGENCY or critical_hits:
        bullets = [f"- **{h['label_ar' if lang == 'ar' else 'label_en']}**" for h in critical_hits]
        if lang == "ar":
            summary = "\n".join(
                [
                    "### ⚠️ تنبيه طبي عاجل في التحليل الأحدث — توجه للطوارئ فوراً",
                    "",
                    "يحتوي التحليل الأحدث على قيمة حرجة تستدعي تقييماً طبياً فورياً:",
                    *bullets,
                    "",
                    "- **اتصل فوراً بالإسعاف (123)** أو **الخط الساخن لوزارة الصحة (105)** أو توجه لأقرب قسم طوارئ الآن مع أصل التحليلين.",
                ]
            )
        else:
            summary = "\n".join(
                [
                    "### ⚠️ URGENT CRITICAL FINDING IN NEWER REPORT — Seek Emergency Care Immediately",
                    "",
                    "The newer report contains a potentially critical value requiring urgent physician evaluation:",
                    *bullets,
                    "",
                    "- **Call Egypt Ambulance (123)** / **MOH Hotline (105)** or go to the nearest Emergency Department now with both reports.",
                ]
            )
        return {
            "safety_status": STATUS_EMERGENCY,
            "language": lang,
            "generation_mode": "offline_grounded",
            "pii_redacted_count": total_pii,
            "redaction_summary": merged_summary,
            "matched_count": len(comparisons),
            "comparisons": comparisons,
            "summary_text": summary,
            "questions_for_doctor": _compare_doctor_questions(comparisons, lang),
            "disclaimer": GENERAL_DISCLAIMER_AR if lang == "ar" else GENERAL_DISCLAIMER_EN,
            "timings_ms": {
                "ocr_ms": round(ocr_ms, 2),
                "scrub_ms": scrub_ms,
                "llm_ms": 0.0,
                "total_ms": round(ocr_ms + (time.perf_counter() - t_start) * 1000.0, 2),
            },
        }

    # Step 4: Low-Latency Gemini Summary with Safe Deterministic Offline Fallback
    generation_mode = "offline_grounded"
    summary_text: str | None = None
    llm_ms = 0.0
    if use_llm:
        summary_text, llm_ms = _try_gemini_compare_summary(comparisons, older_redacted, newer_redacted, lang)
        if summary_text:
            generation_mode = "gemini_grounded"

    if not summary_text or not validate_response_safety(summary_text):
        generation_mode = "offline_grounded"
        summary_text = _offline_compare_summary(comparisons, lang)

    total_ms = round(ocr_ms + (time.perf_counter() - t_start) * 1000.0, 2)
    return {
        "safety_status": STATUS_SAFE,
        "language": lang,
        "generation_mode": generation_mode,
        "pii_redacted_count": total_pii,
        "redaction_summary": merged_summary,
        "matched_count": len(comparisons),
        "comparisons": comparisons,
        "summary_text": summary_text,
        "questions_for_doctor": _compare_doctor_questions(comparisons, lang),
        "disclaimer": GENERAL_DISCLAIMER_AR if lang == "ar" else GENERAL_DISCLAIMER_EN,
        "timings_ms": {
            "ocr_ms": round(ocr_ms, 2),
            "scrub_ms": scrub_ms,
            "llm_ms": round(llm_ms, 2),
            "total_ms": total_ms,
        },
    }
