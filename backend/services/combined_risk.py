"""Deterministic, Non-Diagnostic Combined-Risk Guidance Engine (Bilingual AR / EN).

Grounded in WHO / AHA / ADA / NCI patient-literacy principles.
Detects both single elevated markers and clinically important co-occurring patterns:
  1. Cholesterol/LDL + Glucose/HbA1c (cardiometabolic overlap)
  2. Elevated Cholesterol / LDL / Triglycerides alone
  3. Elevated Liver Enzymes (AST/ALT) + Triglycerides / BMI / Fatty Liver
  4. Elevated Creatinine/eGFR + Diabetes or Contrast Imaging mention
  5. Low Hemoglobin/Ferritin (Anemia) + Inflammatory markers (CRP/ESR)
  6. Oncology markers / BI-RADS / LI-RADS / Pathology / TNM

STRICT SAFETY BOUNDARY:
  - ALLOWED: General lifestyle/diet habits, risk awareness, recommended medical specialty,
    and targeted doctor questions.
  - FORBIDDEN: Drug names, dosages, changing/stopping prescribed medications, or definitive diagnosis.
"""

from __future__ import annotations

import re
from typing import Any

from src.medical_ai.guardrails import validate_response_safety
from src.medical_ai.retriever import normalize_bilingual_text

# Regex signal detectors (EN + normalized AR)
_LIPID_RE = re.compile(
    r"\b(?:cholesterol|ldl|hdl|triglycerides?|lipid\s+profile|hyperlipidemia|dyslipidemia)\b|"
    r"كوليسترول|دهون\s+ثلاثيه|دهون\s+الدم"
)
_TRIG_RE = re.compile(r"\btriglycerides?\b|دهون\s+ثلاثيه")
_GLUCOSE_RE = re.compile(
    r"\b(?:hba1c|a1c|fasting\s+(?:blood\s+)?glucose|blood\s+sugar|fbs|diabetes|prediabetes|hyperglycemia)\b|"
    r"سكر\s+تراكمي|سكر\s+صائم|السكري|مرض\s+السكر|ارتفاع\s+السكر"
)
_LIVER_ENZ_RE = re.compile(
    r"\b(?:ast|sgot|alt|sgpt|ggt|alp|liver\s+enzymes?|transaminases?)\b|"
    r"انزيمات\s+الكبد|انزيم\s+الكبد"
)
_FATTY_BMI_RE = re.compile(
    r"\b(?:fatty\s+liver|steatosis|nafld|masld|bmi|obesity|overweight|triglycerides?)\b|"
    r"كبد\s+دهني|دهون\s+علي\s+الكبد|سمنه|وزن\s+زائد|دهون\s+ثلاثيه"
)
_KIDNEY_RE = re.compile(
    r"\b(?:creatinine|egfr|gfr|urea|bun|renal|kidney\s+function)\b|"
    r"كرياتينين|معدل\s+الترشيح|وظائف\s+الكلي|يوريا|بولينا"
)
_CONTRAST_RE = re.compile(
    r"\b(?:contrast|triphasic\s+ct|ct\s+scan|mri|gadolinium|dye)\b|"
    r"بالصبغه|صبغه|مقطعيه|رنين"
)
_ANEMIA_RE = re.compile(
    r"\b(?:hemoglobin|\bhb\b|ferritin|anemia|anaemia|low\s+iron|iron\s+deficiency|mcv)\b|"
    r"هيموجلوبين|انيميا|مخزون\s+الحديد|نقص\s+الحديد"
)
_INFLAMM_RE = re.compile(
    r"\b(?:crp|c-reactive\s+protein|esr|sedimentation\s+rate|inflammation|inflammatory)\b|"
    r"بروتين\s+سي\s+التفاعلي|سرعه\s+الترسيب|التهاب"
)
_ONCOLOGY_RE = re.compile(
    r"\b(?:bi-?rads|li-?rads|pi-?rads|ti-?rads|tnm|[cp]?t[0-4]n[0-3]m[01]|carcinoma|lymphoma|malignan|biopsy|"
    r"her2|ki-?67|afp|cea|ca\s*15-?3|ca[\-\s]*125|cd20|egfr|nsclc|hcc|turbt|pet-?ct|suvmax|margins?|lvi|oncology)\b|"
    r"اورام|سرطان|خزعه|عينه|باثولوجي|ليمفوما|ماموجرام|مسح\s+ذري"
)


