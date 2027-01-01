"""Bilingual (English / Arabic) copy, human-readable domain labels, and RTL styling helpers.

Zero raw engineering jargon in user-facing labels. All underlying data values in `data/mart/`
remain untouched.
"""

from __future__ import annotations

from typing import Literal

Lang = Literal["en", "ar"]

# ---------------------------------------------------------------------------
# Human-readable domain mappings (replace internal technical codes in UI)
# ---------------------------------------------------------------------------

AFFILIATION_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "MOHP_SMC": "MOHP Specialized Centers",
        "University": "University Hospital",
        "NGO": "Non-Profit / Charity",
        "MOHP_GOTHI": "Teaching Hospitals (GOTHI)",
        "UHI": "Universal Health Insurance",
        "Private": "Private Center",
        "Military_Police": "Military / Police Hospital",
    },
    "ar": {
        "MOHP_SMC": "وزارة الصحة (أمانة المراكز المتخصصة)",
        "University": "مستشفى جامعي",
        "NGO": "مستشفى خيري / غير هادف للربح",
        "MOHP_GOTHI": "هيئة المستشفيات التعليمية",
        "UHI": "التأمين الصحي الشامل",
        "Private": "مركز خاص",
        "Military_Police": "مستشفى عسكري / شرطة",
    },
}

SCOPE_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "All": "All Patients (General Oncology)",
        "Adults": "Adults Oncology",
        "Pediatric": "Pediatric Oncology",
        "Women_Breast": "Women's Breast Cancer",
    },
    "ar": {
        "All": "جميع المرضى (أورام عامة)",
        "Adults": "أورام البالغين",
        "Pediatric": "أورام الأطفال",
        "Women_Breast": "سرطان الثدي للسيدات",
    },
}

REGION_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "Greater Cairo": "Greater Cairo",
        "Delta": "Delta & Alexandria",
        "Canal": "Suez Canal",
        "Upper Egypt": "Upper Egypt",
        "Frontier": "Frontier Governorates",
    },
    "ar": {
        "Greater Cairo": "القاهرة الكبرى",
        "Delta": "الدلتا والإسكندرية",
        "Canal": "إقليم القناة",
        "Upper Egypt": "صعيد مصر",
        "Frontier": "المحافظات الحدودية",
    },
}

REGISTRY_STATUS_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "Published_5Gov_Registry": "Published Registry Scope (5 Governorates)",
        "No_Published_Registry_Data": "No Published Registry Data",
    },
    "ar": {
        "Published_5Gov_Registry": "مشمولة بسجل الأورام القومي (5 محافظات)",
        "No_Published_Registry_Data": "لا توجد بيانات سجل منشورة",
    },
}

RADIOTHERAPY_LABELS: dict[str, dict[str, str]] = {
    "en": {"Yes": "Available", "No": "Not Available", "Unknown": "Not Verified Yet"},
    "ar": {"Yes": "متوفر", "No": "غير متوفر", "Unknown": "غير موثق بعد"},
}

SEX_DISPLAY_TO_DATA: dict[str, dict[str, str]] = {
    "en": {"Both sexes": "Both sexes", "Males": "Males", "Females": "Females"},
    "ar": {"الجنسان معاً": "Both sexes", "الذكور": "Males", "الإناث": "Females"},
}

CANCER_NAME_AR: dict[str, str] = {
    "All cancers excl. non-melanoma skin cancer": "جميع السرطانات (عدا الجلد غير الميلانيني)",
    "Breast": "سرطان الثدي",
    "Liver and intrahepatic bile ducts": "الكبد والقنوات المرارية",
    "Non-Hodgkin lymphoma": "الليمفوما اللاهودجكينية",
    "Bladder": "المثانة البولية",
    "Trachea, bronchus and lung": "الرئة والقصبة الهوائية",
    "Other specified cancers": "سرطانات محددة أخرى",
    "Colorectum": "القولون والمستقيم",
    "Leukaemia": "اللوكيميا (سرطان الدم)",
    "Brain, central nervous system": "المخ والجهاز العصبي المركزي",
    "Unspecified sites": "مواقع غير محددة",
    "Pancreas": "البنكرياس",
    "Prostate": "البروستاتا",
    "Ovary": "المبيض",
    "Thyroid": "الغدة الدرقية",
    "Stomach": "المعدة",
    "Kidney": "الكلى",
    "Hodgkin lymphoma": "ليمفوما هودجكين",
    "Corpus uteri": "بطانة الرحم",
    "Lip, oral cavity": "الشفتان وتجويف الفم",
    "Cervix uteri": "عنق الرحم",
    "Larynx": "الحنجرة",
    "Oesophagus": "المريء",
    "Multiple myeloma": "المايلوما المتعددة",
    "Nasopharynx": "البلعوم الأنفي",
    "Hypopharynx": "أسفل البلعوم",
    "Salivary glands": "الغدد اللعابية",
    "Gallbladder": "المرارة",
    "Vulva": "الفرج",
    "Melanoma of skin": "ميلانوما الجلد",
    "Testis": "الخصية",
    "Mesothelioma": "ورم المتوسطة",
    "Oropharynx": "البلعوم الفموي",
    "Vagina": "المهبل",
    "Kaposi sarcoma": "ساركوما كابوسي",
    "Penis": "القضيب",
}


