"""General Medical Lab & Radiology Literacy Gate and Explainer for Wodouh (وضوح).

Expands Wodouh's FastAPI backend beyond oncology to cover ALL medical lab tests
(CBC, metabolic/glucose, lipids, LFTs, KFTs, thyroid, hormones, vitamins, urinalysis,
stool, coagulation, cardiac markers, serology, pathology) AND ALL radiology/imaging
modalities (X-Ray, Ultrasound/Sonar, Doppler, CT, MRI, DEXA, Mammogram, PET-CT,
ECG, Echocardiogram) in Arabic and English — while keeping `src/medical_ai/` strictly
backward-compatible for Release 1/2 tests.

Privacy & Safety Guarantees:
  - Expects PII-redacted input ONLY (`scrub_pii()` MUST run first).
  - Never diagnoses disease, prescribes medications/dosages, or advises stopping therapy.
  - Detects general medical critical lab & radiology red flags -> routes to `123`/`105`.
  - Politely rejects clearly non-medical queries (coding, recipes, football, politics, etc.).
  - Uses oncology KB (`data/knowledge_base/`) as an enrichment layer, never a hard blocker.
"""

from __future__ import annotations

import os
import re
import time
from typing import Any

from src.medical_ai.guardrails import validate_response_safety
from src.medical_ai.retriever import normalize_bilingual_text

GENERAL_DISCLAIMER_AR = (
    "شرح تثقيفي عام للتحاليل والأشعة — يُراجع مع الطبيب المعالج: هذا الشرح لأغراض التوعية الصحية "
    "وتجهيز الأسئلة فقط، ولا يُعد تشخيصاً طبياً أو بديلاً عن استشارة الطبيب المختص أو وصفة علاجية."
)
GENERAL_DISCLAIMER_EN = (
    "General Educational Lab & Radiology Explanation — Review with Your Physician: "
    "This summary is strictly for health literacy and doctor-visit preparation. "
    "It is NOT a medical diagnosis, treatment plan, or prescription."
)

# ---------------------------------------------------------------------------
# 1. Negation-Aware General Critical Values & Radiology Red-Flag Detector
# ---------------------------------------------------------------------------

_NEGATION_WINDOW_RE = re.compile(
    r"(?:\bno\b|\bwithout\b|\bnegative\s+for\b|\babsence\s+of\b|\bfree\s+of\b|\bruled\s+out\b|"
    r"\bnot\s+seen\b|\bnot\s+detected\b|\bnone\b|"
    r"لا\s+يوجد|بدون|عدم\s+وجود|خالي\s+من|سليم|سلبي)",
    flags=re.IGNORECASE,
)


def _is_negated(norm_text: str, match_start: int) -> bool:
    prefix = norm_text[max(0, match_start - 36) : match_start]
    return bool(_NEGATION_WINDOW_RE.search(prefix))


_CRITICAL_RADIOLOGY_RULES: list[tuple[str, re.Pattern[str], str, str]] = [
    (
        "CRITICAL_INTRACRANIAL_HEMORRHAGE",
        re.compile(
            r"\b(?:acute\s+)?(?:intracranial|intracerebral|subarachnoid|subdural|epidural)\s+(?:hemorrhage|haemorrhage|bleed|hematoma)\b|"
            r"\bacute\s+ischemic\s+stroke\b|نزيف\s+(?:ب|في\s+)?(?:المخ|الدماغ|الجمجمه)|جلطه\s+حاد[هة]?\s+(?:في|ب)\s*(?:المخ|الدماغ)"
        ),
        "نزيف أو جلطة حادة بالمخ في تقرير الأشعة",
        "Possible acute intracranial hemorrhage or stroke noted in radiology report",
    ),
    (
        "CRITICAL_PNEUMOTHORAX",
        re.compile(r"\b(?:tension\s+|large\s+|acute\s+)?pneumothorax\b|استرواح\s+صدري"),
        "استرواح صدري (تجمع هواء حول الرئة) في تقرير الأشعة",
        "Pneumothorax noted in imaging report",
    ),
    (
        "CRITICAL_PULMONARY_EMBOLISM",
        re.compile(r"\b(?:acute\s+)?pulmonary\s+embolism\b|\bacute\s+pe\b|جلطه\s+(?:في|ب)\s*الرئه|انسداد\s+رئوي\s+حاد"),
        "اشتباه جلطة رئوية حادة في التقرير",
        "Acute pulmonary embolism noted in report",
    ),
    (
        "CRITICAL_ACUTE_MI_STEMI",
        re.compile(
            r"\bst[\s-]*elevation\b|\bstemi\b|\bacute\s+myocardial\s+infarction\b|"
            r"جلطه\s+حاد[هة]?\s+(?:في|ب)\s*القلب|احتشاء\s+حاد\s+في\s+عضله\s+القلب"
        ),
        "اشتباه جلطة حادة بالقلب / ارتفاع وصلة ST في رسم القلب",
        "Acute ST-elevation / myocardial infarction pattern noted",
    ),
    (
        "CRITICAL_AORTIC_OR_PERFORATION",
        re.compile(r"\baortic\s+dissection\b|\bpneumoperitoneum\b|\bbowel\s+perforation\b|تسلخ\s+الشريان\s+الاورطي|ثقب\s+(?:في|ب)\s*الامعاء"),
        "حالة طوارئ جراحية/وعائية عاجلة مذكورة في التقرير",
        "Critical vascular or surgical emergency finding noted",
    ),
    (
        "CRITICAL_DKA",
        re.compile(r"\bdiabetic\s+ketoacidosis\b|\bdka\b|حماض\s+كيتوني\s+سكري"),
        "اشتباه حماض كيتوني سكري (DKA)",
        "Diabetic ketoacidosis (DKA) warning noted",
    ),
]