def _has_elevated_numeric_hint(norm_text: str, marker: str) -> bool:
    """Optional light check for common numeric patterns; returns True on keyword mention too."""
    return bool(re.search(marker, norm_text))


def _pattern_cardiometabolic(lang: str) -> dict[str, Any]:
    if lang == "ar":
        return {
            "pattern_id": "CARDIOMETABOLIC_OVERLAP",
            "title": "تداخل مؤشرات الكوليسترول والدهون مع السكر (الصحة القلبية والأيضية)",
            "risk_focus": "تزامن تغيرات الكوليسترول/LDL مع مؤشرات السكر (السكر الصائم أو التراكمي HbA1c)",
            "explanation": (
                "عند تزامن ارتفاع الدهون (مثل LDL أو الدهون الثلاثية) مع ارتفاع السكر الصائم أو التراكمي، "
                "يركز الأطباء عادةً على حماية الأوعية الدموية والقلب بشكل متكامل، لأن اجتماع العاملين يرفع الحاجة لمتابعة "
                "أدق للمستويات المستهدفة وضغط الدم."
            ),
            "lifestyle_habits": [
                "التركيز على الخضروات والألياف والبقوليات والأسماك وتقليل السكريات البسيطة والدهون المشبعة والمقليات.",
                "الانتظام في نشاط بدني معتدل كالمشي السريع بعد موافقة الطبيب، والمتابعة الدورية لضغط الدم ومحيط الخصر.",
                "عدم تعديل أو إيقاف أي خطة علاجية حالية إلا بعد استشارة الطبيب المختص.",
            ],
            "recommended_specialties": ["الباطنة العامة", "الغدد الصماء والسكري", "أمراض القلب"],
            "questions_for_doctor": [
                "ما هو الهدف المحدد لمستوى LDL والسكر التراكمي (HbA1c) بناءً على تقييم صحة قلبي الشامل؟",
                "هل يُنصح بإجراء فحوصات مكملة مثل ضغط الدم أو وظائف الكلى وزلال البول للمتابعة الوقائية؟",
            ],
            "evidence_basis": "WHO Cardiovascular & Diabetes Patient Education / AHA / ADA General Principles",
        }
    return {
        "pattern_id": "CARDIOMETABOLIC_OVERLAP",
        "title": "Cardiometabolic Overlap: Cholesterol/LDL & Blood Sugar (HbA1c/Glucose)",
        "risk_focus": "Co-occurring lipid markers and blood glucose/HbA1c signals",
        "explanation": (
            "When cholesterol or triglyceride elevations appear alongside elevated fasting glucose or HbA1c, "
            "physicians typically look at overall heart and blood-vessel protection together, often setting tighter "
            "individualized preventive targets and monitoring blood pressure."
        ),
        "lifestyle_habits": [
            "Emphasize high-fiber vegetables, legumes, whole grains, and healthy fats while limiting refined sugars and trans/saturated fats.",
            "Aim for regular moderate physical activity (such as brisk walking) as cleared by your physician, alongside routine blood-pressure tracking.",
            "Never start, stop, or adjust prescribed medicines without direct physician guidance.",
        ],
        "recommended_specialties": ["Internal Medicine", "Endocrinology", "Cardiology"],
        "questions_for_doctor": [
            "What individualized LDL and HbA1c targets fit my overall cardiovascular risk profile?",
            "Should we also review blood pressure and a urine albumin/kidney check as part of preventive monitoring?",
        ],
        "evidence_basis": "WHO / AHA / ADA Patient Education Principles",
    }