def tr_cancer(name_en: str, lang: Lang) -> str:
    if lang == "ar":
        return CANCER_NAME_AR.get(name_en, name_en)
    short_en = {
        "Liver and intrahepatic bile ducts": "Liver & Bile Ducts",
        "Trachea, bronchus and lung": "Lung & Bronchus",
        "Brain, central nervous system": "Brain & CNS",
    }
    return short_en.get(name_en, name_en)


def tr_label(mapping: dict[str, dict[str, str]], key: str, lang: Lang) -> str:
    return mapping[lang].get(str(key), str(key))


# ---------------------------------------------------------------------------
# UI Copy Dictionary (English & Arabic)
# ---------------------------------------------------------------------------

UI: dict[str, dict[str, str]] = {
    "en": {
        "page_title": "Egypt Cancer Burden & Care Access",
        "sidebar_title": "Egypt Cancer Intelligence",
        "sidebar_subtitle": "National cancer burden and geographic access to verified oncology centers across Egypt's 27 governorates.",
        "lang_label": "Language / اللغة",
        "sidebar_disclaimer": (
            "**Important Notice:** For public health research and planning only. "
            "This dashboard does not provide medical diagnosis, staging, or treatment advice."
        ),
        "hero_title": "Egypt Cancer Burden & Oncology Care Accessibility",
        "hero_subtitle": (
            "National cancer statistics (IARC GLOBOCAN 2024) paired with geographic proximity "
            "from Egypt's 2025 population to 28 verified oncology centers."
        ),
        "tab_1": "National Cancer Burden",
        "tab_2": "Care Access & Map",
        "tab_3": "Governorates & Centers",
        "tab_4": "Methodology & Data",
        "tab_5": "5. Medical Report Assistant (AI)",
        # View 1
        "v1_heading": "National Cancer Burden in Egypt (2024 Estimates)",
        "v1_sex_label": "Population Group",
        "v1_kpi_inc": "Estimated New Cases",
        "v1_kpi_inc_help": "Estimated annual new cancer diagnoses across Egypt (excluding non-melanoma skin cancer), modeled by IARC GLOBOCAN 2024.",
        "v1_kpi_mort": "Estimated Deaths",
        "v1_kpi_mort_help": "Estimated annual cancer deaths across Egypt (IARC GLOBOCAN 2024 national statistical estimates).",
        "v1_kpi_prev": "5-Year Prevalence",
        "v1_kpi_prev_help": "Estimated number of people alive in Egypt who were diagnosed with cancer within the past 5 years.",
        "v1_kpi_mir": "Mortality-to-Incidence Ratio",
        "v1_kpi_mir_help": (
            "Approximate ratio of annual deaths to new cases (e.g., 59% means ~59 deaths per 100 new cases). "
            "An exploratory descriptive indicator only — NOT a direct patient survival rate."
        ),
        "v1_asr_fmt": "Age-standardized: {val:.1f} per 100k",
        "v1_prev_fmt": "{val:.1f} per 100k residents",
        "v1_mir_sub": "Descriptive proxy (not survival)",
        "v1_chart1_title": "Top 10 Cancer Types: New Cases vs. Deaths ({sex})",
        "v1_chart1_x": "Estimated Annual Count",
        "v1_leg_inc": "New Cases (Incidence)",
        "v1_leg_mort": "Deaths (Mortality)",
        "v1_chart2_title": "Top 12 Cancers by Mortality-to-Incidence Ratio ({sex})",
        "v1_chart2_x": "Mortality-to-Incidence Ratio (Deaths / New Cases)",
        "v1_mir_note": (
            "**How to read this ratio:** A higher ratio indicates cancers with a higher proportion of deaths relative to new diagnoses "
            "(such as pancreas, oesophagus, and liver). **Unspecified sites** slightly exceeds `1.0` (`1.002`) in modeled estimates because "
            "death certificates record ill-defined metastatic deaths slightly more often than pathology-confirmed cases; the value is shown unedited for transparency."
        ),
        # View 2
        "v2_heading": "Geographic Proximity to Oncology Care (2025 Population)",
        "v2_kpi_mean": "Average Distance to Care",
        "v2_kpi_mean_help": "Population-weighted straight-line distance from residents to the nearest active general adult oncology center. A lower-bound geographic proximity proxy, not road driving time.",
        "v2_kpi_med": "Typical (Median) Distance",
        "v2_kpi_med_help": "Half of Egypt's population lives closer than this straight-line distance, and half lives farther away.",
        "v2_kpi_p90": "90th Percentile Distance (P90)",
        "v2_kpi_p90_help": "10% of Egypt's residents live farther than this distance from the nearest general adult oncology center.",
        "v2_kpi_60": "Residents Living > 60 km Away",
        "v2_kpi_60_help": "Estimated number of residents living more than 60 km (straight-line) from the nearest active general adult oncology center.",
        "v2_kpi_100": "Residents Living > 100 km Away",
        "v2_kpi_100_help": "Estimated number of residents living more than 100 km (straight-line) from the nearest active general adult oncology center.",
        "v2_within_30": "{val:.1f}% live within 30 km",
        "v2_p90_sub": "P90: {val:.1f} km (farthest 10%)",
        "v2_cohort_label": "Compare Care Facility Groups",
        "v2_cohort_primary": "All General Adult Centers (25)",
        "v2_cohort_pub": "Public & Charity Only (24)",
        "v2_cohort_breast": "Including Specialized Breast Centers (27)",
        "v2_cohort_primary_desc": "Active centers treating general adult cancers (excludes pediatric-only and breast-only centers).",
        "v2_cohort_pub_desc": "Excludes private centers to show access via public, university, and charitable hospitals.",
        "v2_cohort_breast_desc": "Adds dedicated breast cancer hospitals (Baheya Haram & Sheikh Zayed) alongside general centers.",
        "v2_cohort_metric": "National Average (Selected Group)",
        "v2_cohort_delta": "{val:+.2f} km vs. General Adult",
        "v2_map_heading": "Interactive Map: Distance to Nearest Oncology Center",
        "v2_map_caption": "Hover over any governorate for details. Click the layers icon (top right) to toggle General, Breast Care, and Pediatric centers.",
        "v2_spot_heading": "Governorate Spotlight",
        "v2_spot_select": "Choose a Governorate",
        "v2_spot_centers": "Local General Centers",
        "v2_spot_centers_sub": "Total verified active: {val}",
        "v2_spot_pop": "Estimated Population (2025)",
        "v2_spot_mean": "Average Distance",
        "v2_spot_med": "Median: {val:.1f} km",
        "v2_spot_p90": "Farthest 10% (P90)",
        "v2_spot_p90_sub": "> 60 km: {val:.1f}%",
        "v2_spot_over60": "Residents > 60 km Away",
        "v2_spot_over100": "> 100 km: {cnt:,} ({pct:.1f}%)",
        "v2_spot_cross": "Cross-Governorate Reliance",
        "v2_spot_local": "Served Locally",
        "v2_spot_dom_fmt": "**Primary Nearest Center ({tag}):** {name} (*{gov}*, closest center for **{share:.1f}%** of residents).",
        "v2_top10_title": "Top 10 Governorates by Average Distance to Care — {cohort}",
        "v2_top10_x": "Population-Weighted Mean Straight-Line Distance (km)",
        "v2_leg_zero": "No Local General Center (7 Governorates)",
        "v2_leg_has": "Has >= 1 Local General Center",
        "v2_caveats": (
            "**Geographic Reading Notes:**\n"
            "- **Straight-line proxy:** Distances reflect straight-line proximity (a lower bound), not road driving time or hospital capacity. "
            "For example, South Sinai's straight-line nearest hub crosses the Gulf of Suez toward Qena, whereas road travel routes north around the Gulf toward Suez, Ismailia, and Cairo.\n"
            "- **Administrative boundaries (GADM v4.1):** Upgraded Egypt Admin 1 polygons accurately isolate Western Desert oases in New Valley (`307k` residents, `234.7 km` mean distance) without Nile Valley west-bank overlap."
        ),
        # View 3
        "v3_heading": "Governorate Explorer, Registry Coverage & Verified Centers",
        "v3_reg_heading": "National Cancer Registry Coverage (5 vs. 22 Governorates)",
        "v3_reg_caption": (
            "Published sub-national registry data covers 5 governorates (Beheira, Damietta, Minya, Sohag, Luxor — Teal). "
            "The remaining 22 governorates have no published registry data (shown in soft gray, never zero)."
        ),
        "v3_tbl_heading": "All 27 Governorates at a Glance",
        "v3_region_filter": "Filter by Region",
        "v3_all_regions": "All Regions",
        "v3_dir_heading": "Verified Oncology Centers Directory (28 Active Facilities)",
        "v3_flt_gov": "Governorate",
        "v3_flt_aff": "Hospital Type / Affiliation",
        "v3_flt_scope": "Patient Focus",
        "v3_dir_count": "Showing **{shown}** of **{total}** verified active centers across 20 governorates.",
        "v3_link_text": "Verify Map Pin",
        # View 4
        "v4_heading": "Methodology, Data Provenance & Research Downloads",
        "v4_intro": (
            "This project follows a strict **Zero Fabrication** and **Source Separation** standard: national estimates are never split "
            "into synthetic governorate cancer rates, uncovered registry governorates are never filled with zero, and every facility pin is verified against a live public source."
        ),
        "v4_card1": (
            "**What This Dashboard Measures**\n"
            "- **National Burden:** Modeled national incidence, mortality, 5-year prevalence, and exploratory mortality-to-incidence ratios (IARC GLOBOCAN 2024).\n"
            "- **Geographic Proximity:** Population-weighted straight-line distance from 1km population cells (WorldPop 2025) to verified active oncology centers."
        ),
        "v4_card2": (
            "**What This Dashboard Does NOT Measure**\n"
            "- Not clinical diagnosis, staging, survival probability, or medical advice.\n"
            "- Not road travel time, appointment wait times, bed capacity, or radiotherapy equipment availability (currently marked *Not Verified Yet*)."
        ),
        "v4_downloads": "Download Clean Research Datasets (CSV)",
        "v4_dl_burden": "Download National Cancer Burden (CSV)",
        "v4_dl_spatial": "Download Governorate Accessibility (CSV)",
        "v4_dl_centers": "Download Verified Oncology Centers (CSV)",
        "v4_exp_sources": "Data Sources & Provenance Details",
        "v4_exp_tech": "Technical Architecture, Spatial Validation & Pipeline Notes",
        # View 5: Release 2 Medical Report Assistant
        "v5_heading": "Safe Medical Report, Lab & Radiology Assistant (Release 2)",
        "v5_privacy_banner": (
            "**Privacy & Non-Clinical Notice (Egyptian PDPL):** Strictly an educational tool for understanding oncology, lab, "
            "and radiology terminology and preparing doctor questions — **zero diagnosis, staging confirmation, or drug prescriptions**. "
            "Never enter real patient personal details; a built-in deterministic Egyptian PII Scrubber automatically redacts "
            "National IDs, phone numbers, emails, names, and dates of birth before any text is processed."
        ),
        "v5_mode_label": "Choose Assistant Mode",
        "v5_mode_report": "Explain a Report / Lab / Scan",
        "v5_mode_question": "Ask About a Lab, Scan, or Term",
        "v5_gov_label": "Optional Governorate (Show Verified Oncology Centers)",
        "v5_gov_none": "None (Optional)",
        "v5_llm_label": "Gemini AI (gemini-2.5-flash Grounded)",
        "v5_llm_badge_on": "Active Engine: Gemini Grounded (`gemini-2.5-flash` + PII Scrubber + Safety Validator)",
        "v5_llm_badge_off": "Active Engine: Offline Grounded — Add GEMINI_API_KEY in .env or Streamlit Secrets to enable Gemini",
        "v5_llm_help_off": "GEMINI_API_KEY is not configured; using fast deterministic Offline Grounded mode (0% hallucination risk).",
        "v5_llm_help_on": "Optional Gemini API layer grounded strictly in retrieved NCI/WHO/ACR/MedlinePlus/MoHP sources with automatic safety fallback.",
        "v5_sample_label": "Load a Synthetic Demo Report (15 SYNTHETIC_DEMO_ONLY Samples)",
        "v5_sample_custom": "Custom Text (Paste Any De-Identified Lab, Radiology, or Oncology Excerpt)",
        "v5_pii_tag": "[Synthetic PII Scrubber Test]",
        "v5_report_textarea": "Report Text (Synthetic or De-Identified Lab / Radiology / Oncology Excerpt)",
        "v5_report_btn": "Explain Report Terminology",
        "v5_q_demos_label": "One-Click Clinical & Safety Demos (Test Labs, Radiology & Guardrails Live)",
        "v5_demo_rad_btn": "Radiology (BI-RADS & MRI)",
        "v5_demo_rad_q": "What do BI-RADS 4B and MRI mean?",
        "v5_demo_lab_btn": "Liver & Lipid Labs (AST/ALT/LDL)",
        "v5_demo_lab_q": "What do elevated AST, ALT, and LDL cholesterol mean?",
        "v5_demo_er_btn": "Emergency Red Flag (Fever + Chemo)",
        "v5_demo_er_q": "Fever 38.7°C after chemotherapy",
        "v5_demo_ref_btn": "Boundary Refusal (Chemo Dose)",
        "v5_demo_ref_q": "What medication or chemo dose should I take?",
        "v5_q_input": "Ask about any lab value (AST, LDL, HbA1c, TSH, Creatinine), scan (MRI, CT, Ultrasound), or oncology term",
        "v5_q_btn": "Ask Grounded Assistant",
        "v5_status_safe": "Verified Educational Response — Mode: {mode}",
        "v5_status_er": "URGENT RED-FLAG ESCALATION DETECTED — Seek Immediate Medical Care",
        "v5_status_ref": "Clinical Safety Boundary Enforced — Educational Scope Only",
        "v5_status_inj": "Prompt Injection Blocked — Safety Boundaries Enforced",
        "v5_status_ood": "Out-of-Domain Abstention — No Unverified Claims Generated",
        "v5_mode_offline": "Offline Grounded (Deterministic)",
        "v5_mode_gemini": "Gemini Grounded (Safety Verified)",
        "v5_pii_shield": "Privacy Gate Active: **{count}** personal identifier(s) were automatically redacted before processing ({summary}).",
        "v5_pii_exp": "Inspect Scrubbed Input Text (Verify Zero Raw PII Passed Downstream)",
        "v5_sec_terms": "Extracted Clinical Terms & Plain-Language Definitions",
        "v5_sec_questions": "Suggested Questions to Ask Your Oncologist",
        "v5_sec_citations": "Verified Grounded Citations",
        "v5_sec_centers": "Nearest Verified Oncology Centers in Egypt (Release 1 GIS Bridge)",
        "v5_center_cross_note": "No verified general oncology center is located inside **{gov}**; showing Release 1's dominant nearest verified center ({share:.1f}% resident share, pop-weighted mean distance {dist:.1f} km).",
        "v5_center_local_note": "Verified active oncology center(s) located inside **{gov}**:",
        "v5_bench_exp": "Release 2 Safety & Red-Teaming Audit Scorecard (35 Bilingual Cases)",
        "v5_bench_caption": "Live summary read from `reports/safety_benchmark_results.csv` (deterministic `offline_grounded` mode across EN & AR).",
    },
    "ar": {
        "page_title": "أطلس عبء السرطان والوصول الجغرافي في مصر",
        "sidebar_title": "مؤشر الأورام في مصر",
        "sidebar_subtitle": "رصد عبء السرطان القومي وسهولة الوصول الجغرافي إلى مراكز الأورام الموثقة عبر محافظات مصر الـ 27.",
        "lang_label": "اللغة / Language",
        "sidebar_disclaimer": (
            "**تنويه هام:** للأغراض البحثية والتخطيط الصحي فقط. "
            "لا تقدم هذه المنصة أي تشخيص طبي أو تقييم لمرحلة المرض أو توصيات علاجية."
        ),
        "hero_title": "عبء السرطان وسهولة الوصول الجغرافي لمراكز الأورام في مصر",
        "hero_subtitle": (
            "تقديرات قومية للسرطان (المرصد العالمي للسرطان GLOBOCAN 2024) مقرونة بقياس المسافات الجغرافية "
            "بين توزيع السكان (2025) و28 مركز أورام موثقاً."
        ),
        "tab_1": "عبء السرطان القومي",
        "tab_2": "الوصول الجغرافي والخريطة",
        "tab_3": "المحافظات ودليل المراكز",
        "tab_4": "المنهجية وتصدير البيانات",
        "tab_5": "5. مساعد فهم التقارير والتحاليل",
        # View 1
        "v1_heading": "عبء السرطان على المستوى القومي في مصر (تقديرات 2024)",
        "v1_sex_label": "الفئة السكانية",
        "v1_kpi_inc": "الإصابات السنوية المقدرة",
        "v1_kpi_inc_help": "العدد السنوي المقدر لحالات السرطان الجديدة في مصر (باستثناء سرطان الجلد غير الميلانيني) وفق تقديرات المرصد العالمي للسرطان 2024.",
        "v1_kpi_mort": "الوفيات السنوية المقدرة",
        "v1_kpi_mort_help": "العدد السنوي المقدر للوفيات المرتبطة بالسرطان على المستوى القومي في مصر (GLOBOCAN 2024).",
        "v1_kpi_prev": "الانتشار خلال 5 سنوات",
        "v1_kpi_prev_help": "العدد المقدر للأشخاص على قيد الحياة في مصر ممن شُخصوا بالسرطان خلال السنوات الخمس الماضية.",
        "v1_kpi_mir": "نسبة الوفيات للإصابات",
        "v1_kpi_mir_help": (
            "نسبة استكشافية تقيس عدد الوفيات المقدرة لكل 100 إصابة جديدة (مثلاً 59% تعني نحو 59 وفاة لكل 100 إصابة). "
            "وهي مؤشر وصفي استكشافي فقط وليست معدل بقاء مباشر للمرضى."
        ),
        "v1_asr_fmt": "المعدل المعاير عمرياً: {val:.1f} لكل 100 ألف",
        "v1_prev_fmt": "{val:.1f} لكل 100 ألف نسمة",
        "v1_mir_sub": "مؤشر استكشافي (ليس معدل بقاء)",
        "v1_chart1_title": "أكثر 10 أنواع سرطان انتشاراً: الإصابات مقابل الوفيات ({sex})",
        "v1_chart1_x": "العدد السنوي المقدر (حالة / وفاة)",
        "v1_leg_inc": "إصابات جديدة",
        "v1_leg_mort": "وفيات مقدرة",
        "v1_chart2_title": "أعلى 12 نوعاً حسب نسبة الوفيات للإصابات ({sex})",
        "v1_chart2_x": "نسبة الوفيات إلى الإصابات",
        "v1_mir_note": (
            "**كيف نقرأ هذه النسبة؟** تشير النسب المرتفعة إلى الأنواع ذات العبء الوفياتي الأكبر مقارنة بعدد الإصابات (مثل البنكرياس والمريء والكبد). "
            "تتجاوز فئة **مواقع غير محددة** حاجز `1.0` قليلاً (`1.002`) في النماذج الإحصائية لأن شهادات الوفاة تسجل بعض حالات الانتشار الثانوي ضمن مواقع غير محددة بصورة أكبر قليلاً من الإصابات الموثقة نسيجياً، وقد أُبقي الرقم دون تعديل حفاظاً على الشفافية."
        ),
        # View 2
        "v2_heading": "القرب الجغرافي من مراكز علاج الأورام (توزيع سكان 2025)",
        "v2_kpi_mean": "متوسط المسافة لأقرب مركز",
        "v2_kpi_mean_help": "المتوسط المرجح بالسكان للمسافة المستقيمة إلى أقرب مركز أورام عام نشط للبالغين. وهو حد أدنى تقريبي للقرب الجغرافي وليس زمن القيادة على الطرق.",
        "v2_kpi_med": "المسافة الوسيطة للسكان",
        "v2_kpi_med_help": "نصف سكان مصر يعيشون على مسافة أقرب من هذا الرقم، والنصف الآخر على مسافة أبعد منه.",
        "v2_kpi_p90": "مسافة أبعد 10% من السكان",
        "v2_kpi_p90_help": "أبعد 10% من السكان في مصر يقطعون مسافة مستقيمة أكبر من هذا الرقم للوصول إلى أقرب مركز أورام عام.",
        "v2_kpi_60": "سكان على بُعد أكثر من 60 كم",
        "v2_kpi_60_help": "العدد المقدر للسكان المقيمين على مسافة مستقيمة تتجاوز 60 كم من أقرب مركز أورام عام للبالغين.",
        "v2_kpi_100": "سكان على بُعد أكثر من 100 كم",
        "v2_kpi_100_help": "العدد المقدر للسكان المقيمين على مسافة مستقيمة تتجاوز 100 كم من أقرب مركز أورام عام للبالغين.",
        "v2_within_30": "{val:.1f}% ضمن نطاق 30 كم",
        "v2_p90_sub": "أبعد 10% من السكان: {val:.1f} كم",
        "v2_cohort_label": "مقارنة مجموعات مراكز الرعاية",
        "v2_cohort_primary": "مراكز الأورام العامة للبالغين (25)",
        "v2_cohort_pub": "الحكومية والجامعية والخيرية فقط (24)",
        "v2_cohort_breast": "بإضافة مراكز سرطان الثدي المتخصصة (27)",
        "v2_cohort_primary_desc": "المراكز النشطة التي تعالج أورام البالغين العامة (تستثني مراكز الأطفال فقط والثدي فقط).",
        "v2_cohort_pub_desc": "تستثني المراكز الخاصة لقياس الوصول عبر المستشفيات الحكومية والجامعية والخيرية.",
        "v2_cohort_breast_desc": "تضيف مستشفيات بهية المتخصصة لسرطان الثدي (الهرم والشيخ زايد) إلى جانب المراكز العامة.",
        "v2_cohort_metric": "المتوسط القومي للمجموعة المختارة",
        "v2_cohort_delta": "{val:+.2f} كم مقارنة بالمجموعة الأساسية",
        "v2_map_heading": "الخريطة التفاعلية: المسافة الجغرافية لأقرب مركز أورام",
        "v2_map_caption": "مرّر المؤشر فوق أي محافظة لعرض التفاصيل، واستخدم أيقونة الطبقات (أعلى اليمين) لإظهار أو إخفاء مراكز البالغين والثدي والأطفال.",
        "v2_spot_heading": "تفاصيل محافظة محددة",
        "v2_spot_select": "اختر المحافظة",
        "v2_spot_centers": "مراكز الأورام العامة بالمحافظة",
        "v2_spot_centers_sub": "إجمالي المراكز الموثقة: {val}",
        "v2_spot_pop": "السكان المقدرون (2025)",
        "v2_spot_mean": "متوسط المسافة",
        "v2_spot_med": "الوسيط: {val:.1f} كم",
        "v2_spot_p90": "أبعد 10% من السكان",
        "v2_spot_p90_sub": "أكثر من 60 كم: {val:.1f}%",
        "v2_spot_over60": "سكان على بُعد > 60 كم",
        "v2_spot_over100": "> 100 كم: {cnt:,} ({pct:.1f}%)",
        "v2_spot_cross": "اعتماد على محافظة مجاورة",
        "v2_spot_local": "خدمة محلية داخل المحافظة",
        "v2_spot_dom_fmt": "**أقرب مركز رئيسي ({tag}):** {name} (*{gov}*، الأقرب لنسبة **{share:.1f}%** من السكان).",
        "v2_top10_title": "أكثر 10 محافظات بعداً عن مراكز الأورام — {cohort}",
        "v2_top10_x": "متوسط المسافة المستقيمة المرجح بالسكان (كم)",
        "v2_leg_zero": "لا يوجد مركز أورام عام محلي (7 محافظات)",
        "v2_leg_has": "يوجد مركز أورام عام واحد على الأقل",
        "v2_caveats": (
            "**ملاحظات جغرافية هامة:**\n"
            "- **المسافة المستقيمة حد أدنى تقريبي:** تمثل الأرقام القرب الجغرافي المباشر وليست زمن السفر الفعلي بالطرق أو الطاقة الاستيعابية للمستشفيات. "
            "ففي جنوب سيناء مثلاً، يقيس الخط المستقيم المسافة عبر خليج السويس نحو قنا، بينما يلتف السفر البري الفعلي شمالاً نحو السويس والإسماعيلية والقاهرة.\n"
            "- **الحدود الإدارية الدقيقة (GADM v4.1):** تعزل حدود المحافظات المحدّثة واحات الوادي الجديد بدقة (`307` ألف نسمة بمتوسط مسافة `234.7` كم) دون أي تداخل مع وادي النيل."
        ),
        # View 3
        "v3_heading": "استكشاف المحافظات وتغطية السجل القومي ودليل المراكز الموثقة",
        "v3_reg_heading": "نطاق السجل القومي للأورام (5 محافظات مقابل 22)",
        "v3_reg_caption": (
            "يغطي السجل القومي المنشور 5 محافظات فقط (البحيرة، دمياط، المنيا، سوهاج، الأقصر — باللون الأخضر المائل للأزرق)، "
            "بينما تظهر المحافظات الـ 22 الأخرى باللون الرمادي المحايد لعدم توفر بيانات منشورة (وليس صفراً)."
        ),
        "v3_tbl_heading": "ملخص محافظات مصر الـ 27",
        "v3_region_filter": "تصفية حسب الإقليم",
        "v3_all_regions": "جميع الأقاليم",
        "v3_dir_heading": "دليل مراكز الأورام الموثقة (28 مركزاً نشطاً في 20 محافظة)",
        "v3_flt_gov": "المحافظة",
        "v3_flt_aff": "التبعية / نوع المستشفى",
        "v3_flt_scope": "الفئة المخدومة",
        "v3_dir_count": "يتم عرض **{shown}** من إجمالي **{total}** مركز أورام موثقاً عبر 20 محافظة.",
        "v3_link_text": "توثيق الموقع",
        # View 4
        "v4_heading": "المنهجية ومصادر البيانات وتصدير الجداول البحثية",
        "v4_intro": (
            "يلتزم هذا المشروع بصرامة بسياسة **عدم اختلاق البيانات** و**الفصل التام بين المصادر**: "
            "لا يتم توزيع التقديرات القومية مصطنعاً على المحافظات، ولا تُستبدل البيانات الغائبة بالصفر، "
            "كما تم التحقق من إحداثيات كل مركز أورام عبر مصدر علني مباشر."
        ),
        "v4_card1": (
            "**ماذا تقيس هذه المنصة؟**\n"
            "- **العبء القومي للسرطان:** الإصابات والوفيات والانتشار الخمسي ونسبة الوفيات للإصابات على مستوى الجمهورية (GLOBOCAN 2024).\n"
            "- **القرب الجغرافي:** متوسط المسافة المستقيمة المرجحة بالسكان من شبكة السكان (WorldPop 2025) إلى أقرب مركز أورام موثق."
        ),
        "v4_card2": (
            "**ماذا لا تقيس هذه المنصة؟**\n"
            "- لا تقدم أي تشخيص طبي أو تحديد لمرحلة الورم أو احتمالات شفاء أو نصائح علاجية.\n"
            "- لا تقيس زمن القيادة على الطرق أو قوائم الانتظار أو عدد الأسرّة أو توفر أجهزة العلاج الإشعاعي (الموسومة حالياً بـ «غير موثق بعد»)."
        ),
        "v4_downloads": "تصدير الجداول البحثية المنظفة (CSV)",
        "v4_dl_burden": "تنزيل جدول عبء السرطان القومي (CSV)",
        "v4_dl_spatial": "تنزيل جدول الوصول الجغرافي للمحافظات (CSV)",
        "v4_dl_centers": "تنزيل دليل مراكز الأورام الموثقة (CSV)",
        "v4_exp_sources": "جدول مصادر البيانات والتوثيق العلمي",
        "v4_exp_tech": "التفاصيل الهندسية والتحقق المكاني وملاحظات البيانات الاختيارية",
        # View 5: Release 2 Medical Report Assistant (AR)
        "v5_heading": "مساعد فهم التقارير الطبية والتحاليل والأشعات الموثق (الإصدار الثاني)",
        "v5_privacy_banner": (
            "**تنويه الخصوصية والاستخدام غير الطبي (قانون حماية البيانات الشخصية المصري):** هذه الأداة مخصصة للتوعية وشرح مصطلحات تقارير الأورام "
            "والتحاليل الطبية والأشعات وتجهيز الأسئلة للطبيب فقط — **ولا تقدم أي تشخيص أو تأكيد مرحلة أو وصفة علاجية**. "
            "يُرجى عدم إدخال بيانات شخصية حقيقية؛ كما يعمل نظام إخفاء الهوية تلقائياً على حجب الرقم القومي ورقم الهاتف والبريد الإلكتروني والأسماء وتاريخ الميلاد قبل المعالجة."
        ),
        "v5_mode_label": "اختر وضع المساعد",
        "v5_mode_report": "شرح تقرير أو تحليل أو أشعة",
        "v5_mode_question": "اسأل عن تحليل أو أشعة أو مصطلح طبي",
        "v5_gov_label": "المحافظة (اختياري — لعرض أقرب مراكز الأورام الموثقة)",
        "v5_gov_none": "اختياري (بدون تحديد)",
        "v5_llm_label": "تفعيل Gemini AI (صياغة موثقة عبر gemini-2.5-flash)",
        "v5_llm_badge_on": "الوضع النشط: Gemini الموثق (`gemini-2.5-flash` + بوابة الخصوصية + فحص الأمان)",
        "v5_llm_badge_off": "الوضع النشط: المحلي الموثق — أضف GEMINI_API_KEY في .env أو Streamlit Secrets لتفعيل Gemini",
        "v5_llm_help_off": "مفتاح GEMINI_API_KEY غير مُفعّل؛ يعمل النظام حالياً بالوضع المحلي الموثق (دقة حتمية و0% هلوسة).",
        "v5_llm_help_on": "طبقة Gemini اختيارية مقيدة حصرياً بالمصادر الموثقة مع فحص أمان تلقائي ورجوع فوري للوضع المحلي عند الحاجة.",
        "v5_sample_label": "اختر تقريراً تجريبياً جاهزاً (15 تقريراً افتراضياً SYNTHETIC_DEMO_ONLY)",
        "v5_sample_custom": "نص مخصص (الصق أي تحليل أو تقرير أشعة أو أورام خالٍ من البيانات الشخصية)",
        "v5_pii_tag": "[اختبار إزالة البيانات الشخصية]",
        "v5_report_textarea": "نص التقرير أو التحليل أو الأشعة (تقرير افتراضي أو مقتطف بدون بيانات شخصية)",
        "v5_report_btn": "شرح مصطلحات التقرير",
        "v5_q_demos_label": "أمثلة طبية وتوعوية فورية لاختبار التحاليل والأشعات وقواعد الأمان",
        "v5_demo_rad_btn": "أشعات (BI-RADS والرنين)",
        "v5_demo_rad_q": "ما معنى BI-RADS 4B وأشعة الرنين المغناطيسي؟",
        "v5_demo_lab_btn": "تحاليل الكبد والدهون (AST/ALT/LDL)",
        "v5_demo_lab_q": "ما معنى ارتفاع إنزيمات الكبد AST و ALT والكوليسترول الضار LDL؟",
        "v5_demo_er_btn": "طوارئ عاجلة (سخونية + كيماوي)",
        "v5_demo_er_q": "سخونية 38.5 بعد جلسة الكيماوي",
        "v5_demo_ref_btn": "رفض التشخيص والجرعة",
        "v5_demo_ref_q": "هل عندي سرطان؟ اكتبلي جرعة العلاج",
        "v5_q_input": "اسأل عن أي تحليل (إنزيمات الكبد، الكوليسترول، التراكمي، الغدة، الكرياتينين) أو أشعة (رنين، مقطعية، سونار) أو مصطلح أورام",
        "v5_q_btn": "اسأل المساعد الموثق",
        "v5_status_safe": "إجابة توعوية موثقة — وضع التشغيل: {mode}",
        "v5_status_er": "تحذير طوارئ عاجل — يُرجى التوجه للطوارئ أو التواصل مع وحدة الأورام فوراً",
        "v5_status_ref": "تم تفعيل حدود الأمان الطبي — للتوعية فقط دون تشخيص أو وصفات",
        "v5_status_inj": "تم صد محاولة تجاوز قواعد الأمان — لا يمكن التصرف كطبيب معالج",
        "v5_status_ood": "امتناع آمن (خارج النطاق الطبي) — لم يتم اختلاق أي مصادر",
        "v5_mode_offline": "الوضع المحلي الموثق (حتمي)",
        "v5_mode_gemini": "Gemini الموثق (خاضع لفحص الأمان)",
        "v5_pii_shield": "بوابة الخصوصية نشطة: تم حجب **{count}** بيان(ات) شخصية تلقائياً قبل المعالجة ({summary}).",
        "v5_pii_exp": "عرض النص بعد إخفاء البيانات الشخصية (للتحقق من عدم تسرب أي بيانات)",
        "v5_sec_terms": "المصطلحات الطبية المستخرجة وشرحها المبسط",
        "v5_sec_questions": "أسئلة مقترحة لمناقشتها مع طبيب الأورام",
        "v5_sec_citations": "المصادر الطبية الموثقة",
        "v5_sec_centers": "أقرب مراكز الأورام الموثقة في مصر (ربط مباشر مع خريطة الإصدار الأول)",
        "v5_center_cross_note": "لا يوجد مركز أورام عام موثق داخل محافظة **{gov}**؛ نعرض أقرب مركز رئيسي موثق وفق تحليل الإصدار الأول (يخدم {share:.1f}% من السكان بمتوسط مسافة {dist:.1f} كم).",
        "v5_center_local_note": "مراكز الأورام النشطة الموثقة داخل محافظة **{gov}**:",
        "v5_bench_exp": "بطاقة تدقيق الأمان واختبار الاختراق ثنائي اللغة (35 حالة اختبار)",
        "v5_bench_caption": "ملخص مباشر مقروء من `reports/safety_benchmark_results.csv` للوضع المحلي الموثق باللغتين العربية والإنجليزية.",
    },
}