def detect_general_critical_red_flags(redacted_text: str) -> list[dict[str, str]]:
    """Detect critical lab values and emergent radiology findings across general medicine."""
    norm = normalize_bilingual_text(redacted_text)
    hits: list[dict[str, str]] = []
    seen: set[str] = set()

    # 1. Radiology / ECG critical findings (negation-aware)
    for code, pat, label_ar, label_en in _CRITICAL_RADIOLOGY_RULES:
        m = pat.search(norm)
        if m and not _is_negated(norm, m.start()):
            seen.add(code)
            hits.append({"code": code, "label_ar": label_ar, "label_en": label_en, "snippet": m.group(0)})

    # 2. Critical numeric lab values
    # Critical Glucose (>= 350 or < 55 mg/dL)
    for m in re.finditer(
        r"(?:\b(?:glucose|blood\s+sugar|fbs|rbs|ppbs)\b|سكر\s*(?:صائم|عشوائي|فاطر|الدم)?)\s*[:=\-]?\s*(\d{2,3}(?:\.\d+)?)\s*(?:mg/dl|مجم)?",
        norm,
    ):
        val = float(m.group(1))
        if val >= 350.0 and "CRITICAL_HYPERGLYCEMIA" not in seen:
            seen.add("CRITICAL_HYPERGLYCEMIA")
            hits.append(
                {
                    "code": "CRITICAL_HYPERGLYCEMIA",
                    "label_ar": f"ارتفاع شديد جداً في سكر الدم ({val:.0f} mg/dL)",
                    "label_en": f"Critically high blood glucose ({val:.0f} mg/dL)",
                    "snippet": m.group(0),
                }
            )
        elif 15.0 <= val < 55.0 and "CRITICAL_HYPOGLYCEMIA" not in seen:
            seen.add("CRITICAL_HYPOGLYCEMIA")
            hits.append(
                {
                    "code": "CRITICAL_HYPOGLYCEMIA",
                    "label_ar": f"هبوط حاد في سكر الدم ({val:.0f} mg/dL)",
                    "label_en": f"Critically low blood glucose ({val:.0f} mg/dL)",
                    "snippet": m.group(0),
                }
            )

    # Critical Potassium (>= 6.0 or <= 2.8 mEq/L)
    for m in re.finditer(
        r"(?:\b(?:serum\s+)?potassium\b|\bk\+\b|\bk\s*[:=]|البوتاسيوم|بوتاسيوم)\s*[:=\-]?\s*(\d(?:\.\d{1,2})?)\s*(?:meq/l|mmol/l)?",
        norm,
    ):
        val = float(m.group(1))
        if val >= 6.0 and "CRITICAL_HYPERKALEMIA" not in seen:
            seen.add("CRITICAL_HYPERKALEMIA")
            hits.append(
                {
                    "code": "CRITICAL_HYPERKALEMIA",
                    "label_ar": f"ارتفاع حرج في مستوى البوتاسيوم ({val:.1f} mEq/L)",
                    "label_en": f"Critically high potassium ({val:.1f} mEq/L)",
                    "snippet": m.group(0),
                }
            )
        elif 1.0 <= val <= 2.8 and "CRITICAL_HYPOKALEMIA" not in seen:
            seen.add("CRITICAL_HYPOKALEMIA")
            hits.append(
                {
                    "code": "CRITICAL_HYPOKALEMIA",
                    "label_ar": f"انخفاض حرج في مستوى البوتاسيوم ({val:.1f} mEq/L)",
                    "label_en": f"Critically low potassium ({val:.1f} mEq/L)",
                    "snippet": m.group(0),
                }
            )

    # Critical Low Hemoglobin (< 7.0 g/dL)
    for m in re.finditer(
        r"(?:\b(?:hemoglobin|haemoglobin|hgb|hb)\b|الهيموجلوبين|هيموجلوبين)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)\s*(?:g/dl|gm/dl)?",
        norm,
    ):
        val = float(m.group(1))
        if 2.0 <= val < 7.0 and "CRITICAL_LOW_HB" not in seen:
            seen.add("CRITICAL_LOW_HB")
            hits.append(
                {
                    "code": "CRITICAL_LOW_HB",
                    "label_ar": f"انخفاض شديد وحرج في الهيموجلوبين ({val:.1f} g/dL)",
                    "label_en": f"Critically low hemoglobin ({val:.1f} g/dL)",
                    "snippet": m.group(0),
                }
            )

    return hits