def _pattern_lipid_only(lang: str) -> dict[str, Any]:
    if lang == "ar":
        return {
            "pattern_id": "LIPID_PROFILE_FOCUS",
            "title": "متابعة مؤشرات الكوليسترول والدهون (Lipid Profile)",
            "risk_focus": "الكوليسترول الكلي أو LDL أو الدهون الثلاثية",
            "explanation": (
                "ارتفاع الكوليسترول الضار (LDL) أو الدهون الثلاثية شائع جداً ولا يعني بالضرورة وجود مشكلة فورية، "
                "لكنه مؤشر مهم للوقاية طويلة المدى لصحة الشرايين، ويُفسّر دائماً مع العمر وضغط الدم والتاريخ العائلي."
            ),
            "lifestyle_habits": [
                "التأكد من الصيام 9–12 ساعة عند طلب إعادة تحليل الدهون الثلاثية للحصول على قراءة دقيقة.",
                "تقليل المقليات واللحوم المصنعة والسكريات المضافة، وزيادة الألياف وزيت الزيتون والحركة المنتظمة.",
            ],
            "recommended_specialties": ["الباطنة العامة", "أمراض القلب"],
            "questions_for_doctor": [
                "هل يُنصح بإعادة تحليل الدهون صائماً، وما هي النسبة المستهدفة لـ LDL بالنسبة لحالتي؟",
                "هل تكفي التعديلات الغذائية والرياضية لفترة متابعة محددة قبل إعادة التقييم؟",
            ],
            "evidence_basis": "WHO / MedlinePlus (NIH) Lipid Profile Guidance",
        }
    return {
        "pattern_id": "LIPID_PROFILE_FOCUS",
        "title": "Lipid Profile & Cholesterol Awareness",
        "risk_focus": "Total Cholesterol, LDL, HDL, or Triglycerides",
        "explanation": (
            "Elevated LDL cholesterol or triglycerides are common preventive findings interpreted alongside age, "
            "blood pressure, smoking history, and family history rather than as an isolated number."
        ),
        "lifestyle_habits": [
            "Confirm whether an adequate fasting window was used before repeating triglyceride or full lipid tests.",
            "Focus on fiber-rich meals, reduced saturated/fried fats and added sugars, and consistent weekly physical activity.",
        ],
        "recommended_specialties": ["Internal Medicine", "Cardiology"],
        "questions_for_doctor": [
            "What LDL target makes sense for my age and overall cardiovascular risk?",
            "How many months of lifestyle adjustments should we evaluate before rechecking my lipid panel?",
        ],
        "evidence_basis": "WHO / MedlinePlus (NIH) Lipid Profile Guidance",
    }


def _pattern_liver_metabolic(lang: str) -> dict[str, Any]:
    if lang == "ar":
        return {
            "pattern_id": "HEPATIC_METABOLIC_PATTERN",
            "title": "تزامن إنزيمات الكبد (AST/ALT) مع الدهون أو الكبد الدهني",
            "risk_focus": "ارتفاع إنزيمات الكبد مع الدهون الثلاثية أو مؤشر الكبد الدهني/الوزن",
            "explanation": (
                "اجتماع ارتفاع إنزيمات الكبد (AST/ALT) مع ارتفاع الدهون الثلاثية أو ملاحظة كبد دهني يتكرر كثيراً "
                "في التحاليل الروتينية؛ وتتعدد الأسباب المحتملة بين الكبد الدهني وتأثير بعض الأدوية أو الأعشاب، "
                "لذا يراجع الطبيب التحاليل مع سونار البطن."
            ),
            "lifestyle_habits": [
                "تجنب تناول المسكنات أو الأعشاب أو المكملات غير الموصوفة طبياً حتى يراجع الطبيب وظائف الكبد.",
                "الاهتمام بنظام غذائي متوازن قليل السكريات المضافة وتقليل الوزن تدريجياً بإشراف طبي إذا لزم الأمر.",
            ],
            "recommended_specialties": ["أمراض الكبد والجهاز الهضمي", "الباطنة العامة"],
            "questions_for_doctor": [
                "هل يُنصح بإجراء سونار على البطن والكبد لتقييم وجود كبد دهني أو أسباب أخرى لارتفاع الإنزيمات؟",
                "هل هناك أي أدوية أو مكملات أتناولها حالياً ينبغي مراجعتها لحماية الكبد؟",
            ],
            "evidence_basis": "WHO / MedlinePlus (NIH) Liver Function Education",
        }
    return {
        "pattern_id": "HEPATIC_METABOLIC_PATTERN",
        "title": "Liver Enzymes (AST/ALT) with Lipid / Fatty-Liver Context",
        "risk_focus": "Co-occurring liver enzymes and triglycerides, BMI, or fatty-liver indicators",
        "explanation": (
            "Elevated AST or ALT alongside elevated triglycerides or fatty-liver context is a frequent pattern with "
            "multiple benign and treatable causes (including metabolic fatty liver or medication/supplement irritation). "
            "Physicians typically correlate these labs with liver imaging and medication review."
        ),
        "lifestyle_habits": [
            "Avoid unprescribed pain relievers, herbal remedies, or over-the-counter supplements until your physician reviews your liver labs.",
            "Support liver health through balanced nutrition low in added sugars/refined carbohydrates and gradual sustainable weight management if appropriate.",
        ],
        "recommended_specialties": ["Hepatology / Gastroenterology", "Internal Medicine"],
        "questions_for_doctor": [
            "Should we schedule an abdominal ultrasound to evaluate for fatty liver or other causes of elevated AST/ALT?",
            "Could any of my current medications or supplements be stressing my liver enzymes?",
        ],
        "evidence_basis": "WHO / MedlinePlus (NIH) Liver Function Education",
    }


