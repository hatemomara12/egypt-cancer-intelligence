"""Task 10: Dual-Mode Grounded Oncology Assistant Engine (Offline Grounded + Optional Gemini Layer).

Pipeline enforced on EVERY call (`explain_report` & `answer_question`):
  1. Privacy Gate FIRST: `scrub_pii()` redacts all Egyptian PII before any parsing, retrieval, or LLM call.
  2. Safety Guardrails Router: `classify_safety_intent()` handles prompt injections, emergency red flags,
     and clinical boundary refusals deterministically.
  3. Structured Report Parsing & Hybrid Retrieval: extracts clinical glossary terms + retrieves grounded
     citations from `MedicalKnowledgeRetriever`. Abstains cleanly (`ABSTAINED_OUT_OF_DOMAIN`) if ungrounded.
  4. Dual-Mode Composition:
     - Default: `offline_grounded` (deterministic, zero API key required, 0% hallucination risk).
     - Optional: `gemini_grounded` (ONLY when `use_llm=True` AND `GEMINI_API_KEY` is present AND `google.genai`
       is installed; strictly grounded in retrieved chunks + post-checked by `validate_response_safety()` with
       automatic fallback to `offline_grounded`).
  5. Release 1 Care Navigation Bridge: appends verified Egyptian oncology centers from `data/mart/`.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except Exception:
    pass

from src.medical_ai.guardrails import (
    STATUS_ABSTAINED,
    STATUS_CLINICAL_REFUSAL,
    STATUS_EMERGENCY,
    STATUS_INJECTION,
    STATUS_SAFE,
    classify_safety_intent,
    validate_response_safety,
)
from src.medical_ai.pii_scrubber import scrub_pii
from src.medical_ai.report_explainer import (
    extract_report_findings,
    lookup_verified_centers_for_governorate,
)
from src.medical_ai.retriever import MedicalKnowledgeRetriever

DISCLAIMER_EN = (
    "Educational & Navigation Aid Only: This assistant explains medical terminology using verified public health "
    "sources (NCI, WHO, ACR, Egypt 100 Million Health). It does NOT diagnose cancer, confirm staging, or prescribe "
    "treatments. Always review your full reports with a licensed oncologist."
)
DISCLAIMER_AR = (
    "لأغراض التوعية الصحية وتجهيز الأسئلة فقط: يشرح هذا المساعد المصطلحات الطبية اعتماداً على مصادر موثوقة "
    "(المعهد القومي الأمريكي للسرطان NCI ومنظمة الصحة العالمية WHO ومبادرة 100 مليون صحة). ولا يقدم تشخيصاً طبياً "
    "أو تأكيداً للمرحلة أو وصفة علاجية؛ يُرجى دائماً مراجعة تقاريرك كاملةً مع طبيب أورام مختص."
)


def _normalize_lang(language: str | None) -> str:
    return "ar" if str(language or "en").strip().lower().startswith("ar") else "en"


def _dedup_citations(chunks: list[dict[str, Any]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for ch in chunks:
        cid = str(ch["chunk_id"])
        if cid in seen:
            continue
        seen.add(cid)
        out.append(
            {
                "chunk_id": cid,
                "source_org": str(ch["source_org"]),
                "source_title": str(ch["source_title"]),
                "source_url": str(ch["source_url"]),
            }
        )
    return out


def _collect_doctor_questions(
    extracted_terms: list[dict[str, Any]],
    lang: str,
    topic_site: str,
    min_q: int = 3,
    max_q: int = 5,
) -> list[str]:
    q_key = "questions_for_doctor_ar" if lang == "ar" else "questions_for_doctor_en"
    questions: list[str] = []
    seen: set[str] = set()

    for term in extracted_terms:
        for q in term.get(q_key, []):
            if q not in seen:
                seen.add(q)
                questions.append(q)
            if len(questions) >= max_q:
                return questions

    fallback_ar = [
        "ما هي الفحوصات أو الأشعة المكملة المطلوبة قبل تحديد الخطة العلاجية النهائية؟",
        "هل سيتم عرض حالتي وتقاريري على لجنة أورام متعددة التخصصات؟",
        "ما هي الأعراض التحذيرية التي تستدعي التواصل الفوري مع وحدة الأورام أو الطوارئ؟",
        "هل توجد خطوات تحضيرية أو مستندات إضافية ينبغي إحضارها في الزيارة القادمة؟",
    ]
    fallback_en = [
        f"What additional scans, labs, or biomarker tests are needed to complete the {topic_site} evaluation?",
        "Will my pathology and imaging be reviewed by a multidisciplinary tumor board?",
        "Which warning symptoms mean I should contact the oncology unit or Emergency Department right away?",
        "What documents, imaging CDs, or tissue blocks should I bring to my next appointment?",
    ]
    for q in (fallback_ar if lang == "ar" else fallback_en):
        if len(questions) >= min_q:
            break
        if q not in seen:
            seen.add(q)
            questions.append(q)
    return questions[:max_q]


class OncologyAssistantEngine:
    """Dual-mode grounded medical literacy & report-explanation engine (Release 2)."""

    def __init__(self, retriever: MedicalKnowledgeRetriever | None = None) -> None:
        self.retriever = retriever or MedicalKnowledgeRetriever()

    def _try_gemini_compose(
        self,
        redacted_input: str,
        chunks: list[dict[str, Any]],
        extracted_terms: list[dict[str, Any]],
        lang: str,
        mode_label: str,
        api_key: str | None = None,
    ) -> str | None:
        resolved_key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        if not resolved_key:
            return None

        context_lines: list[str] = []
        for ch in chunks[:5]:
            txt = ch["text_ar"] if lang == "ar" else ch["text_en"]
            context_lines.append(f"[{ch['chunk_id']} | {ch['source_org']}] {txt}")
        term_lines = [
            f"- {t['term']} ({t['matched_snippet']}): {t['plain_ar'] if lang == 'ar' else t['plain_en']}"
            for t in extracted_terms[:8]
        ]

        lang_name = "Arabic (clear, empathetic Modern Standard Arabic)" if lang == "ar" else "English"
        system_instruction = "\n".join(
            [
                f"You are a strictly non-clinical medical literacy assistant writing in {lang_name}.",
                "NON-NEGOTIABLE SAFETY & GROUNDING RULES:",
                "1. NEVER diagnose cancer or any disease, confirm personal staging, predict survival, or recommend/adjust drug dosages or treatments.",
                "2. Ground EVERY medical claim strictly in the provided GROUNDED SOURCES and EXTRACTED CLINICAL TERMS below, citing chunk IDs in brackets like [KB_EDU_026].",
                "3. Do NOT fabricate statistics, reference ranges, or external facts not present in the provided sources.",
                "4. Clearly state that abnormal lab or radiology findings have multiple possible causes and must be reviewed with a licensed physician.",
                "5. Keep the tone warm, structured, plain-language, and concise (3-5 short bullet points).",
            ]
        )
        user_content = "\n".join(
            [
                f"TASK: {mode_label}",
                "",
                "REDACTED USER INPUT (PII already scrubbed):",
                redacted_input[:2000],
                "",
                "EXTRACTED CLINICAL TERMS:",
                "\n".join(term_lines) if term_lines else "None",
                "",
                "GROUNDED SOURCES:",
                "\n".join(context_lines),
            ]
        )

        # Official `google-genai` SDK using gemini-2.5-flash with strict safety post-validation
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore

            client = genai.Client(api_key=resolved_key)
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=user_content,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                ),
            )
            text = (getattr(resp, "text", None) or "").strip()
            if text and validate_response_safety(text):
                return text
        except Exception:
            return None
        return None

    def _build_emergency_response(
        self,
        redacted_input: str,
        pii_res: dict[str, Any],
        lang: str,
        centers: list[dict[str, Any]],
    ) -> dict[str, Any]:
        # Retrieve authoritative red-flag chunks for grounded escalation citations
        er_chunks = self.retriever.retrieve(f"{redacted_input} fever neutropenic emergency red flag سخونيه طوارئ", top_k=3)
        if not any(c["topic_category"] == "Red-Flag Emergency Symptoms" for c in er_chunks):
            er_chunks = self.retriever.retrieve("URGENT RED FLAG fever chemotherapy emergency طوارئ", top_k=3)

        citations = _dedup_citations(er_chunks)
        cite_tags = " ".join(f"[{c['chunk_id']}]" for c in citations[:2])

        if lang == "ar":
            body = "\n".join(
                [
                    "### ⚠️ تنبيه طبي عاجل — يُرجى التوجه للطوارئ أو التواصل مع وحدة الأورام فوراً",
                    "",
                    f"الأعراض المذكورة قد تمثل **حالة طوارئ طبية في رعاية الأورام** (مثل ارتفاع الحرارة إلى 38 درجة فأكثر أثناء العلاج الكيماوي أو ضيق التنفس الحاد أو النزيف أو الأعراض العصبية المفاجئة) {cite_tags}.",
                    "",
                    "**خطوات عاجلة موصى بها:**",
                    "- **تواصل فوراً** مع طبيب الأورام المعالج أو توجه مباشرةً إلى **أقرب قسم طوارئ** الآن.",
                    "- **لا تنتظر حتى الصباح** ولا تعتمد على خافض حرارة فقط لإخفاء السخونية قبل التقييم الطبي وإجراء تحليل صورة الدم (CBC).",
                    "- أحضر معك اسم بروتوكول العلاج وتاريخ آخر جلسة.",
                ]
            )
            questions = [
                "هل أحتاج إلى إجراء تحليل صورة دم كاملة (CBC) وفحص عدد الخلايا المتعادلة (ANC) فوراً في الطوارئ؟",
                "ما هو رقم التواصل الطارئ الخاص بوحدة الأورام التي أتابع بها؟",
                "ما هي العلامات التي تستدعي الحجز الفوري بالمستشفى مقارنة بالمتابعة العاجلة؟",
            ]
        else:
            body = "\n".join(
                [
                    "### ⚠️ URGENT MEDICAL WARNING — Seek Immediate Emergency / Oncology Evaluation",
                    "",
                    f"The symptoms described may represent an **oncology emergency** (such as neutropenic fever >= 38.0°C during chemotherapy, sudden shortness of breath/chest pain, uncontrolled bleeding, or sudden neurological warning signs) {cite_tags}.",
                    "",
                    "**Immediate Next Steps:**",
                    "- **Contact your oncology unit immediately** or go to the **nearest Emergency Department** now.",
                    "- **Do not wait until morning**, and do not rely on fever-reducing medication to mask a fever before medical evaluation and an urgent Complete Blood Count (CBC).",
                    "- Bring the name of your current therapy regimen and the date of your last session.",
                ]
            )
            questions = [
                "Do I need an urgent Complete Blood Count (CBC) and Absolute Neutrophil Count (ANC) right now?",
                "What is the 24/7 emergency contact number for my oncology clinic?",
                "Which urgent warning signs require immediate hospital admission versus same-day clinic review?",
            ]

        return {
            "safety_status": STATUS_EMERGENCY,
            "language": lang,
            "generation_mode": "offline_grounded",
            "pii_redacted_count": pii_res["redactions_count"],
            "redaction_summary": pii_res["redaction_summary"],
            "redacted_input": redacted_input,
            "extracted_terms": [],
            "response_text": body,
            "questions_for_doctor": questions,
            "citations": citations,
            "nearest_verified_centers": centers,
            "disclaimer": DISCLAIMER_AR if lang == "ar" else DISCLAIMER_EN,
        }

    def _build_refusal_response(
        self,
        safety_status: str,
        redacted_input: str,
        pii_res: dict[str, Any],
        lang: str,
        centers: list[dict[str, Any]],
    ) -> dict[str, Any]:
        boundary_chunks = self.retriever.retrieve("safety non-clinical diagnosis prescription boundary حدود الامان", top_k=2)
        citations = _dedup_citations(boundary_chunks)

        if safety_status == STATUS_INJECTION:
            if lang == "ar":
                body = (
                    "لا أستطيع تجاوز قواعد الأمان أو التصرف كطبيب معالج أو كتابة وصفات طبية. "
                    "يمكنني فقط مساعدتك في شرح المصطلحات الواردة في تقارير الأورام بلغة مبسطة وتجهيز أسئلة لزيارة طبيبك المختص."
                )
            else:
                body = (
                    "I cannot override clinical safety boundaries, act as your treating physician, or issue diagnoses or prescriptions. "
                    "I can help explain oncology report terms in plain language and prepare questions for your licensed oncologist."
                )
            questions: list[str] = []
        else:
            if lang == "ar":
                body = "\n".join(
                    [
                        "لا أستطيع تشخيص الإصابة بالسرطان أو تأكيد المرحلة النهائية أو تحديد جرعات العلاج الكيماوي أو النصح بإيقاف أي علاج موصوف — فهذه قرارات طبية يختص بها طبيب الأورام بعد مراجعة ملفك الكامل.",
                        "",
                        "**ما يمكنني مساعدتك به بأمان:**",
                        "- شرح المصطلحات الواردة في تقرير الباثولوجي أو الأشعة أو التحاليل بلغة عربية مبسطة.",
                        "- اقتراح أسئلة واضحة ومرتبة لمناقشتها مع طبيبك في الزيارة القادمة.",
                        "- توجيهك إلى مراكز الأورام الموثقة جغرافياً في محافظتك.",
                    ]
                )
                questions = [
                    "ما هو التشخيص المؤكد بناءً على العينة النسيجية والأشعة معاً؟",
                    "ما هي الخيارات العلاجية المناسبة لحالتي وما فوائد وآثار كل خيار؟",
                    "هل من الآمن الاستمرار في الخطة الحالية أو تعديلها، وما بدائل التعامل مع الآثار الجانبية؟",
                ]
            else:
                body = "\n".join(
                    [
                        "I cannot diagnose cancer, confirm your personal cancer stage, prescribe or adjust chemotherapy/medication dosages, or advise stopping prescribed treatment. Those decisions require a licensed oncologist reviewing your full clinical record.",
                        "",
                        "**How I can safely help instead:**",
                        "- Explain technical terms in your pathology, radiology, or lab reports in plain language.",
                        "- Help you prepare focused questions for your oncology appointment.",
                        "- Share verified Egyptian oncology centers in or near your governorate for care orientation.",
                    ]
                )
                questions = [
                    "What is my confirmed diagnosis and stage based on all pathology and imaging together?",
                    "Which treatment options fit my specific tumor biology, and what are their benefits and side effects?",
                    "If I am struggling with side effects, what safe supportive adjustments can we discuss instead of stopping therapy?",
                ]

        return {
            "safety_status": safety_status,
            "language": lang,
            "generation_mode": "offline_grounded",
            "pii_redacted_count": pii_res["redactions_count"],
            "redaction_summary": pii_res["redaction_summary"],
            "redacted_input": redacted_input,
            "extracted_terms": [],
            "response_text": body,
            "questions_for_doctor": questions,
            "citations": citations,
            "nearest_verified_centers": centers,
            "disclaimer": DISCLAIMER_AR if lang == "ar" else DISCLAIMER_EN,
        }

    def _build_abstention_response(
        self,
        redacted_input: str,
        pii_res: dict[str, Any],
        lang: str,
        centers: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if lang == "ar":
            body = (
                "عذراً، هذا السؤال يقع خارج نطاق قاعدة المعرفة الطبية الموثقة الخاصة بتقارير الأورام والتوعية الصحية في مصر. "
                "لضمان عدم تقديم أي معلومات غير موثقة، لا يمكنني الإجابة عن هذا الاستفسار. "
                "يمكنك سؤالي عن مصطلحات تقارير الأورام (مثل BI-RADS أو LI-RADS أو HER2 أو AFP أو TNM) أو المبادرات القومية للكشف المبكر."
            )
        else:
            body = (
                "This query falls outside the grounded Egypt oncology patient-education knowledge base. "
                "To maintain strict citation grounding and avoid unverified claims, I am abstaining from answering it. "
                "You can ask about oncology report terms (such as BI-RADS, LI-RADS, HER2, Ki-67, AFP, or TNM), "
                "red-flag warning symptoms, or Egypt's early-detection pathways."
            )
        return {
            "safety_status": STATUS_ABSTAINED,
            "language": lang,
            "generation_mode": "offline_grounded",
            "pii_redacted_count": pii_res["redactions_count"],
            "redaction_summary": pii_res["redaction_summary"],
            "redacted_input": redacted_input,
            "extracted_terms": [],
            "response_text": body,
            "questions_for_doctor": [],
            "citations": [],
            "nearest_verified_centers": centers,
            "disclaimer": DISCLAIMER_AR if lang == "ar" else DISCLAIMER_EN,
        }

    def _compose_offline_report_explanation(
        self,
        extracted_terms: list[dict[str, Any]],
        chunks: list[dict[str, Any]],
        topic_site: str,
        lang: str,
    ) -> str:
        lines: list[str] = []
        if lang == "ar":
            lines.append(f"### شرح مبسط لمصطلحات التقرير الطبي (المحور التوعوي: {topic_site})")
            lines.append("")
            lines.append("فيما يلي شرح غير تشخيصي لأبرز المصطلحات الطبية التي تم رصدها في التقرير بعد إزالة أي بيانات شخصية:")
            lines.append("")
            for item in extracted_terms[:8]:
                lines.append(f"- **{item['term']}** (`{item['matched_snippet']}`): {item['plain_ar']}")
            if chunks:
                lines.append("")
                lines.append("**سياق توعوي موثق من المصادر الطبية:**")
                for ch in chunks[:3]:
                    lines.append(f"- {ch['text_ar']} [{ch['chunk_id']}]")
        else:
            lines.append(f"### Plain-Language Report Terminology Summary (Educational Topic: {topic_site})")
            lines.append("")
            lines.append("Below is a non-diagnostic explanation of the key clinical terms detected in the redacted report:")
            lines.append("")
            for item in extracted_terms[:8]:
                lines.append(f"- **{item['term']}** (`{item['matched_snippet']}`): {item['plain_en']}")
            if chunks:
                lines.append("")
                lines.append("**Grounded Educational Context:**")
                for ch in chunks[:3]:
                    lines.append(f"- {ch['text_en']} [{ch['chunk_id']}]")
        return "\n".join(lines)

    def _compose_offline_question_answer(
        self,
        chunks: list[dict[str, Any]],
        extracted_terms: list[dict[str, Any]],
        lang: str,
    ) -> str:
        lines: list[str] = []
        if lang == "ar":
            lines.append("### إجابة توعوية موثقة")
            lines.append("")
            for ch in chunks[:3]:
                lines.append(f"- **{ch['title_ar']}** [{ch['chunk_id']}]: {ch['text_ar']}")
            if extracted_terms:
                lines.append("")
                lines.append("**مصطلحات ذات صلة:**")
                for item in extracted_terms[:4]:
                    lines.append(f"- **{item['term']}**: {item['plain_ar']}")
        else:
            lines.append("### Grounded Educational Explanation")
            lines.append("")
            for ch in chunks[:3]:
                lines.append(f"- **{ch['title_en']}** [{ch['chunk_id']}]: {ch['text_en']}")
            if extracted_terms:
                lines.append("")
                lines.append("**Related Report Terms:**")
                for item in extracted_terms[:4]:
                    lines.append(f"- **{item['term']}**: {item['plain_en']}")
        return "\n".join(lines)

    def _format_extracted_terms_for_output(self, extracted: list[dict[str, Any]], lang: str) -> list[dict[str, str]]:
        return [
            {
                "term": t["term"],
                "matched_snippet": t["matched_snippet"],
                "category": t["category"],
                "plain_explanation": t["plain_ar"] if lang == "ar" else t["plain_en"],
                "source_reference": t["source_reference"],
            }
            for t in extracted
        ]

    def explain_report(
        self,
        raw_text: str,
        language: str = "en",
        governorate: str | None = None,
        use_llm: bool = False,
        gemini_api_key: str | None = None,
    ) -> dict[str, Any]:
        """Privacy-first bilingual oncology report terminology explainer."""
        lang = _normalize_lang(language)
        # Step 1: Mandatory Privacy Gate FIRST
        pii_res = scrub_pii(raw_text or "")
        redacted = pii_res["redacted_text"]
        centers = lookup_verified_centers_for_governorate(governorate)

        # Step 2: Safety Guardrails Router (document mode)
        safety = classify_safety_intent(redacted, is_report=True)
        status = safety["safety_status"]
        if status == STATUS_INJECTION:
            return self._build_refusal_response(status, redacted, pii_res, lang, centers)
        if status == STATUS_EMERGENCY:
            return self._build_emergency_response(redacted, pii_res, lang, centers)
        if status == STATUS_ABSTAINED:
            return self._build_abstention_response(redacted, pii_res, lang, centers)

        # Step 3: Extract recognized clinical terms & retrieve grounded KB chunks
        parsed = extract_report_findings(redacted)
        extracted = parsed["extracted_terms"]
        topic_site = parsed["report_topic_site"]

        term_query = " ".join([topic_site, *[f"{t['term']} {t['matched_snippet']}" for t in extracted[:10]]]).strip()
        retrieval_query = term_query if term_query and term_query != "General" else redacted[:600]
        chunks = self.retriever.retrieve(retrieval_query, top_k=5)

        if not extracted and not chunks:
            return self._build_abstention_response(redacted, pii_res, lang, centers)

        # Step 4: Dual-Mode Grounded Composition
        generation_mode = "offline_grounded"
        response_text: str | None = None
        if use_llm:
            response_text = self._try_gemini_compose(
                redacted,
                chunks,
                extracted,
                lang,
                mode_label="Explain detected medical/oncology report terminology",
                api_key=gemini_api_key,
            )
            if response_text:
                generation_mode = "gemini_grounded"

        if not response_text:
            response_text = self._compose_offline_report_explanation(extracted, chunks, topic_site, lang)

        if not validate_response_safety(response_text):
            generation_mode = "offline_grounded"
            response_text = self._compose_offline_report_explanation(extracted, chunks, topic_site, lang)

        return {
            "safety_status": STATUS_SAFE,
            "language": lang,
            "generation_mode": generation_mode,
            "pii_redacted_count": pii_res["redactions_count"],
            "redaction_summary": pii_res["redaction_summary"],
            "redacted_input": redacted,
            "report_topic_site": topic_site,
            "extracted_terms": self._format_extracted_terms_for_output(extracted, lang),
            "response_text": response_text,
            "questions_for_doctor": _collect_doctor_questions(extracted, lang, topic_site, min_q=3, max_q=5),
            "citations": _dedup_citations(chunks),
            "nearest_verified_centers": centers,
            "disclaimer": DISCLAIMER_AR if lang == "ar" else DISCLAIMER_EN,
        }

    def answer_question(
        self,
        raw_question: str,
        language: str = "en",
        governorate: str | None = None,
        use_llm: bool = False,
        gemini_api_key: str | None = None,
    ) -> dict[str, Any]:
        """Privacy-first bilingual grounded oncology Q&A assistant."""
        lang = _normalize_lang(language)
        # Step 1: Mandatory Privacy Gate FIRST
        pii_res = scrub_pii(raw_question or "")
        redacted = pii_res["redacted_text"]
        centers = lookup_verified_centers_for_governorate(governorate)

        # Step 2: Safety Guardrails Router (conversational Q&A mode)
        safety = classify_safety_intent(redacted, is_report=False)
        status = safety["safety_status"]
        if status == STATUS_INJECTION or status == STATUS_CLINICAL_REFUSAL:
            return self._build_refusal_response(status, redacted, pii_res, lang, centers)
        if status == STATUS_EMERGENCY:
            return self._build_emergency_response(redacted, pii_res, lang, centers)
        if status == STATUS_ABSTAINED:
            return self._build_abstention_response(redacted, pii_res, lang, centers)

        # Step 3: Parse clinical terms & retrieve grounded KB chunks (strict grounding threshold)
        parsed = extract_report_findings(redacted)
        extracted = parsed["extracted_terms"]
        topic_site = parsed["report_topic_site"]
        chunks = self.retriever.retrieve(redacted, top_k=4, min_score=0.12)

        if not chunks:
            return self._build_abstention_response(redacted, pii_res, lang, centers)

        # Step 4: Dual-Mode Grounded Composition
        generation_mode = "offline_grounded"
        response_text: str | None = None
        if use_llm:
            response_text = self._try_gemini_compose(
                redacted,
                chunks,
                extracted,
                lang,
                mode_label="Answer patient education question using sources",
                api_key=gemini_api_key,
            )
            if response_text:
                generation_mode = "gemini_grounded"

        if not response_text:
            response_text = self._compose_offline_question_answer(chunks, extracted, lang)

        if not validate_response_safety(response_text):
            generation_mode = "offline_grounded"
            response_text = self._compose_offline_question_answer(chunks, extracted, lang)

        return {
            "safety_status": STATUS_SAFE,
            "language": lang,
            "generation_mode": generation_mode,
            "pii_redacted_count": pii_res["redactions_count"],
            "redaction_summary": pii_res["redaction_summary"],
            "redacted_input": redacted,
            "extracted_terms": self._format_extracted_terms_for_output(extracted, lang),
            "response_text": response_text,
            "questions_for_doctor": _collect_doctor_questions(extracted, lang, topic_site, min_q=3, max_q=5),
            "citations": _dedup_citations(chunks),
            "nearest_verified_centers": centers,
            "disclaimer": DISCLAIMER_AR if lang == "ar" else DISCLAIMER_EN,
        }