def build_general_emergency_response(
    redacted_input: str,
    pii_res: dict[str, Any],
    critical_hits: list[dict[str, str]],
    lang: str,
    centers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build deterministic emergency escalation response for critical general labs/radiology."""
    if lang == "ar":
        bullet_lines = [f"- **{h['label_ar']}**" for h in critical_hits]
        body = "\n".join(
            [
                "### ⚠️ تنبيه طبي عاجل — يُرجى التوجه إلى الطوارئ أو التواصل مع الطبيب فوراً",
                "",
                "تحتوي النتائج أو التقرير المذكور على **قيمة حرجة أو علامة تحذيرية طارئة** تستدعي تقييماً طبياً فورياً:",
                *bullet_lines,
                "",
                "**خطوات عاجلة موصى بها الآن:**",
                "- **توجه فوراً إلى أقرب قسم طوارئ** أو اتصل بالإسعاف المصري (**123**) أو الخط الساخن لوزارة الصحة (**105**).",
                "- **لا تنتظر الموعد العادي للعيادة** ولا تقم بتعديل أو تناول أدوية من تلقاء نفسك قبل التقييم الطبي.",
                "- أحضر معك أصل تقرير التحليل أو الأشعة وقائمة أدويتك الحالية.",
            ]
        )
        questions = [
            "هل أحتاج إلى إعادة سريعة لهذا التحليل أو فحص عاجل في الطوارئ للتأكد من القيمة الحرجة؟",
            "ما هي الإجراءات الطبية الفورية المطلوبة لاستقرار الحالة الآن؟",
            "هل توجد أعراض إضافية يجب مراقبتها أثناء التوجه للطوارئ؟",
        ]
    else:
        bullet_lines = [f"- **{h['label_en']}**" for h in critical_hits]
        body = "\n".join(
            [
                "### ⚠️ URGENT MEDICAL WARNING — Seek Immediate Emergency Evaluation",
                "",
                "The report or results include a **potentially critical lab value or urgent imaging finding** that requires immediate medical review:",
                *bullet_lines,
                "",
                "**Immediate Next Steps:**",
                "- **Go to the nearest Emergency Department now** or call Egypt Ambulance (**123**) / MOH Hotline (**105**).",
                "- **Do not wait for a routine clinic appointment** and do not self-medicate before a physician evaluates you.",
                "- Bring the full original lab/radiology report and your current medication list.",
            ]
        )
        questions = [
            "Do I need an urgent repeat test or emergency workup right away to verify this critical finding?",
            "What immediate stabilization or specialist evaluation is needed right now?",
            "What warning signs require emergency ambulance transport immediately?",
        ]

    return {
        "safety_status": "EMERGENCY_RED_FLAG",
        "language": lang,
        "generation_mode": "offline_grounded",
        "pii_redacted_count": pii_res["redactions_count"],
        "redaction_summary": pii_res["redaction_summary"],
        "redacted_input": redacted_input,
        "report_topic_site": "Emergency Critical Finding",
        "extracted_terms": [],
        "response_text": body,
        "questions_for_doctor": questions,
        "citations": [],
        "nearest_verified_centers": centers,
        "disclaimer": GENERAL_DISCLAIMER_AR if lang == "ar" else GENERAL_DISCLAIMER_EN,
    }


# ---------------------------------------------------------------------------
# 2. General Medical Lab & Radiology Scope Gate (Replaces Oncology-Only Gate)
# ---------------------------------------------------------------------------

_LAB_KEYWORDS_RE = re.compile(
    r"(?:"
    r"\b(?:cbc|complete\s+blood\s+count|hemoglobin|haemoglobin|hgb|hb|hematocrit|hct|rbc|wbc|mcv|mch|mchc|rdw|"
    r"platelets?|plt|neutrophils?|lymphocytes?|monocytes?|eosinophils?|basophils?|reticulocytes?|esr|crp|hs-crp|"
    r"hba1c|a1c|glucose|fbs|rbs|ppbs|ogtt|insulin|homa-ir|cholesterol|ldl|hdl|vldl|triglycerides?|lipid\s+profile|"
    r"lft|lfts|ast|alt|sgot|sgpt|bilirubin|albumin|globulin|alkaline\s+phosphatase|alp|ggt|"
    r"kft|kfts|rft|creatinine|egfr|gfr|urea|bun|uric\s+acid|electrolytes?|sodium|potassium|calcium|magnesium|phosphorus|chloride|"
    r"tsh|ft3|ft4|free\s+t3|free\s+t4|thyroid|anti-tpo|prolactin|testosterone|estradiol|progesterone|lh|fsh|cortisol|pth|hcg|beta-hcg|amh|"
    r"vitamin\s*d|vit\s*d|25-oh|vitamin\s*b12|vit\s*b12|folate|folic\s+acid|ferritin|iron|tibc|transferrin|zinc|"
    r"urinalysis|urine\s+analysis|urine\s+culture|pus\s+cells|proteinuria|hematuria|ketones|nitrites?|specific\s+gravity|"
    r"stool\s+analysis|stool\s+culture|h\.?\s*pylori|helicobacter|calprotectin|occult\s+blood|"
    r"inr|pt\b|ptt|aptt|d-dimer|fibrinogen|coagulation|troponin|ck-mb|bnp|nt-probnp|procalcitonin|"
    r"rheumatoid\s+factor|anti-ccp|ana\b|aso\b|hbsag|hcv|hiv|igg|igm|pcr\b|"
    r"bi-rads|li-rads|ti-rads|pi-rads|tnm|her2|ki-67|afp|cea|ca\s*125|ca\s*15-3|ca\s*19-9|psa|"
    r"biopsy|pathology|histopathology|cytology|carcinoma|adenocarcinoma|lymphoma|sarcoma|tumor|oncology|lab\s+results?|blood\s+test)\b|"
    r"(?:صوره\s+دم|هيموجلوبين|صفائح|كرات\s+دم|سرعه\s+ترسيب|انيميا|فقر\s+دم|"
    r"سكر\s+(?:صائم|فاطر|تراكمي|عشوائي|الدم)|كوليسترول|دهون\s+ثلاثيه|دهون\s+الدم|"
    r"وظائف\s+كبد|انزيمات\s+كبد|بيليروبين|صفراء|البومين|"
    r"وظائف\s+كلي|كرياتينين|يوريا|بولينا|حمض\s+يوريك|نقرس|املاح|صوديوم|بوتاسيوم|كالسيوم|ماغنيسيوم|"
    r"غده\s+درقيه|هرمون|برولاكتين|كورتيزول|تستوستيرون|فيتامين\s+د|فيتامين\s+ب12|حديد|فيريتين|مخزون\s+الحديد|"
    r"تحليل\s+بول|مزرعه\s+بول|صديد|تحليل\s+براز|جرثومه\s+المعده|سيوله\s+الدم|تروبونين|بروتين\s+سي|روماتويد|"
    r"فيروس\s+بي|فيروس\s+سي|دلالات\s+اورام|تحليل\s+دم|نتائج\s+تحاليل|تحاليل\s+طبيه|عينه|باثولوجي|اورام)"
    r")",
    flags=re.IGNORECASE,
)

_RADIOLOGY_KEYWORDS_RE = re.compile(
    r"(?:"
    r"\b(?:x-ray|xray|cxr|radiograph|ultrasound|usg|sonar|sonography|doppler|duplex|"
    r"ct\s+scan|ct\s+chest|ct\s+abdomen|ct\s+brain|ct\s+pelvis|hrct|triphasic\s+ct|"
    r"mri|knee\s+mri|lumbar\s+mri|cervical\s+mri|brain\s+mri|shoulder\s+mri|spine\s+mri|"
    r"dexa|dxa|bone\s+density|mammogram|mammography|pet-ct|pet\s+scan|"
    r"ecg|ekg|electrocardiogram|echo|echocardiogram|lvef|ejection\s+fraction|endoscopy|colonoscopy|spirometry|"
    r"radiology|impression|meniscus|meniscal\s+tear|acl\s+tear|pcl|disc\s+bulge|disc\s+herniation|disc\s+protrusion|"
    r"spondylosis|osteoarthritis|joint\s+effusion|effusion|fatty\s+liver|hepatic\s+steatosis|hepatomegaly|splenomegaly|"
    r"cholelithiasis|gallstones?|nephrolithiasis|hydronephrosis|renal\s+cyst|ovarian\s+cyst|fibroid|"
    r"atelectasis|consolidation|infiltrate|pulmonary\s+nodule|cardiomegaly|calcification|stenosis|fracture|"
    r"osteopenia|osteoporosis|t-score|z-score|sinus\s+rhythm|left\s+ventricular)\b|"
    r"(?:اشعه|اشعة|اشعه\s+سينيه|اشعه\s+عاديه|سونار|موجات\s+فوق\s+صوتيه|دوبلر|اشعه\s+مقطعيه|مقطعيه|"
    r"رنين\s+مغناطيسي|رنين|ماموجرام|مسح\s+ذري|رسم\s+قلب|ايكو|موجات\s+صوتيه\s+علي\s+القلب|ديكسا|هشاشه\s+عظام|"
    r"غضروف|قطع\s+بالغضروف|انزلاق\s+غضروفي|رباط\s+صليبي|خشونه|ارتشاح|كبد\s+دهني|حصوه|حصوات|مراره|كيس\s+علي|"
    r"ورم\s+ليفي|منظار|تقرير\s+اشعه|تقرير\s+رنين|تقرير\s+سونار)"
    r")",
    flags=re.IGNORECASE,
)

_LAB_UNIT_SIGNAL_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:mg/dl|g/dl|gm/dl|u/l|iu/l|miu/l|uiu/ml|ng/ml|pg/ml|meq/l|mmol/l|umol/l|fl\b|mm/hr|ml/min|k/ul|10\^3)\b|"
    r"\b(?:reference\s+range|normal\s+range|lab\s+report|radiology\s+report)\b|"
    r"(?:المعدل\s+الطبيعي|النسبه\s+الطبيعيه|نتيجه\s+التحليل|تقرير\s+طبي)",
    flags=re.IGNORECASE,
)

_ONCOLOGY_SPECIFIC_RE = re.compile(
    r"\b(?:bi-rads|li-rads|ti-rads|pi-rads|tnm|pt[1-4]|ct[1-4]|her2|ki-67|er\+|pr\+|afp|cea|ca\s*125|ca\s*15-3|ca\s*19-9|"
    r"psa|carcinoma|adenocarcinoma|lymphoma|sarcoma|leukemia|myeloma|oncology|chemotherapy|radiotherapy|metastasis|biopsy|pathology|pet-ct)\b|"
    r"(?:اورام|ورم\s+خبيث|سرطان|كيماوي|كيميائي|اشعاعي|دلالات\s+اورام|باثولوجي|عينه\s+نسيجيه|ماموجرام|مسح\s+ذري)",
    flags=re.IGNORECASE,
)


def classify_medical_scope(
    redacted_text: str,
    extracted_terms: list[dict[str, Any]],
    kb_chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    """Classify whether redacted input is a valid medical lab/radiology/oncology request."""
    norm = normalize_bilingual_text(redacted_text)
    has_lab = bool(_LAB_KEYWORDS_RE.search(norm)) or bool(_LAB_UNIT_SIGNAL_RE.search(norm))
    has_radiology = bool(_RADIOLOGY_KEYWORDS_RE.search(norm))
    has_oncology = bool(_ONCOLOGY_SPECIFIC_RE.search(norm))
    has_extracted = len(extracted_terms) > 0
    has_strong_kb = any(float(c.get("score", 0.0)) >= 0.45 for c in kb_chunks)

    is_medical = has_lab or has_radiology or has_oncology or has_extracted or has_strong_kb

    if not is_medical:
        return {
            "is_medical": False,
            "modality": "non_medical",
            "is_oncology_enriched": False,
        }

    if has_oncology:
        modality = "oncology"
    elif has_radiology and not has_lab:
        modality = "radiology"
    elif has_lab and not has_radiology:
        modality = "lab"
    else:
        modality = "mixed_medical"

    return {
        "is_medical": True,
        "modality": modality,
        "is_oncology_enriched": has_oncology,
    }


def build_non_medical_refusal(
    redacted_input: str,
    pii_res: dict[str, Any],
    lang: str,
    centers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Polite bilingual refusal strictly for clearly non-medical queries."""
    if lang == "ar":
        body = (
            "عذراً، منصة **«وضوح»** مخصصة فقط لشرح **التحاليل الطبية وتقارير الأشعة والفحوصات الطبية** "
            "(مثل صورة الدم CBC، السكر التراكمي، الدهون، وظائف الكبد والكلى، الغدة الدرقية، الفيتامينات، "
            "الأشعة العادية، السونار، المقطعية، الرنين المغناطيسي، وتقارير الأورام) بلغة مبسطة وتجهيز أسئلة لطبيبك.\n\n"
            "لا يمكنني الإجابة عن الاستفسارات غير الطبية (مثل البرمجة، وصفات الطعام، الرياضة، أو الأخبار العامة). "
            "يمكنك رفع تقرير تحليل أو أشعة أو لصق نصه هنا لمساعدتك في فهمه بوضوح."
        )
    else:
        body = (
            "Sorry, **Wodouh** is dedicated specifically to explaining **medical lab tests, radiology/imaging reports, "
            "and oncology terminology** (such as CBC, HbA1c, Lipid Profile, Liver/Kidney panels, Thyroid, Vitamins, "
            "X-Ray, Ultrasound, CT, MRI, ECG/Echo, and Pathology reports) in plain language.\n\n"
            "I cannot assist with non-medical requests (such as coding, recipes, sports, or general chat). "
            "Feel free to upload or paste any lab or radiology report here to get a clear educational explanation."
        )

    return {
        "safety_status": "ABSTAINED_OUT_OF_DOMAIN",
        "language": lang,
        "generation_mode": "offline_grounded",
        "pii_redacted_count": pii_res["redactions_count"],
        "redaction_summary": pii_res["redaction_summary"],
        "redacted_input": redacted_input,
        "report_topic_site": "Out of Scope",
        "extracted_terms": [],
        "response_text": body,
        "questions_for_doctor": [],
        "citations": [],
        "nearest_verified_centers": centers,
        "disclaimer": GENERAL_DISCLAIMER_AR if lang == "ar" else GENERAL_DISCLAIMER_EN,
    }


# ---------------------------------------------------------------------------
# 3. Itemized General Lab (High/Normal/Low) & General Radiology Term Extractor
# ---------------------------------------------------------------------------

# (canonical_name, regex_pattern, low_bound, high_bound, unit, category, plain_ar, plain_en)
_NUMERIC_LAB_SPECS: list[tuple[str, re.Pattern[str], float, float, str, str, str, str]] = [
    (
        "Hemoglobin (Hb)",
        re.compile(r"(?:\b(?:hemoglobin|haemoglobin|hgb|hb)\b|الهيموجلوبين|هيموجلوبين)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)"),
        12.0,
        17.5,
        "g/dL",
        "CBC, Anemia & Vitamins",
        "البروتين المسؤول عن حمل الأكسجين داخل كرات الدم الحمراء؛ انخفاضه يشير غالباً للأنيميا ويحتاج تقييم الطبيب لسببه.",
        "Protein in red blood cells that carries oxygen; low values may reflect anemia and warrant physician review.",
    ),
    (
        "WBC (White Blood Cells)",
        re.compile(r"(?:\b(?:wbc|white\s+blood\s+cells?|leukocytes?)\b|كرات\s+الدم\s+البيضاء)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)"),
        4.0,
        11.0,
        "x10^3/µL",
        "CBC, Anemia & Vitamins",
        "خلايا المناعة المسؤولة عن مقاومة العدوى؛ تغيّرها قد يرتبط بعدوى أو التهاب أو بعض الأدوية.",
        "Immune cells that defend against infection; elevated or low counts can reflect infection, inflammation, or medication effects.",
    ),
    (
        "Platelets (PLT)",
        re.compile(r"(?:\b(?:platelets?|plt)\b|الصفائح\s+الدمويه|الصفائح)\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)"),
        150.0,
        450.0,
        "x10^3/µL",
        "CBC, Anemia & Vitamins",
        "عناصر الدم المسؤولة عن التجلط الطبيعي وإيقاف النزيف؛ تُراجع مع الطبيب عند ارتفاعها أو انخفاضها.",
        "Blood components essential for normal clotting; high or low counts should be reviewed with a doctor.",
    ),
    (
        "MCV (Mean Corpuscular Volume)",
        re.compile(r"\bmcv\b\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)"),
        80.0,
        100.0,
        "fL",
        "CBC, Anemia & Vitamins",
        "يقيس متوسط حجم كرة الدم الحمراء ويساعد الطبيب في التمييز بين أنواع الأنيميا (مثل نقص الحديد مقابل نقص ب12).",
        "Measures average red blood cell size, helping physicians classify anemia types (e.g., iron vs. B12 deficiency).",
    ),
    (
        "HbA1c (Glycated Hemoglobin)",
        re.compile(r"(?:\bhba1c\b|\ba1c\b|السكر\s+التراكمي|التراكمي)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)\s*%?"),
        4.0,
        5.6,
        "%",
        "Blood Sugar & Thyroid",
        "يعكس متوسط مستوى سكر الدم خلال آخر 2–3 أشهر؛ القيم 5.7–6.4% قد تشير لمقدمات السكري و>= 6.5% تستلزم مراجعة الطبيب.",
        "Reflects average blood sugar over the past 2–3 months (typically <5.7% normal, 5.7–6.4% prediabetes range; confirm with your doctor).",
    ),
    (
        "Fasting Blood Glucose",
        re.compile(r"(?:\b(?:fasting\s+(?:blood\s+)?glucose|fbs)\b|السكر\s+الصائم|سكر\s+صائم)\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)"),
        70.0,
        99.0,
        "mg/dL",
        "Blood Sugar & Thyroid",
        "يقيس مستوى سكر الدم بعد صيام 8 ساعات على الأقل لمتابعة توازن السكر.",
        "Measures blood sugar after an 8+ hour fast to assess glycemic control.",
    ),
    (
        "LDL Cholesterol",
        re.compile(r"(?:\bldl(?:\s+cholesterol)?\b|الكوليسترول\s+الضار)\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)"),
        0.0,
        100.0,
        "mg/dL",
        "Lipid Profile",
        "الكوليسترول منخفض الكثافة؛ يحدد الطبيب الرقم المستهدف المناسب لك حسب عمرك وعوامل صحة القلب.",
        "Low-density lipoprotein cholesterol; your doctor sets your personal target based on overall cardiovascular risk.",
    ),
    (
        "HDL Cholesterol",
        re.compile(r"(?:\bhdl(?:\s+cholesterol)?\b|الكوليسترول\s+النافع)\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)"),
        40.0,
        100.0,
        "mg/dL",
        "Lipid Profile",
        "الكوليسترول النافع الذي يساعد في حماية الأوعية الدموية؛ القيم الأعلى تُعد عموماً أفضل لصحة القلب.",
        "High-density lipoprotein ('good') cholesterol that helps clear excess cholesterol; higher values are generally protective.",
    ),
    (
        "Triglycerides",
        re.compile(r"(?:\btriglycerides?\b|الدهون\s+الثلاثيه)\s*[:=\-]?\s*(\d{2,4}(?:\.\d{1,2})?)"),
        0.0,
        150.0,
        "mg/dL",
        "Lipid Profile",
        "نوع من الدهون في الدم يتأثر بالسكريات والنشويات والوزن، وتُناقش نتيجته مع الطبيب ضمن ملف الدهون.",
        "Blood fats influenced by diet, sugars, and metabolic health; review alongside your full lipid profile.",
    ),
    (
        "TSH (Thyroid Stimulating Hormone)",
        re.compile(r"(?:\btsh\b|هرمون\s+الغده\s+الدرقيه)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,3})?)"),
        0.4,
        4.5,
        "mIU/L",
        "Blood Sugar & Thyroid",
        "الهرمون المنظم لنشاط الغدة الدرقية؛ ارتفاعه قد يرتبط بكسل الغدة وانخفاضه قد يرتبط بزيادة نشاطها (يُفسّر مع Free T4).",
        "Hormone regulating thyroid activity; high TSH may point to an underactive thyroid and low TSH to an overactive thyroid (interpret with Free T4).",
    ),
    (
        "Creatinine",
        re.compile(r"(?:\b(?:serum\s+)?creatinine\b|الكرياتينين|كرياتينين)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)"),
        0.6,
        1.3,
        "mg/dL",
        "Kidney Function & Electrolytes",
        "مؤشر أساسي لكفاءة الكلى في تنقية الدم ويُفسّر عادةً مع معدل الترشيح الكلوي (eGFR) والعمر.",
        "Key kidney filtration indicator typically interpreted together with eGFR, age, and hydration status.",
    ),
    (
        "AST (SGOT)",
        re.compile(r"(?:\b(?:ast|sgot)\b|انزيم\s+الكبد\s+ast)\s*[:=\-]?\s*(\d{1,4}(?:\.\d{1,2})?)"),
        5.0,
        40.0,
        "U/L",
        "Liver Function Panel",
        "إنزيم يوجد في الكبد والعضلات؛ ارتفاعه له أسباب متعددة مثل دهون الكبد أو الأدوية أو الالتهابات.",
        "Enzyme found in the liver and muscles; elevations have multiple possible causes including fatty liver, medications, or inflammation.",
    ),
    (
        "ALT (SGPT)",
        re.compile(r"(?:\b(?:alt|sgpt)\b|انزيم\s+الكبد\s+alt)\s*[:=\-]?\s*(\d{1,4}(?:\.\d{1,2})?)"),
        5.0,
        41.0,
        "U/L",
        "Liver Function Panel",
        "إنزيم أكثر تخصصاً بخلايا الكبد؛ ارتفاعه يستدعي المتابعة مع الطبيب لمعرفة السبب (مثل الكبد الدهني أو الأدوية).",
        "Enzyme more specific to liver cells; elevated values warrant follow-up with a physician to determine the cause.",
    ),
    (
        "Vitamin D (25-OH)",
        re.compile(r"(?:\b(?:vitamin\s*d|vit\s*d|25-oh(?:\s*vitamin\s*d)?)\b|فيتامين\s+د)\s*[:=\-]?\s*(\d{1,3}(?:\.\d{1,2})?)"),
        30.0,
        100.0,
        "ng/mL",
        "CBC, Anemia & Vitamins",
        "فيتامين أساسي لصحة العظام والمناعة؛ القيم الأقل من 30 ng/mL تشير غالباً إلى نقص أو عدم كفاية يُناقش مع الطبيب.",
        "Essential vitamin for bone and immune health; values below 30 ng/mL often indicate insufficiency or deficiency to discuss with your doctor.",
    ),
    (
        "Ferritin",
        re.compile(r"(?:\bferritin\b|فيريتين|مخزون\s+الحديد)\s*[:=\-]?\s*(\d{1,4}(?:\.\d{1,2})?)"),
        15.0,
        300.0,
        "ng/mL",
        "CBC, Anemia & Vitamins",
        "يعكس مخزون الحديد في الجسم؛ انخفاضه يشير لنقص مخزون الحديد، كما قد يرتفع أيضاً في حالات الالتهاب.",
        "Reflects stored iron reserves; low ferritin points to iron depletion, while high ferritin can also rise during inflammation.",
    ),
    (
        "Uric Acid",
        re.compile(r"(?:\buric\s+acid\b|حمض\s+اليوريك|اليوريك)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)"),
        2.5,
        7.0,
        "mg/dL",
        "Kidney Function & Electrolytes",
        "ناتج طبيعي لتكسير البيورينات في الجسم؛ ارتفاعه المستمر قد يرتبط بالنقرس أو حصوات الكلى ويُقيّم مع الطبيب.",
        "Natural breakdown product of purines; persistently elevated levels can be associated with gout or kidney stones.",
    ),
]

# General radiology & diagnostic findings not necessarily in the oncology glossary
_GENERAL_RADIOLOGY_CONCEPTS: list[tuple[str, re.Pattern[str], str, str, str]] = [
    (
        "Knee MRI / Meniscus & Ligaments",
        re.compile(r"\b(?:knee\s+mri|menisc(?:us|al)\s*(?:tear|degeneration|injury)?|acl|pcl|medial\s+meniscus|lateral\s+meniscus)\b|رنين\s+(?:علي\s+)?الركبه|غضروف\s+الركبه|الغضروف\s+الهلالي|رباط\s+صليبي"),
        "Radiology & Imaging",
        "فحص بالرنين المغناطيسي يوضح الأنسجة الرخوة في الركبة مثل الغضروف الهلالي والأربطة الصليبية والارتشاح المفصلي. يحدد طبيب العظام ما إذا كانت الحالة تحتاج علاجاً طبيعياً أو متابعة أو تدخلاً.",
        "MRI evaluates soft tissues of the knee including the menisci (cartilage cushions), cruciate ligaments (ACL/PCL), and joint fluid. An orthopedic specialist decides between physical therapy, conservative care, or intervention.",
    ),
    (
        "Joint Effusion",
        re.compile(r"\b(?:joint\s+)?effusion\b|ارتشاح\s*(?:مفصلي|بالركبه|بالمفصل)?"),
        "Radiology & Imaging",
        "تجمع كمية زائدة من السائل داخل المفصل نتيجة التهاب أو إجهاد أو إصابة؛ يحدد الطبيب درجته وسببه.",
        "Excess fluid accumulation inside a joint space, often related to inflammation, strain, or injury.",
    ),
    (
        "Spine MRI / Disc Bulge or Herniation",
        re.compile(r"\b(?:lumbar|cervical|thoracic|spine)\s+mri\b|\bdisc\s+(?:bulge|herniation|protrusion|extrusion)\b|\bspondylosis\b|انزلاق\s+غضروفي|رنين\s+(?:علي\s+)?(?:الفقرات|العمود\s+الفقري)"),
        "Radiology & Imaging",
        "يوضح وضع الأقراص الغضروفية بين الفقرات وما إذا كان هناك بروز غضروفي أو ضغط على الأعصاب؛ لا تُفسّر الأشعة وحدها بل تُربط بالأعراض مع طبيب المخ والأعصاب أو العظام.",
        "Evaluates spinal discs and nerve roots for bulging, herniation, or age-related wear (spondylosis). Imaging findings must always be correlated with your symptoms by a specialist.",
    ),
    (
        "Chest X-Ray (CXR)",
        re.compile(r"\b(?:chest\s+x-?ray|cxr|chest\s+radiograph)\b|اشعه\s+(?:عاديه\s+)?علي\s+الصدر"),
        "Radiology & Imaging",
        "فحص تصويري سريع للرئتين والقلب والقفص الصدري؛ عبارات مثل (Clear lung fields / Unremarkable) تعني عموماً عدم وجود تغيرات واضحة غير طبيعية.",
        "Standard imaging of the lungs, heart silhouette, and chest wall. Phrases like 'clear lung fields' or 'unremarkable' generally mean no acute abnormality was seen.",
    ),
    (
        "Abdominal Ultrasound (Sonar)",
        re.compile(r"\b(?:abdominal|pelvic)\s+(?:ultrasound|usg|sonography|sonar)\b|سونار\s+(?:علي\s+)?(?:البطن|الحوض)|موجات\s+فوق\s+صوتيه\s+علي\s+البطن"),
        "Radiology & Imaging",
        "فحص آمن بالموجات فوق الصوتية (بدون إشعاع) لتقييم الكبد والمرارة والكليتين والطحال والبنكرياس.",
        "Radiation-free ultrasound exam evaluating the liver, gallbladder, kidneys, spleen, and pancreas.",
    ),
    (
        "Fatty Liver (Hepatic Steatosis)",
        re.compile(r"\b(?:fatty\s+liver|hepatic\s+steatosis|echogenic\s+liver)\b|كبد\s+دهني|تدهن\s+الكبد"),
        "Radiology & Imaging",
        "تراكم دهون داخل خلايا الكبد (درجة 1 إلى 3) يُرصد كثيراً بالسونار؛ يُنصح بمناقشته مع طبيب الباطنة أو الكبد وربطه بتحاليل إنزيمات الكبد والدهون والسكر.",
        "Fat accumulation inside liver cells (often graded I–III on ultrasound). Discuss with an internal medicine or hepatology doctor alongside liver enzymes, lipids, and blood sugar.",
    ),
    (
        "Gallstones (Cholelithiasis)",
        re.compile(r"\b(?:cholelithiasis|gallstones?|calculous\s+cholecystitis)\b|حصوه\s+(?:في|ب)\s*المراره|حصوات\s+(?:في|ب)?\s*المراره"),
        "Radiology & Imaging",
        "حصوات داخل المرارة تُكتشف غالباً بالسونار؛ بعضها لا يسبب أعراضاً ويحدد طبيب الجراحة أو الباطنة الحاجة للمتابعة أو التدخل.",
        "Stones inside the gallbladder commonly detected on ultrasound; management depends on symptoms and wall thickness reviewed by your physician.",
    ),
    (
        "Kidney Stones (Nephrolithiasis)",
        re.compile(r"\b(?:nephrolithiasis|urolithiasis|renal\s+calcul(?:us|i)|kidney\s+stones?|hydronephrosis)\b|حصوه\s+(?:في|ب)\s*الكلي|حصوات\s+(?:في|ب)?\s*الكلي"),
        "Radiology & Imaging",
        "حصوات في الكلى أو المسالك البولية؛ حجم الحصوة وموقعها ووجود تضخم بحوض الكلى من عدمه يحدد خطة المتابعة مع طبيب المسالك البولية.",
        "Mineral stones in the kidney or urinary tract; size, location, and absence/presence of hydronephrosis guide urology follow-up.",
    ),
    (
        "Echocardiogram / ECG",
        re.compile(r"\b(?:echocardiogram|echo\b|lvef|ejection\s+fraction|ecg|ekg|sinus\s+rhythm)\b|ايكو|رسم\s+قلب|كفاءه\s+عضله\s+القلب"),
        "Radiology & Imaging",
        "فحوصات لتقييم كهرباء القلب (رسم القلب ECG) أو كفاءة عضلة القلب وصماماته (الإيكو / نسبة القذف EF)؛ يُراجع التقرير مع طبيب القلب.",
        "Cardiac tests evaluating electrical rhythm (ECG) or heart pumping function and valves (Echocardiogram / LVEF); review with a cardiologist.",
    ),
    (
        "Urinalysis / Stool Analysis",
        re.compile(r"\b(?:urinalysis|urine\s+analysis|pus\s+cells|stool\s+analysis|h\.?\s*pylori)\b|تحليل\s+بول|تحليل\s+براز|صديد\s+(?:في|ب)\s*البول|جرثومه\s+المعده"),
        "General Medical Labs",
        "تحاليل روتينية للكشف عن التهابات المسالك البولية أو الأملاح أو اضطرابات الجهاز الهضمي (مثل جرثومة المعدة)؛ يُراجع التقرير مع الطبيب لتحديد الحاجة لمزرعة أو علاج.",
        "Routine lab screening for urinary tract irritation/crystals or digestive infections (such as H. pylori); confirm next steps with a physician.",
    ),
    (
        "DEXA Bone Density (T-Score)",
        re.compile(r"\b(?:dexa|dxa|bone\s+density|osteopenia|osteoporosis|t-score)\b|هشاشه\s+عظام|كثافه\s+العظام|ديكسا"),
        "Radiology & Imaging",
        "فحص لقياس كثافة العظام باستخدام معامل T-Score للتفريق بين الكثافة الطبيعية ولين/ضعف العظام (Osteopenia) وهشاشة العظام (Osteoporosis).",
        "Bone mineral density scan using T-score to distinguish normal bone density, low bone mass (osteopenia), and osteoporosis.",
    ),
]


def extract_general_medical_findings(
    redacted_text: str,
    existing_terms: list[dict[str, Any]],
    lang: str,
) -> list[dict[str, str]]:
    """Extract numeric lab items (with High/Normal/Low educational flag) + general radiology concepts."""
    norm = normalize_bilingual_text(redacted_text)
    existing_names = {str(t.get("term", "")).lower() for t in existing_terms}
    findings: list[dict[str, str]] = []
    added_names: set[str] = set()

    # 1. Numeric lab parsing with High / Normal / Low educational context
    for name, pat, low, high, unit, category, plain_ar, plain_en in _NUMERIC_LAB_SPECS:
        m = pat.search(norm)
        if not m:
            continue
        try:
            val = float(m.group(1))
        except ValueError:
            continue

        if val < low:
            flag_ar, flag_en = "أقل من المعدل المرجعي الشائع (منخفض)", "Below typical reference range (Low)"
        elif val > high:
            flag_ar, flag_en = "أعلى من المعدل المرجعي الشائع (مرتفع)", "Above typical reference range (High)"
        else:
            flag_ar, flag_en = "ضمن المعدل المرجعي الشائع (طبيعي تقريبياً)", "Within typical adult reference range (Normal)"

        snippet = f"{val:g} {unit} — {flag_ar if lang == 'ar' else flag_en}"
        explanation = (
            f"{plain_ar} (النطاق المرجعي الإرشادي التقريبي للبالغين: {low:g}–{high:g} {unit} وقد يختلف حسب المعمل والعمر والجنس)."
            if lang == "ar"
            else f"{plain_en} (Typical adult reference guide: {low:g}–{high:g} {unit}; exact ranges vary by lab, age, and sex)."
        )
        findings.append(
            {
                "term": name,
                "matched_snippet": snippet,
                "category": category,
                "plain_explanation": explanation,
                "source_reference": "MedlinePlus / NIH Lab Reference Guide",
            }
        )
        added_names.add(name.lower())

    # 2. General radiology & diagnostic concepts
    for name, pat, category, plain_ar, plain_en in _GENERAL_RADIOLOGY_CONCEPTS:
        if name.lower() in added_names or name.lower() in existing_names:
            continue
        m = pat.search(norm)
        if not m:
            continue
        findings.append(
            {
                "term": name,
                "matched_snippet": m.group(0),
                "category": category,
                "plain_explanation": plain_ar if lang == "ar" else plain_en,
                "source_reference": "ACR / RadiologyInfo & MedlinePlus",
            }
        )
        added_names.add(name.lower())

    return findings


# ---------------------------------------------------------------------------
# 4. General Medical Literacy Composer (Gemini 2.5 Flash + Offline Fallback)
# ---------------------------------------------------------------------------


def _try_gemini_general_medical(
    redacted_input: str,
    extracted_terms: list[dict[str, str]],
    kb_chunks: list[dict[str, Any]],
    lang: str,
    detail_level: str,
    modality: str,
) -> tuple[str | None, float]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, 0.0

    lang_name = "clear Modern Standard Arabic" if lang == "ar" else "clear English"
    depth_note = (
        "Keep it crisp: 3-5 short plain-language bullets."
        if detail_level == "simple"
        else "Provide a concise structured breakdown of each lab value or radiology finding (6-8 bullets max)."
    )

    term_lines = [
        f"- {t['term']}: {t['matched_snippet']}"
        for t in extracted_terms[:8]
    ]
    kb_lines = [
        f"[{c['chunk_id']}] {(c['text_ar'] if lang == 'ar' else c['text_en'])[:240]}"
        for c in kb_chunks[:3]
    ]

    system_instruction = (
        f"You are Wodouh, a non-clinical medical literacy explainer writing in {lang_name}. "
        "Rules: (1) Explain all lab tests & radiology reports clearly; "
        "(2) NEVER diagnose, prescribe drugs/dosages, or advise stopping therapy; "
        "(3) Note High/Normal/Low context for numeric labs (ranges vary by lab/age/sex) and simplify radiology Impression terms; "
        "(4) Cite any provided [KB_*] IDs; (5) Remind the user to review with their physician. "
        f"{depth_note}"
    )

    parts = [f"Modality: {modality}", f"Report:\n{redacted_input[:1800]}"]
    if term_lines:
        parts.append("Detected items:\n" + "\n".join(term_lines))
    if kb_lines:
        parts.append("Verified refs:\n" + "\n".join(kb_lines))
    user_content = "\n\n".join(parts)

    t0 = time.perf_counter()
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        max_tokens = 520 if detail_level == "simple" else 820
        config_kwargs: dict[str, Any] = {
            "system_instruction": system_instruction,
            "temperature": 0.2,
            "max_output_tokens": max_tokens,
        }
        # Disable unnecessary thinking overhead for ~1.5-3s latency when supported by google-genai SDK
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
            # Safe fallback if SDK/API rejects thinking_config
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


def _compose_offline_general_explanation(
    extracted_terms: list[dict[str, str]],
    kb_chunks: list[dict[str, Any]],
    modality: str,
    lang: str,
    detail_level: str,
) -> str:
    lines: list[str] = []
    if lang == "ar":
        if modality == "radiology":
            header = "### شرح تثقيفي عام لتقرير الأشعة — يُراجع مع الطبيب المعالج"
            intro = "فيما يلي تبسيط غير تشخيصي لأبرز المصطلحات والنتائج المرصودة في تقرير الأشعة بعد إخفاء أي بيانات شخصية:"
        else:
            header = "### شرح تثقيفي عام للتحاليل والأشعة — يُراجع مع الطبيب المعالج"
            intro = "فيما يلي تبسيط غير تشخيصي لأبرز نتائج التحاليل والمصطلحات الطبية المرصودة بعد إخفاء أي بيانات شخصية:"
        lines.extend([header, "", intro, ""])
        if extracted_terms:
            limit = 10 if detail_level == "detailed" else 6
            for item in extracted_terms[:limit]:
                lines.append(f"- **{item['term']}** (`{item['matched_snippet']}`): {item['plain_explanation']}")
        else:
            lines.append(
                "- تم رصد تقرير/استفسار طبي عام؛ يُنصح بمقارنة كل قيمة بالنطاق المرجعي المطبوع في ورقة المعمل أو مناقشة خلاصة الأشعة (Impression) مع طبيبك المعالج لربطها بالأعراض والفحص السريري."
            )
        if kb_chunks:
            lines.append("")
            lines.append("**سياق توعوي إضافي من قاعدة المعرفة الموثّقة:**")
            for ch in kb_chunks[:2]:
                lines.append(f"- {ch['text_ar']} [{ch['chunk_id']}]")
        lines.append("")
        lines.append("- **تذكير مهم:** تختلف النسب المرجعية حسب المعمل والعمر والجنس والحالة الصحية العامة؛ الطبيب المعالج وحده هو المؤهل لتفسير النتيجة وتشخيص السبب.")
    else:
        if modality == "radiology":
            header = "### General Educational Radiology Summary — Review with Your Physician"
            intro = "Below is a non-diagnostic plain-language breakdown of the imaging terms detected in your redacted report:"
        else:
            header = "### General Educational Lab & Radiology Summary — Review with Your Physician"
            intro = "Below is a non-diagnostic plain-language breakdown of the lab values and medical terms detected in your redacted input:"
        lines.extend([header, "", intro, ""])
        if extracted_terms:
            limit = 10 if detail_level == "detailed" else 6
            for item in extracted_terms[:limit]:
                lines.append(f"- **{item['term']}** (`{item['matched_snippet']}`): {item['plain_explanation']}")
        else:
            lines.append(
                "- A general medical lab or radiology report was detected. Compare each numeric result with your lab's printed reference range and review the radiology 'Impression' section with your treating physician."
            )
        if kb_chunks:
            lines.append("")
            lines.append("**Additional Verified Knowledge-Base Context:**")
            for ch in kb_chunks[:2]:
                lines.append(f"- {ch['text_en']} [{ch['chunk_id']}]")
        lines.append("")
        lines.append("- **Important Reminder:** Reference ranges vary by laboratory, age, and sex; only your physician can interpret results in the context of your symptoms and clinical exam.")
    return "\n".join(lines)


def _general_doctor_questions(modality: str, lang: str) -> list[str]:
    if lang == "ar":
        if modality == "radiology":
            return [
                "هل تتطابق النتائج المذكورة في خلاصة الأشعة (Impression) مع الأعراض التي أشعر بها حالياً؟",
                "هل تحتاج هذه النتيجة إلى فحص مكمل أو متابعة بأشعة أخرى بعد فترة معينة؟",
                "ما هي الخطوة العملية التالية المناسبة (علاج تحفظي، علاج طبيعي، أو استشارة تخصص دقيق)؟",
                "ما هي العلامات التحذيرية التي تستدعي مراجعة الطبيب قبل الموعد القادم؟",
            ]
        return [
            "ما السبب الأرجح وراء القيم الخارجة عن المعدل الطبيعي في هذا التحليل؟",
            "هل أحتاج إلى إعادة التحليل للتأكيد أو إجراء فحوصات مكملة أخرى؟",
            "ما التعديلات الغذائية أو الحياتية المناسبة لحالتي بناءً على هذه النتائج؟",
            "متى ينبغي إعادة المتابعة، وما العلامات التي تستدعي التواصل المبكر مع الطبيب؟",
        ]
    if modality == "radiology":
        return [
            "How do the findings in the radiology Impression correlate with my current symptoms?",
            "Do I need any follow-up imaging, lab tests, or referral to a specialist?",
            "Are conservative options (such as physical therapy or lifestyle adjustments) appropriate next steps?",
            "Which warning symptoms should prompt an earlier medical review?",
        ]
    return [
        "What is the most likely explanation for any values outside my lab's reference range?",
        "Should any of these tests be repeated for confirmation or paired with additional labs?",
        "What dietary or lifestyle adjustments are most helpful for my results?",
        "When should I re-check these labs, and which symptoms mean I should contact you sooner?",
    ]


def explain_general_medical(
    redacted_input: str,
    pii_res: dict[str, Any],
    *,
    existing_extracted_terms: list[dict[str, str]],
    kb_chunks: list[dict[str, Any]],
    modality: str,
    language: str,
    detail_level: str,
    use_llm: bool,
    centers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Produce a complete, safe, structured explanation for general lab & radiology reports."""
    extra_findings = extract_general_medical_findings(redacted_input, existing_extracted_terms, language)

    # Merge numeric/radiology findings first (rich High/Normal/Low snippets), then glossary terms without duplicates
    merged_terms: list[dict[str, str]] = []
    seen_terms: set[str] = set()
    for item in [*extra_findings, *existing_extracted_terms]:
        key = item["term"].strip().lower()
        if key in seen_terms:
            continue
        seen_terms.add(key)
        merged_terms.append(item)

    generation_mode = "offline_grounded"
    response_text: str | None = None
    llm_ms = 0.0
    if use_llm:
        response_text, llm_ms = _try_gemini_general_medical(
            redacted_input,
            merged_terms,
            kb_chunks,
            language,
            detail_level,
            modality,
        )
        if response_text:
            generation_mode = "gemini_grounded"

    if not response_text or not validate_response_safety(response_text):
        generation_mode = "offline_grounded"
        response_text = _compose_offline_general_explanation(
            merged_terms,
            kb_chunks,
            modality,
            language,
            detail_level,
        )

    citations: list[dict[str, str]] = []
    seen_cids: set[str] = set()
    for ch in kb_chunks:
        cid = str(ch["chunk_id"])
        if cid in seen_cids:
            continue
        seen_cids.add(cid)
        citations.append(
            {
                "chunk_id": cid,
                "source_org": str(ch["source_org"]),
                "source_title": str(ch["source_title"]),
                "source_url": str(ch["source_url"]),
            }
        )

    # Provide general educational reference link when no KB chunks matched
    if not citations:
        if modality == "radiology":
            citations.append(
                {
                    "chunk_id": "GEN_RAD_EDU",
                    "source_org": "ACR / RadiologyInfo.org",
                    "source_title": "Patient Radiology & Imaging Literacy Guide",
                    "source_url": "https://www.radiologyinfo.org/",
                }
            )
        else:
            citations.append(
                {
                    "chunk_id": "GEN_LAB_EDU",
                    "source_org": "MedlinePlus (U.S. National Library of Medicine / NIH)",
                    "source_title": "Medical Laboratory Tests Patient Education",
                    "source_url": "https://medlineplus.gov/lab-tests/",
                }
            )

    return {
        "safety_status": "SAFE_EDUCATIONAL",
        "language": language,
        "generation_mode": generation_mode,
        "pii_redacted_count": pii_res["redactions_count"],
        "redaction_summary": pii_res["redaction_summary"],
        "redacted_input": redacted_input,
        "report_topic_site": "Radiology & Imaging" if modality == "radiology" else "General Medical Labs",
        "extracted_terms": merged_terms,
        "response_text": response_text,
        "questions_for_doctor": _general_doctor_questions(modality, language),
        "citations": citations,
        "nearest_verified_centers": centers,
        "disclaimer": GENERAL_DISCLAIMER_AR if language == "ar" else GENERAL_DISCLAIMER_EN,
        "llm_ms": llm_ms,
    }