def _pattern_renal_contrast(lang: str) -> dict[str, Any]:
    if lang == "ar":
        return {
            "pattern_id": "RENAL_PROTECTION_CONTRAST",
            "title": "حماية الكلى (الكرياتينين / eGFR) مع السكري أو الأشعة بالصبغة",
            "risk_focus": "تداخل مؤشرات وظائف الكلى مع السكري أو فحوصات الأشعة بالصبغة",
            "explanation": (
                "متابعة الكرياتينين ومعدل الترشيح الكلوي (eGFR) ضرورية جداً عند وجود سكري أو قبل إجراء أشعة مقطعية "
                "أو رنين مغناطيسي بالصبغة، لضمان سلامة الكلى وتحديد مدى ملاءمة الصبغة أو الحاجة لترطيب إضافي."
            ),
            "lifestyle_habits": [
                "إبلاغ مركز الأشعة والطبيب فوراً بأحدث قراءة للكرياتينين وeGFR قبل أي أشعة بالصبغة.",
                "تجنب استخدام المسكنات المضادة للالتهاب غير الموصوفة طبياً والحرص على شرب السوائل وفق توجيهات الطبيب.",
            ],
            "recommended_specialties": ["أمراض الكلى", "الباطنة العامة", "الغدد الصماء والسكري"],
            "questions_for_doctor": [
                "هل مستوى الكرياتينين وeGFR الحالي آمن لإجراء الأشعة بالصبغة، أم توجد بدائل بدون صبغة؟",
                "هل يُنصح بعمل تحليل زلال البول (Urine ACR) لمتابعة صحة الكلى بانتظام؟",
            ],
            "evidence_basis": "MedlinePlus (NIH) / ACR Contrast Safety & Kidney Education",
        }
    return {
        "pattern_id": "RENAL_PROTECTION_CONTRAST",
        "title": "Kidney Protection Awareness (Creatinine/eGFR with Diabetes or Contrast Imaging)",
        "risk_focus": "Kidney function markers paired with diabetes or contrast CT/MRI context",
        "explanation": (
            "Monitoring Creatinine and eGFR is especially important for people managing diabetes or preparing for "
            "contrast-enhanced CT or MRI scans so radiology and clinical teams can confirm kidney safety beforehand."
        ),
        "lifestyle_habits": [
            "Always share your latest Creatinine and eGFR results with the radiology center before any contrast scan.",
            "Avoid unprescribed over-the-counter NSAID pain relievers and follow your doctor's hydration advice.",
        ],
        "recommended_specialties": ["Nephrology", "Internal Medicine", "Endocrinology"],
        "questions_for_doctor": [
            "Are my current Creatinine and eGFR safe for contrast imaging, or is a non-contrast alternative preferred?",
            "Should we check a urine albumin-to-creatinine test to monitor kidney health over time?",
        ],
        "evidence_basis": "MedlinePlus (NIH) / ACR Contrast Safety & Kidney Education",
    }