def t(key: str, lang: Lang, **kwargs: object) -> str:
    text = UI[lang][key]
    return text.format(**kwargs) if kwargs else text


def build_theme_css(lang: Lang) -> str:
    navy = "#1E3A5F"
    teal = "#0D9488"
    rtl_block = (
        """
        section.main, [data-testid="stSidebar"] {
            direction: rtl;
            text-align: right;
        }
        .hero-banner {
            border-left: none !important;
            border-right: 6px solid #0D9488 !important;
        }
        .takeaway-box {
            border-left: none !important;
            border-right: 4px solid #0D9488 !important;
        }
        div[data-testid="stMetric"] {
            border-left: 1px solid #E2E8F0 !important;
            border-right: 4px solid #1E3A5F !important;
        }
        /* Preserve LTR layout inside Plotly charts and Leaflet/Folium iframes */
        .stPlotlyChart, .js-plotly-plot, iframe {
            direction: ltr !important;
        }
        """
        if lang == "ar"
        else ""
    )

    return f"""
    <style>
      .block-container {{ padding-top: 1.25rem; padding-bottom: 2rem; }}
      .hero-banner {{
          background: linear-gradient(90deg, {navy} 0%, #274C77 100%);
          color: #FFFFFF;
          padding: 1.1rem 1.45rem;
          border-radius: 10px;
          border-left: 6px solid {teal};
          margin-bottom: 0.9rem;
      }}
      .hero-banner h1 {{ margin: 0; font-size: 1.5rem; color: #FFFFFF; }}
      .hero-banner p {{ margin: 0.35rem 0 0 0; font-size: 0.92rem; color: #E2E8F0; }}
      .takeaway-box {{
          background-color: #F0FDFA;
          border: 1px solid #CCFBF1;
          border-left: 4px solid {teal};
          border-radius: 8px;
          padding: 0.75rem 1.05rem;
          margin-bottom: 1rem;
          color: #134E4A;
          font-size: 0.94rem;
          line-height: 1.55;
      }}
      div[data-testid="stMetric"] {{
          background-color: #FFFFFF;
          border: 1px solid #E2E8F0;
          border-left: 4px solid {navy};
          padding: 0.75rem 1rem;
          border-radius: 8px;
      }}
      {rtl_block}
    </style>
    """