def _pattern_anemia_inflammation(lang: str) -> dict[str, Any]:
    if lang == "ar":
        return {
            "pattern_id": "ANEMIA_INFLAMMATION_OVERLAP",
            "title": "تزامن مؤشرات الأنيميا (الهيموجلوبين / الحديد) مع مؤشرات الالتهاب (CRP / ESR)",
            "risk_focus": "تداخل الهيموجلوبين أو مخزون الحديد مع بروتين سي التفاعلي أو سرعة الترسيب",
            "explanation": (
                "وجود انخفاض في الهيموجلوبين مع ارتفاع في CRP أو سرعة الترسيب يحتاج إلى تقييم دقيق من الطبيب، "
                "لأن الالتهاب النشط قد يرفع مخزون الحديد (Ferritin) بشكل خادع أو يسبب ما يُعرف بأنيميا الالتهاب المزمن، "
                "مما يجعل التشخيص المخبري الدقيق للسبب أساسياً."
            ),
            "lifestyle_habits": [
                "تجنب تناول مكملات الحديد دون مراجعة الطبيب لتحديد ما إذا كان السبب نقص حديد حقيقي أم التهاب.",
                "تدوين أي أعراض مصاحبة كالإرهاق الشديد أو الحمى أو فقدان الوزن لمشاركتها مع الطبيب.",
            ],
            "recommended_specialties": ["أمراض الدم", "الباطنة العامة"],
            "questions_for_doctor": [
                "هل تشير النتائج إلى أنيميا نقص حديد أم أنيميا مصاحبة لالتهاب، وهل نحتاج لتحليل الحديد وTIBC؟",
                "ما هي الفحوصات الأنسب لمعرفة سبب ارتفاع CRP أو سرعة الترسيب؟",
            ],
            "evidence_basis": "MedlinePlus (NIH) CBC, Ferritin & Inflammatory Marker Guidance",
        }
    return {
        "pattern_id": "ANEMIA_INFLAMMATION_OVERLAP",
        "title": "Anemia Markers (Hemoglobin/Ferritin) with Inflammation (CRP/ESR)",
        "risk_focus": "Co-occurring anemia indicators and non-specific inflammatory markers",
        "explanation": (
            "When low hemoglobin or iron indices appear alongside elevated CRP or ESR, physicians evaluate whether "
            "inflammation is influencing ferritin levels (which can rise during inflammation) or contributing to "
            "anemia of chronic inflammation rather than simple iron deficiency."
        ),
        "lifestyle_habits": [
            "Avoid self-starting iron supplements until a physician confirms the underlying cause of anemia.",
            "Keep a brief note of any accompanying fatigue, fevers, or joint/digestive symptoms to share at your visit.",
        ],
        "recommended_specialties": ["Hematology", "Internal Medicine"],
        "questions_for_doctor": [
            "Do my labs point toward true iron-deficiency anemia, anemia of inflammation, or both?",
            "What follow-up tests will help identify the underlying source of the elevated CRP or ESR?",
        ],
        "evidence_basis": "MedlinePlus (NIH) CBC, Ferritin & Inflammatory Marker Guidance",
    }


def _pattern_oncology_navigation(lang: str) -> dict[str, Any]:
    if lang == "ar":
        return {
            "pattern_id": "ONCOLOGY_SPECIALIST_PATHWAY",
            "title": "التوجيه التوعوي لمتابعة تقارير الأورام والفحوصات المتخصصة",
            "risk_focus": "مصطلحات تقارير الأورام أو دلالات الأورام أو تصنيفات BI-RADS / LI-RADS / الباثولوجي",
            "explanation": (
                "تقارير الباثولوجي والصبغات المناعية والأشعة المصنفة (مثل BI-RADS وLI-RADS وTNM) تحتاج دائماً إلى "
                "تقييم متكامل عبر طبيب أورام أو لجنة أورام متعددة التخصصات، مع إحضار أصل التقارير وأسطوانات الأشعة."
            ),
            "lifestyle_habits": [
                "تنظيم ملف طبي واحد يضم تقارير الباثولوجي وقوالب الشمع وأسطوانات الأشعة وأحدث صورة دم ووظائف كلى وكبد.",
                "اصطحاب مرافق موثوق في الزيارة لتدوين إجابات الطبيب والخطوات القادمة بوضوح.",
            ],
            "recommended_specialties": ["طب الأورام", "جراحة الأورام", "لجنة أورام متعددة التخصصات"],
            "questions_for_doctor": [
                "هل اكتملت جميع الفحوصات النسيجية والصبغات المناعية المطلوبة قبل وضع الخطة النهائية؟",
                "هل سيتم عرض ملفي الطبي على لجنة أورام متعددة التخصصات (Tumor Board)؟",
            ],
            "evidence_basis": "NCI PDQ Patient Education & Egypt Verified Oncology Directory (Release 1)",
        }
    return {
        "pattern_id": "ONCOLOGY_SPECIALIST_PATHWAY",
        "title": "Oncology Report Follow-Up & Multidisciplinary Navigation",
        "risk_focus": "Oncology pathology, biomarker, tumor-marker, or standardized imaging terms",
        "explanation": (
            "Pathology findings, immunohistochemistry biomarkers, tumor markers, and standardized imaging scores "
            "(such as BI-RADS, LI-RADS, or TNM descriptors) are always interpreted together by a licensed oncology "
            "specialist or multidisciplinary tumor board."
        ),
        "lifestyle_habits": [
            "Keep a single organized folder with original pathology reports, paraffin blocks (if requested), imaging CDs, and recent CBC/liver/kidney labs.",
            "Bring a family member or trusted companion to help write down next steps during your consultation.",
        ],
        "recommended_specialties": ["Medical Oncology", "Surgical Oncology", "Multidisciplinary Tumor Board"],
        "questions_for_doctor": [
            "Are all required pathology, biomarker, and staging scans complete before finalizing next steps?",
            "Will my case be reviewed by a multidisciplinary tumor board?",
        ],
        "evidence_basis": "NCI PDQ Patient Education & Egypt Verified Oncology Directory (Release 1)",
    }


def evaluate_combined_risk(
    redacted_text: str,
    extracted_terms: list[dict[str, Any]],
    language: str = "ar",
    disclaimer: str = "",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Detect single & co-occurring clinical patterns and assemble a clinic-ready Doctor Visit Summary."""
    lang = "ar" if str(language).lower().startswith("ar") else "en"
    norm = normalize_bilingual_text(
        " ".join([redacted_text, *[f"{t.get('term', '')} {t.get('matched_snippet', '')}" for t in extracted_terms]])
    )

    has_lipid = bool(_LIPID_RE.search(norm))
    has_trig = bool(_TRIG_RE.search(norm))
    has_glucose = bool(_GLUCOSE_RE.search(norm))
    has_liver_enz = bool(_LIVER_ENZ_RE.search(norm))
    has_fatty_bmi = bool(_FATTY_BMI_RE.search(norm))
    has_kidney = bool(_KIDNEY_RE.search(norm))
    has_contrast = bool(_CONTRAST_RE.search(norm))
    has_anemia = bool(_ANEMIA_RE.search(norm))
    has_inflamm = bool(_INFLAMM_RE.search(norm))
    has_oncology = bool(_ONCOLOGY_RE.search(norm))

    guidance: list[dict[str, Any]] = []

    # Pattern 2 (co-occurring) takes precedence over Pattern 1 (lipid alone)
    if has_lipid and has_glucose:
        guidance.append(_pattern_cardiometabolic(lang))
    elif has_lipid:
        guidance.append(_pattern_lipid_only(lang))

    # Pattern 3: Elevated Liver Enzymes + Triglycerides / BMI / Fatty Liver
    if has_liver_enz and (has_trig or has_fatty_bmi):
        guidance.append(_pattern_liver_metabolic(lang))

    # Pattern 4: Creatinine/eGFR + Diabetes or Contrast Imaging
    if has_kidney and (has_glucose or has_contrast):
        guidance.append(_pattern_renal_contrast(lang))

    # Pattern 5: Anemia + Inflammatory markers
    if has_anemia and has_inflamm:
        guidance.append(_pattern_anemia_inflammation(lang))

    # Pattern 6: Oncology markers / BI-RADS / Pathology
    if has_oncology:
        guidance.append(_pattern_oncology_navigation(lang))

    # Safety post-check on every guidance item
    safe_guidance: list[dict[str, Any]] = []
    for item in guidance:
        joined = " ".join([item["title"], item["explanation"], *item["lifestyle_habits"]])
        if validate_response_safety(joined):
            safe_guidance.append(item)

    # Assemble 1-click clinic-ready Doctor Visit Summary
    key_findings = [
        f"{t['term']} ({t['matched_snippet']})" if t.get("matched_snippet") else str(t["term"])
        for t in extracted_terms[:8]
    ]
    if not key_findings and safe_guidance:
        key_findings = [g["risk_focus"] for g in safe_guidance[:4]]

    specialties: list[str] = []
    questions: list[str] = []
    for g in safe_guidance:
        for sp in g["recommended_specialties"]:
            if sp not in specialties:
                specialties.append(sp)
        for q in g["questions_for_doctor"]:
            if q not in questions:
                questions.append(q)

    if not specialties:
        specialties = ["الباطنة العامة / الطبيب المعالج"] if lang == "ar" else ["Internal Medicine / Primary Physician"]

    summary = {
        "title": "ملخص جاهز لزيارة الطبيب — منصة وضوح" if lang == "ar" else "Clinic-Ready Doctor Visit Summary — Wodouh",
        "key_findings": key_findings,
        "recommended_specialties": specialties[:5],
        "questions_for_doctor": questions[:6],
        "disclaimer": disclaimer,
    }
    return safe_guidance, summary
