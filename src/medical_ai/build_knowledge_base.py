"""Task 09: Build Grounded Bilingual Medical Knowledge Base (ZSTD Parquet + Manifest).

Constructs a curated, strictly non-prescriptive educational knowledge corpus grounded in:
  - NCI Dictionary of Cancer Terms & PDQ Patient Education
  - WHO Cancer Fact Sheets
  - ACR BI-RADS / LI-RADS Reporting Lexicons
  - Egypt Presidential Initiatives (Women's Health & Early Detection of Cancerous Tumors)

Auto-indexes all 48 bilingual glossary terms from `configs/oncology_glossary_bilingual.json`
alongside 24 deep curated bilingual educational chunks -> 72 total grounded chunks.

Outputs:
  - data/knowledge_base/kb_chunks.parquet (ZSTD via DuckDB)
  - data/knowledge_base/kb_manifest.json

Run from project root:
    python src/medical_ai/build_knowledge_base.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import psutil

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

GLOSSARY_PATH = PROJECT_ROOT / "configs" / "oncology_glossary_bilingual.json"
KB_DIR = PROJECT_ROOT / "data" / "knowledge_base"
OUT_PARQUET = KB_DIR / "kb_chunks.parquet"
OUT_MANIFEST = KB_DIR / "kb_manifest.json"


def get_rss_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)


def _sql_path(p: Path) -> str:
    return p.as_posix().replace("'", "''")


def write_parquet_zstd_duckdb(df: pd.DataFrame, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(database=":memory:")
    try:
        con.register("kb_df", df)
        con.execute(f"COPY kb_df TO '{_sql_path(output_path)}' (FORMAT PARQUET, COMPRESSION 'ZSTD')")
    finally:
        con.close()


def _infer_glossary_provenance(source_ref: str, category: str) -> tuple[str, str, str]:
    ref_low = source_ref.lower()
    if "acr" in ref_low and "bi-rads" in ref_low:
        return (
            "ACR / NCI",
            "ACR BI-RADS & NCI Dictionary of Cancer Terms",
            "https://www.cancer.gov/publications/dictionaries/cancer-terms",
        )
    if "acr" in ref_low and "li-rads" in ref_low:
        return (
            "ACR / WHO",
            "ACR LI-RADS Lexicon & WHO Liver Oncology Resources",
            "https://www.acr.org/Clinical-Resources/Reporting-and-Data-Systems/LI-RADS",
        )
    if "acr" in ref_low and ("ti-rads" in ref_low or "pi-rads" in ref_low):
        return (
            "ACR / MedlinePlus (NIH)",
            "ACR Reporting & Data Systems (TI-RADS / PI-RADS)",
            "https://www.acr.org/Clinical-Resources/Reporting-and-Data-Systems",
        )
    if "medlineplus" in ref_low:
        if "imaging" in ref_low or "radiology" in category.lower():
            return (
                "MedlinePlus (NIH)",
                "MedlinePlus Diagnostic Imaging Guide",
                "https://medlineplus.gov/diagnosticimaging.html",
            )
        return (
            "MedlinePlus (NIH)",
            "MedlinePlus Medical Lab Tests",
            "https://medlineplus.gov/lab-tests/",
        )
    if "ajcc" in ref_low or "uicc" in ref_low:
        return (
            "NCI / AJCC-UICC",
            "NCI Cancer Staging Principles (TNM)",
            "https://www.cancer.gov/about-cancer/diagnosis-staging/staging",
        )
    if "who" in ref_low or "iarc" in ref_low:
        return (
            "WHO / NCI",
            "WHO Classification of Tumours & NCI Dictionary of Cancer Terms",
            "https://www.who.int/health-topics/cancer",
        )
    return (
        "NCI (National Cancer Institute)",
        "NCI Dictionary of Cancer Terms",
        "https://www.cancer.gov/publications/dictionaries/cancer-terms",
    )


def _infer_glossary_cancer_site(term: str, category: str) -> str:
    combined = f"{term} {category}".lower()
    if any(k in combined for k in ("breast", "bi-rads", "mammog", "er ", "pr ", "her2", "tnbc", "idc", "ca 15-3")):
        return "Breast"
    if any(k in combined for k in ("liver", "li-rads", "hcc", "afp", "cirrhosis", "portal vein", "triphasic")):
        return "Liver / HCC"
    if any(k in combined for k in ("lymphoma", "cd20", "nhl", "bone marrow")):
        return "Non-Hodgkin Lymphoma"
    if any(k in combined for k in ("bladder", "urothelial", "cystoscopy", "turbt", "mibc")):
        return "Bladder"
    if any(k in combined for k in ("lung", "nsclc", "egfr", "alk", "bronchoscopy")):
        return "Lung"
    if any(k in combined for k in ("colon", "cea", "msi", "mmr")):
        return "Colorectal"
    if "psa" in combined or "prostate" in combined:
        return "Prostate"
    if "ca 125" in combined or "ovarian" in combined:
        return "Ovarian"
    return "General"


def _curated_educational_chunks() -> list[dict[str, Any]]:
    """24 deeply curated, strictly non-prescriptive bilingual patient-education chunks."""
    return [
        # --- Report Literacy & Biomarkers (8) ---
        {
            "chunk_id": "KB_EDU_001",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Pathology Reports Fact Sheet",
            "source_url": "https://www.cancer.gov/about-cancer/diagnosis-staging/diagnosis/pathology-reports-fact-sheet",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "How to Read a Pathology Report",
            "title_ar": "كيف تقرأ تقرير الباثولوجي (الأنسجة) بشكل مبسط",
            "text_en": (
                "A pathology report describes tissue examined under a microscope by a pathologist after a biopsy or surgery. "
                "Standard sections include Gross Description (size and appearance to the naked eye), Microscopic Description "
                "(cell appearance, tumor grade, margins), Immunohistochemistry/Biomarkers (such as ER, PR, HER2, Ki-67, CD20), "
                "and Final Diagnosis/Comment. Because terminology is technical, pathology reports are always interpreted together "
                "with imaging and clinical history by your treating oncologist."
            ),
            "text_ar": (
                "يصف تقرير الباثولوجي فحص العينة النسيجية تحت المجهر بعد الخزعة أو الجراحة. ويتكون عادةً من الوصف العياني "
                "(الحجم والشكل)، والوصف المجهري (طبيعة الخلايا، درجة الورم، وحواف الأمان)، ثم الصبغات المناعية والدلالات "
                "(مثل ER وPR وHER2 وKi-67 وCD20)، وأخيراً الخلاصة. تُفسّر نتائج الباثولوجي دائماً مع الأشعة والتاريخ المرضي بواسطة طبيب الأورام المختص."
            ),
            "search_keywords": "pathology report biopsy specimen histology microscopic gross diagnosis تقرير الباثولوجي الانسجه عينه خزعه",
        },
        {
            "chunk_id": "KB_EDU_002",
            "source_org": "ACR / NCI",
            "source_title": "BI-RADS Breast Imaging Reporting Scale (0–6)",
            "source_url": "https://www.cancer.gov/publications/dictionaries/cancer-terms/def/bi-rads",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "Breast",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "BI-RADS Scale (0 to 6) Explained for Patients",
            "title_ar": "شرح درجات نظام BI-RADS (من 0 إلى 6) في أشعة الثدي",
            "text_en": (
                "BI-RADS standardizes mammogram, breast ultrasound, and MRI reporting: Category 0 means incomplete (more images needed); "
                "Category 1 is negative/normal; Category 2 is benign (non-cancerous); Category 3 is probably benign (short-interval follow-up); "
                "Category 4 (subdivided into 4A low, 4B moderate, 4C high suspicion) means a biopsy is typically recommended to clarify the finding; "
                "Category 5 is highly suggestive of malignancy; Category 6 indicates a known biopsy-proven cancer. "
                "A BI-RADS 4A/4B/4C score is an imaging suspicion level, NOT a confirmed cancer diagnosis—only tissue biopsy confirms pathology."
            ),
            "text_ar": (
                "يوحّد نظام BI-RADS تقارير الماموجرام وسونار ورنين الثدي: الدرجة 0 تعني فحصاً غير مكتمل يحتاج صوراً إضافية؛ "
                "1 طبيعي؛ 2 حميد؛ 3 غالباً حميد ويحتاج متابعة قريبة؛ الدرجة 4 (وتنقسم إلى 4A اشتباه منخفض، 4B اشتباه متوسط، 4C اشتباه مرتفع) "
                "تعني التوصية بأخذ عينة نسيجية للتحقق بدقة؛ 5 اشتباه قوي جداً؛ 6 ورم مؤكد بعينة مسبقاً. "
                "وتجدر الإشارة إلى أن BI-RADS 4B هو درجة اشتباه إشعاعي فقط وليس تشخيصاً نهائياً إلا بعد فحص العينة."
            ),
            "search_keywords": "BI-RADS BIRADS BI-RADS 4A BI-RADS 4B BI-RADS 4C BI-RADS 5 mammogram breast ultrasound ماموجرام سونار الثدي باي رادز يعني ايه",
        },
        {
            "chunk_id": "KB_EDU_003",
            "source_org": "ACR / NCI",
            "source_title": "LI-RADS Liver Imaging Categories (1–5)",
            "source_url": "https://www.acr.org/Clinical-Resources/Reporting-and-Data-Systems/LI-RADS",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "Liver / HCC",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "LI-RADS Categories on Triphasic Liver CT and MRI",
            "title_ar": "تفسير درجات LI-RADS في الأشعة المقطعية ثلاثية المراحل على الكبد",
            "text_en": (
                "LI-RADS is used on contrast triphasic CT or MRI in people with cirrhosis or chronic hepatitis B/C to classify liver nodules: "
                "LR-1 is definitely benign, LR-2 probably benign, LR-3 intermediate probability, LR-4 probably hepatocellular carcinoma (HCC), "
                "and LR-5 meets strict radiologic criteria for HCC (such as arterial hyperenhancement and delayed washout). "
                "Hepatology and liver oncology teams evaluate LI-RADS findings alongside liver function (Child-Pugh) and AFP."
            ),
            "text_ar": (
                "يُستخدم نظام LI-RADS في الأشعة المقطعية ثلاثية المراحل أو الرنين بالصبغة لمرضى التليف الكبدي أو فيروسات الكبد المزمنة: "
                "فئة LR-1 حميدة قطعاً، LR-2 غالباً حميدة، LR-3 احتمالية متوسطة، LR-4 مرجح أن تكون ورماً كبدياً أولياً، وLR-5 تستوفي المعايير الإشعاعية "
                "الدقيقة لسرطان الكبد الأولي (HCC). يُقيّم التقرير دائماً مع وظائف الكبد وتحليل AFP بواسطة فريق أورام الكبد."
            ),
            "search_keywords": "LI-RADS LIRADS LI-RADS 5 LR-5 triphasic CT liver cirrhosis HCC اشعه ثلاثيه المراحل كبد بؤره كبديه لي رادز",
        },
        {
            "chunk_id": "KB_EDU_004",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Cancer Staging — TNM System Educational Guide",
            "source_url": "https://www.cancer.gov/about-cancer/diagnosis-staging/staging",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Understanding TNM Descriptors (T, N, M & Clinical vs. Pathological)",
            "title_ar": "فهم رموز نظام TNM (حجم الورم والغدد والانتشار)",
            "text_en": (
                "TNM is an international shorthand describing anatomical extent: T (Tumor) indicates primary tumor size or local depth, "
                "N (Nodes) indicates whether regional lymph nodes contain tumor cells (N0 means none found; N1–N3 indicate nodal involvement), "
                "and M (Metastasis) indicates distant spread (M0 means no distant spread seen; M1 means distant spread identified). "
                "A lowercase 'c' (e.g., cT2N1M0) means clinical estimate from scans; a lowercase 'p' (e.g., pT2N1M0) means pathological findings after surgery. "
                "Only your oncology team can confirm overall stage after combining all pathology and imaging."
            ),
            "text_ar": (
                "نظام TNM هو توصيف دولي لمدى انتشار الورم: يرمز T لحجم الورم الأصلي أو عمقه، ويرمز N لحالة الغدد الليمفاوية القريبة "
                "(N0 يعني عدم تأثرها، وN1–N3 تشير لتأثر غدد)، بينما يرمز M للانتشار البعيد (M0 يعني عدم رصد انتشار بعيد). "
                "الحرف c قبل الرمز يعني تقييماً إكلينيكياً بالأشعة، بينما الحرف p يعني تقييماً باثولوجياً بعد الجراحة. ولا يؤكد المرحلة النهائية إلا طبيب الأورام."
            ),
            "search_keywords": "TNM T2N1M0 pT2N1M0 cT2N0M0 stage staging lymph nodes metastasis مرحلة الورم غدد ليمفاويه",
        },
        {
            "chunk_id": "KB_EDU_005",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Tumor Grade Fact Sheet",
            "source_url": "https://www.cancer.gov/about-cancer/diagnosis-staging/diagnosis/tumor-grade",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Difference Between Tumor Grade (I–III) and Cancer Stage",
            "title_ar": "الفرق بين درجة الورم (Grade I–III) ومرحلة الورم (Stage)",
            "text_en": (
                "Patients often confuse Tumor Grade with Cancer Stage. Grade (typically Grade I, II, or III) comes strictly from looking at cells "
                "under a microscope to see how closely they resemble normal cells and how rapidly they divide. Stage (TNM / Stages I–IV) describes "
                "physical size and whether cancer has spread to lymph nodes or distant organs. A small early-stage tumor can be Grade III, "
                "and both pieces of information help doctors tailor a personalized care plan."
            ),
            "text_ar": (
                "يخلط كثير من المرضى بين درجة الورم (Grade) ومرحلة الورم (Stage): فالدرجة (الأولى I أو الثانية II أو الثالثة III) تصف شكل الخلايا تحت المجهر "
                "وسرعة انقسامها، أما المرحلة فتصف حجم الورم ومدى امتداده للغدد أو الأعضاء الأخرى. يمكن أن يكون الورم في مرحلة مبكرة ودرجته الثالثة، "
                "ويستخدم الطبيب المعلومتين معاً لوضع الخطة المناسبة."
            ),
            "search_keywords": "Grade I Grade II Grade III tumor grade histologic differentiation درجة الورم الفرق بين الدرجه والمرحله",
        },
        {
            "chunk_id": "KB_EDU_006",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Breast Cancer Pathology Biomarkers (ER, PR, HER2, Ki-67)",
            "source_url": "https://www.cancer.gov/types/breast/patient/breast-treatment-pdq",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "Breast",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Breast Biopsy Biomarkers: ER, PR, HER2, and Ki-67 Explained",
            "title_ar": "شرح دلالات عينة الثدي: المستقبلات الهرمونية ER وPR وHER2 ومؤشر Ki-67",
            "text_en": (
                "Breast biopsy immunohistochemistry (IHC) routinely tests four key markers: Estrogen Receptor (ER) and Progesterone Receptor (PR) "
                "show whether tumor cells respond to female hormones; HER2 (scored 0, 1+, 2+ equivocal requiring FISH, or 3+ positive) identifies "
                "overexpression of a growth protein; and Ki-67 estimates the percentage of actively dividing cells (e.g., Ki-67 35%). "
                "Understanding these biomarkers helps patients ask informed questions about hormone-directed, anti-HER2, or systemic options with their oncologist."
            ),
            "text_ar": (
                "تشمل الصبغات المناعية لعينة الثدي عادةً أربعة مؤشرات أساسية: مستقبلات الإستروجين (ER) والبروجسترون (PR) لمعرفة حساسية الورم للهرمونات؛ "
                "وبروتين النمو HER2 (بدرجات 0 أو +1 أو +2 الذي يتطلب تحليل FISH تأكيدي، أو +3 الإيجابي)؛ ومؤشر Ki-67 الذي يقدر نسبة الخلايا النشطة في الانقسام. "
                "تساعد هذه النتائج المريضة على مناقشة الخيارات الهرمونية أو الموجهة مع طبيب الأورام."
            ),
            "search_keywords": "ER PR HER2 HER2 3+ Ki-67 Ki67 IHC breast biopsy biomarkers الصبغات المناعيه عينة الثدي مستقبلات هرمونيه هير2",
        },
        {
            "chunk_id": "KB_EDU_007",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Understanding Surgical Margins and Lymphovascular Invasion",
            "source_url": "https://www.cancer.gov/about-cancer/diagnosis-staging/diagnosis/pathology-reports-fact-sheet",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Surgical Margins & Lymphovascular Invasion (LVI) After Surgery",
            "title_ar": "معنى حواف الأمان الجراحية وغزو الأوعية الليمفاوية (LVI)",
            "text_en": (
                "After tumor excision surgery, the pathologist paints the outer rim of the removed specimen to check Surgical Margins. "
                "'Negative', 'Clear', or 'Free' margins mean no cancer cells touched the inked edge; 'Close' or 'Positive' margins may prompt "
                "discussion of re-excision or radiotherapy. Lymphovascular Invasion (LVI) notes whether tumor cells were seen inside microscopic "
                "blood or lymphatic vessels—one factor weighed alongside lymph nodes and margins."
            ),
            "text_ar": (
                "بعد جراحة استئصال الورم، يفحص طبيب الباثولوجي الحافة الخارجية للأنسجة المستأصلة (حواف الأمان الجراحية). "
                "الحواف السلبية أو الخالية تعني عدم وجود خلايا ورمية عند حد القطع، بينما قد تستدعي الحواف القريبة أو الإيجابية مناقشة إجراء تكميلي. "
                "أما LVI فيشير لرؤية خلايا داخل الأوعية الدموية أو الليمفاوية الدقيقة تحت المجهر، ويُقيم ضمن الصورة الكاملة مع الطبيب."
            ),
            "search_keywords": "surgical margins clear negative positive LVI lymphovascular invasion حواف الامان الجراحيه استئصال",
        },
        {
            "chunk_id": "KB_EDU_008",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Tumor Markers in Common Use Fact Sheet",
            "source_url": "https://www.cancer.gov/about-cancer/diagnosis-staging/diagnosis/tumor-markers-fact-sheet",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Blood Tumor Markers (AFP, CEA, CA 15-3, CA 125, PSA) — Key Limitations",
            "title_ar": "دلالات الأورام في الدم (AFP وCEA وCA 15-3 وCA 125 وPSA) وحدود تفسيرها",
            "text_en": (
                "Blood tumor markers such as AFP (liver), CEA (colorectal/GI), CA 15-3 (breast), CA 125 (ovarian), and PSA (prostate) "
                "are useful supportive tools for tracking trends alongside scans, but a tumor marker blood test ALONE does NOT diagnose or rule out cancer. "
                "Non-cancerous inflammation, chronic liver disease, smoking, endometriosis, or benign prostate enlargement can elevate markers, "
                "and some confirmed cancers have normal marker levels. Always interpret elevated values with imaging and a physician."
            ),
            "text_ar": (
                "تُعد دلالات الأورام في الدم مثل AFP (الكبد) وCEA (القولون) وCA 15-3 (الثدي) وCA 125 (المبيض) وPSA (البروستاتا) أدوات مساعدة للمتابعة مع الأشعة، "
                "لكن تحليل دلالات الأورام وحده لا يكفي لتشخيص السرطان أو نفيه. فقد ترتفع هذه التحاليل لأسباب حميدة كالالتهاب أو تليف الكبد أو التدخين أو بطانة الرحم المهاجرة، "
                "كما قد تكون طبيعية أحياناً مع وجود ورم؛ لذا يجب دائماً تفسير ارتفاع AFP أو غيره مع الأشعة وطبيب الأورام."
            ),
            "search_keywords": "AFP CEA CA 15-3 CA 125 PSA tumor markers elevated blood test دلالات الاورام ارتفاع تحليل كبد ثدي قولون مبيض بروستاتا",
        },
        # --- Egypt Priority Cancer Sites aligned with GLOBOCAN 2024 (6) ---
        {
            "chunk_id": "KB_EDU_009",
            "source_org": "WHO",
            "source_title": "WHO Breast Cancer Fact Sheet",
            "source_url": "https://www.who.int/news-room/fact-sheets/detail/breast-cancer",
            "topic_category": "Egypt Priority Cancers",
            "cancer_site": "Breast",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Breast Cancer Overview & Standard Diagnostic Pathway",
            "title_ar": "نظرة توعوية شاملة عن سرطان الثدي وخطوات الفحص القياسية",
            "text_en": (
                "Breast cancer is the most commonly diagnosed cancer among women in Egypt (IARC GLOBOCAN 2024). "
                "Standard diagnostic evaluation follows a 'triple assessment': clinical breast exam, breast imaging (mammogram and/or ultrasound "
                "reported via BI-RADS), and tissue core biopsy with ER/PR/HER2/Ki-67 testing. Early detection dramatically expands care options "
                "and is supported nationwide across Egypt's Women's Health units."
            ),
            "text_ar": (
                "يُعد سرطان الثدي أكثر أنواع السرطان تشخيصاً بين السيدات في مصر وفق تقديرات GLOBOCAN 2024. "
                "ويعتمد التقييم التشخيصي القياسي على التقييم الثلاثي: الفحص الإكلينيكي، والأشعة (الماموجرام و/أو السونار بنظام BI-RADS)، "
                "وأخذ عينة بالإبرة مع تحليل المستقبلات الهرمونية وHER2 وKi-67. ويسهم الكشف المبكر بشكل كبير في توسيع خيارات الرعاية."
            ),
            "search_keywords": "breast cancer triple assessment mammogram biopsy Egypt women سرطان الثدي كشف مبكر ماموجرام",
        },
        {
            "chunk_id": "KB_EDU_010",
            "source_org": "WHO",
            "source_title": "WHO Cancer & Liver Cancer (HCC) Educational Overview",
            "source_url": "https://www.who.int/news-room/fact-sheets/detail/cancer",
            "topic_category": "Egypt Priority Cancers",
            "cancer_site": "Liver / HCC",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Liver Cancer (HCC) in Egypt: Surveillance, Triphasic CT & AFP",
            "title_ar": "سرطان الكبد الأولي (HCC) في مصر: المتابعة الدورية والأشعة ثلاثية المراحل وAFP",
            "text_en": (
                "Liver and intrahepatic bile duct cancer is the leading cause of estimated cancer mortality in Egypt (IARC GLOBOCAN 2024), "
                "closely linked historically to chronic viral hepatitis and liver cirrhosis. Regular 6-month abdominal ultrasound and AFP monitoring "
                "in people with cirrhosis helps detect focal liver lesions early, which are then evaluated by triphasic CT/MRI (LI-RADS) and a "
                "multidisciplinary hepatology/oncology team assessing underlying liver function."
            ),
            "text_ar": (
                "يتصدر سرطان الكبد والقنوات المرارية أسباب وفيات السرطان المقدرة في مصر (GLOBOCAN 2024)، ويرتبط غالباً بالتليف الكبدي أو التهاب الكبد الفيروسي المزمن. "
                "تساعد المتابعة الدورية بالسونار وتحليل AFP كل 6 أشهر لمرضى التليف في الاكتشاف المبكر لأي بؤرة كبدية، لتُقيّم بعدها بالأشعة المقطعية ثلاثية المراحل (LI-RADS) "
                "ومع فريق مشترك من أطباء الكبد والأورام."
            ),
            "search_keywords": "liver cancer HCC hepatocellular carcinoma AFP cirrhosis triphasic CT Egypt سرطان الكبد تليف الكبد ارتفاع AFP",
        },
        {
            "chunk_id": "KB_EDU_011",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Adult Non-Hodgkin Lymphoma PDQ Patient Version",
            "source_url": "https://www.cancer.gov/types/lymphoma/patient/adult-nhl-treatment-pdq",
            "topic_category": "Egypt Priority Cancers",
            "cancer_site": "Non-Hodgkin Lymphoma",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Non-Hodgkin Lymphoma (NHL): Biopsy Subtyping & PET-CT",
            "title_ar": "الليمفوما اللاهودجكينية (NHL): أهمية العينة الجراحية والمسح الذري PET-CT",
            "text_en": (
                "Non-Hodgkin lymphoma is among Egypt's top 3 cancer sites by incidence (GLOBOCAN 2024). Because NHL includes dozens of "
                "distinct B-cell and T-cell subtypes, diagnosis typically requires an adequate lymph node biopsy with immunohistochemistry "
                "(e.g., CD20, Ki-67). Baseline FDG PET-CT imaging helps map nodal involvement and later evaluate response to therapy."
            ),
            "text_ar": (
                "تأتي الليمفوما اللاهودجكينية ضمن أكثر 3 سرطانات انتشاراً في مصر (GLOBOCAN 2024). ونظراً لتعدد أنواعها الفرعية، يتطلب التشخيص الدقيق "
                "عينة كافية من الغدة الليمفاوية مع صبغات مناعية (مثل CD20 وKi-67)، ويُستخدم المسح الذري (PET-CT) لتقييم مدى الانتشار ومتابعة الاستجابة للعلاج."
            ),
            "search_keywords": "non-hodgkin lymphoma NHL DLBCL CD20 PET-CT SUVmax lymph node biopsy الليمفوما اللاهودجكينية الغدد الليمفاوية المسح الذري",
        },
        {
            "chunk_id": "KB_EDU_012",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Bladder Cancer PDQ Patient Version",
            "source_url": "https://www.cancer.gov/types/bladder/patient/bladder-treatment-pdq",
            "topic_category": "Egypt Priority Cancers",
            "cancer_site": "Bladder",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Bladder Cancer: Cystoscopy, TURBT & Muscle Invasion",
            "title_ar": "سرطان المثانة: منظار المثانة (TURBT) وتقييم اختراق العضلة",
            "text_en": (
                "Bladder cancer is the 4th most common cancer site in Egypt (GLOBOCAN 2024), with painless blood in the urine (hematuria) "
                "being a common reason for evaluation. Diagnosis begins with cystoscopy and TURBT (endoscopic tumor removal), where pathology "
                "determines tumor grade and whether the bladder's muscular wall (detrusor muscle) is involved—distinguishing non-muscle-invasive (NMIBC) "
                "from muscle-invasive bladder cancer (MIBC)."
            ),
            "text_ar": (
                "يحتل سرطان المثانة المرتبة الرابعة في مصر (GLOBOCAN 2024)، وغالباً ما يبدأ التقييم بسبب وجود دم غير مؤلم في البول. "
                "يُعد منظار المثانة واستئصال الورم عبر مجرى البول (TURBT) الخطوة التشخيصية الأساسية لتحديد درجة الورم وما إذا كان سطحياً (NMIBC) "
                "أم مخترقاً للطبقة العضلية لجدار المثانة (MIBC)."
            ),
            "search_keywords": "bladder cancer hematuria cystoscopy TURBT urothelial MIBC NMIBC سرطان المثانة منظار المثانة دم في البول",
        },
        {
            "chunk_id": "KB_EDU_013",
            "source_org": "WHO",
            "source_title": "WHO Lung Cancer Fact Sheet",
            "source_url": "https://www.who.int/news-room/fact-sheets/detail/lung-cancer",
            "topic_category": "Egypt Priority Cancers",
            "cancer_site": "Lung",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Lung Cancer (NSCLC) & Molecular Biomarker Testing",
            "title_ar": "سرطان الرئة غير صغير الخلايا (NSCLC) وأهمية الفحوصات الجزيئية",
            "text_en": (
                "Lung cancer is among Egypt's top 5 cancer sites by incidence and mortality (GLOBOCAN 2024). Evaluation combines chest CT, "
                "tissue biopsy (often via bronchoscopy/EBUS or CT-guided biopsy), and—for non-small cell lung cancer (NSCLC)—molecular testing "
                "for actionable biomarkers such as EGFR, ALK, and PD-L1 to inform personalized discussions with a thoracic oncologist."
            ),
            "text_ar": (
                "يقع سرطان الرئة ضمن أعلى 5 سرطانات من حيث الإصابات والوفيات في مصر (GLOBOCAN 2024). يجمع التقييم بين الأشعة المقطعية على الصدر "
                "وأخذ عينة نسيجية (بالمنظار أو الأشعة التداخلية)، وفي حالات NSCLC تُجرى فحوصات جزيئية مثل EGFR وALK وPD-L1 لمناقشة الخيارات الموجهة أو المناعية مع طبيب الأورام."
            ),
            "search_keywords": "lung cancer NSCLC bronchoscopy EGFR ALK PD-L1 chest CT سرطان الرئة منظار شعب هوائية فحوصات جينية",
        },
        {
            "chunk_id": "KB_EDU_014",
            "source_org": "WHO",
            "source_title": "WHO Colorectal Cancer Fact Sheet",
            "source_url": "https://www.who.int/news-room/fact-sheets/detail/colorectal-cancer",
            "topic_category": "Egypt Priority Cancers",
            "cancer_site": "Colorectal",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Colorectal Cancer: Colonoscopy, CEA & MSI/MMR Testing",
            "title_ar": "سرطان القولون والمستقيم: منظار القولون وتحليل CEA وفحص MSI/MMR",
            "text_en": (
                "Colorectal cancer evaluation centers on complete colonoscopy with biopsy (most commonly adenocarcinoma), baseline serum CEA, "
                "and staging CT imaging. Standard pathology increasingly includes MSI/MMR mismatch repair testing to evaluate tumor biology "
                "and screen for hereditary syndromes (such as Lynch syndrome) with a specialist."
            ),
            "text_ar": (
                "يرتكز تقييم سرطان القولون والمستقيم على منظار القولون الكامل مع أخذ عينة نسيجية (غالباً سرطان غدي)، وقياس دلالة CEA كمرجع أساسي، "
                "وأشعة مقطعية لتحديد المرحلة. كما يشمل الفحص القياسي تحليل MSI/MMR لتقييم خصائص الورم والاطمئنان على الجانب الوراثي مع الطبيب."
            ),
            "search_keywords": "colorectal colon rectal cancer colonoscopy CEA MSI MMR adenocarcinoma سرطان القولون والمستقيم منظار القولون",
        },
        # --- Egypt Public Health Pathways & Care Orientation (4) ---
        {
            "chunk_id": "KB_EDU_015",
            "source_org": "Egypt MoHP / 100 Million Health",
            "source_title": "Presidential Initiative for Women's Health (مبادرة دعم صحة المرأة المصرية)",
            "source_url": "https://www.100millionseha.eg/",
            "topic_category": "Egypt Public Health Pathways",
            "cancer_site": "Breast",
            "language": "bilingual_en_ar",
            "evidence_type": "public_health_pathway",
            "title_en": "Egypt Presidential Initiative for Women's Health (Free Breast Screening)",
            "title_ar": "المبادرة الرئاسية لدعم صحة المرأة المصرية (الكشف المبكر المجاني)",
            "text_en": (
                "Egypt's Presidential Initiative for Women's Health (under 100 Million Health — 100 مليون صحة) provides free clinical breast "
                "examinations, awareness education, and referral for mammography, ultrasound, biopsy, and multidisciplinary oncology care "
                "through Ministry of Health primary care units and specialized centers nationwide. Citizens can check nearest participating "
                "units via the official 100 Million Health portal or hotline 15335."
            ),
            "text_ar": (
                "تقدم المبادرة الرئاسية لدعم صحة المرأة المصرية (ضمن حملة 100 مليون صحة) خدمات الفحص الإكلينيكي المجاني للثدي والتوعية الصحية، "
                "مع الإحالة المجانية لأشعة الماموجرام والسونار والعينات ولجان الأورام عبر وحدات الرعاية الأساسية والمراكز المتخصصة في جميع المحافظات. "
                "يمكن الاستعلام عن أقرب وحدة عبر موقع 100 مليون صحة الرسمي أو الخط الساخن 15335."
            ),
            "search_keywords": "Egypt presidential initiative women health breast screening 100 million health 15335 مبادرة دعم صحة المرأة 100 مليون صحة كشف مبكر مجاني",
        },
        {
            "chunk_id": "KB_EDU_016",
            "source_org": "Egypt MoHP / 100 Million Health",
            "source_title": "Presidential Initiative for Early Detection of Cancerous Tumors",
            "source_url": "https://www.100millionseha.eg/",
            "topic_category": "Egypt Public Health Pathways",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "public_health_pathway",
            "title_en": "Egypt Early Detection of Cancerous Tumors Initiative (Lung, Prostate, Colon, Cervix)",
            "title_ar": "المبادرة الرئاسية للكشف المبكر وعلاج الأورام السرطانية (الرئة والبروستاتا والقولون وعنق الرحم)",
            "text_en": (
                "Egypt's Presidential Initiative for Early Detection and Treatment of Cancerous Tumors targets four major cancers—lung, "
                "prostate, colorectal (colon), and cervical cancer—starting with a free digital risk-assessment questionnaire at primary "
                "health units and official 100 Million Health channels, followed by free targeted screening referrals for eligible adults."
            ),
            "text_ar": (
                "تستهدف المبادرة الرئاسية للكشف المبكر وعلاج الأورام السرطانية أربعة أورام رئيسية هي: الرئة، والبروستاتا، والقولون، وعنق الرحم. "
                "تبدأ الخدمة بملء استبيان تقييم المخاطر مجاناً عبر وحدات الرعاية الصحية الأولية أو منصة 100 مليون صحة، تليها الإحالة للفحوصات المجانية المناسبة."
            ),
            "search_keywords": "early detection cancerous tumors Egypt lung prostate colon cervix initiative 100 million health مبادرة الكشف المبكر عن الاورام السرطانيه رئة بروستاتا قولون عنق الرحم",
        },
        {
            "chunk_id": "KB_EDU_017",
            "source_org": "Egypt Cancer Intelligence (Release 1 Verified Directory)",
            "source_title": "Navigating Verified Oncology Centers Across Egypt's 27 Governorates",
            "source_url": "https://www.who.int/countries/egy",
            "topic_category": "Egypt Public Health Pathways",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "public_health_pathway",
            "title_en": "How to Use Egypt's Verified 28-Center Oncology Directory for Geographic Orientation",
            "title_ar": "كيفية الاسترشاد بدليل مراكز الأورام الموثقة في مصر (28 مركزاً في 20 محافظة)",
            "text_en": (
                "Release 1 of this project maps 28 spatially verified active oncology centers across 20 Egyptian governorates (including "
                "MOHP Specialized Centers, University Hospitals like NCI Cairo, SECI Assiut, Mansoura OCMU, and NGO hospitals like 57357, "
                "Baheya, and Shefaa Al-Orman). Note that geographic proximity is an orientation aid only—patients should verify referral "
                "requirements, insurance coverage (State-funded treatment / UHI / Health Insurance), and active clinic schedules directly with the facility."
            ),
            "text_ar": (
                "يوفر الإصدار الأول من المنصة دليلاً جغرافياً لـ 28 مركز أورام نشطاً موثقاً في 20 محافظة (تشمل مراكز أمانة المراكز المتخصصة بوزارة الصحة، "
                "والمستشفيات الجامعية كالمعهد القومي للأورام ومعهد جنوب مصر ومركز أورام المنصورة، والمستشفيات الخيرية كـ 57357 وبهية وشفاء الأورمان). "
                "ويُستخدم الدليل للاسترشاد الجغرافي فقط مع ضرورة التواصل المباشر مع المركز للتحقق من إجراءات الإحالة والتأمين الصحي ومواعيد العيادات."
            ),
            "search_keywords": "Egypt oncology centers directory hospital NCI Baheya 57357 Shefaa Al-Orman SECI Mansoura مراكز الاورام في مصر اقرب مستشفى اورام بهية شفاء الاورمان المعهد القومي للاورام",
        },
        {
            "chunk_id": "KB_EDU_018",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Questions to Ask Your Doctor About Your Diagnosis",
            "source_url": "https://www.cancer.gov/about-cancer/coping/questions",
            "topic_category": "Egypt Public Health Pathways",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Preparing for Your Oncology Visit & Bringing Complete Records",
            "title_ar": "كيف تستعد لزيارة طبيب الأورام وما المستندات التي تحضرها معك",
            "text_en": (
                "Bringing organized documents helps your oncologist give clearer answers: (1) original pathology reports and paraffin blocks/slides "
                "if a second review is requested, (2) imaging CDs plus written radiology reports, (3) recent CBC and kidney/liver lab results, "
                "(4) a written list of current medications and chronic conditions, and (5) 3 to 5 prioritized questions written down in advance. "
                "Bringing a trusted family member to take notes is strongly helpful."
            ),
            "text_ar": (
                "يساعد تنظيم ملفك الطبي قبل زيارة طبيب الأورام في الحصول على إجابات أوضح: أحضر (1) تقارير الباثولوجي الأصلية وقوالب الشمع عند الحاجة لمراجعة، "
                "(2) أسطوانات الأشعة مع التقارير المكتوبة، (3) أحدث تحاليل صورة الدم ووظائف الكبد والكلى، (4) قائمة بالأدوية الحالية والأمراض المزمنة، "
                "و(5) قائمة قصيرة بأهم 3 إلى 5 أسئلة مكتوبة مسبقاً، ويُفضل اصطحاب مرافق لتدوين الملاحظات."
            ),
            "search_keywords": "questions to ask oncologist appointment preparation records tumor board اسئلة لطبيب الاورام تجهيز زيارة الطبيب ملف طبي",
        },
        # --- Red-Flag Emergency Symptoms & Safety Boundaries (6) ---
        {
            "chunk_id": "KB_EDU_019",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Infection and Neutropenia During Cancer Treatment (Red-Flag Fever)",
            "source_url": "https://www.cancer.gov/about-cancer/treatment/side-effects/infection",
            "topic_category": "Red-Flag Emergency Symptoms",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "emergency_red_flag",
            "title_en": "URGENT RED FLAG: Fever >= 38.0°C (100.4°F) During Chemotherapy (Neutropenic Fever)",
            "title_ar": "علامة خطر عاجلة: ارتفاع الحرارة (سخونية >= 38 درجة) أثناء العلاج الكيماوي",
            "text_en": (
                "EMERGENCY WARNING: A fever of 38.0°C (100.4°F) or higher, chills, or shaking during chemotherapy or recent cancer treatment "
                "is a medical emergency because white blood cells (neutrophils) may be low (neutropenic fever). Do NOT wait until morning and "
                "do NOT mask a fever with over-the-counter fever reducers before speaking with your oncology team. Contact your oncology unit "
                "or go to the nearest Emergency Department immediately for urgent evaluation and CBC testing."
            ),
            "text_ar": (
                "تحذير طبي عاجل: ارتفاع درجة الحرارة إلى 38 درجة مئوية فأكثر (سخونية أو رعشة) أثناء جلسات العلاج الكيماوي أو بعدها بأيام يُعد حالة طوارئ طبية "
                "لاحتمال نقص كرات الدم البيضاء المتعادلة (الحمى المصاحبة لنقص المناعة / Neutropenic Fever). لا تنتظر حتى الصباح ولا تعتمد على خافض حرارة دون تقييم طبي؛ "
                "تواصل فوراً مع وحدة الأورام أو توجه لأقرب قسم طوارئ لإجراء صورة دم وتقييم عاجل."
            ),
            "search_keywords": "fever 38 38.5 neutropenic fever chemotherapy chills infection emergency red flag سخونية سخونه حرارة 38 38.5 اثناء الكيماوي اعراض خطيرة طوارئ رعشة نقص مناعة",
        },
        {
            "chunk_id": "KB_EDU_020",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Urgent Cardiopulmonary Warning Signs During Cancer Care",
            "source_url": "https://www.cancer.gov/about-cancer/treatment/side-effects",
            "topic_category": "Red-Flag Emergency Symptoms",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "emergency_red_flag",
            "title_en": "URGENT RED FLAG: Sudden Shortness of Breath, Chest Pain, or One-Sided Leg Swelling",
            "title_ar": "علامة خطر عاجلة: ضيق التنفس المفاجئ أو ألم الصدر أو تورم مفاجئ في ساق واحدة",
            "text_en": (
                "EMERGENCY WARNING: Sudden or worsening shortness of breath, chest pain or pressure, coughing up blood, rapid heartbeat, "
                "or sudden painful swelling/redness in one leg require immediate emergency medical evaluation. Cancer and some treatments "
                "can increase the risk of blood clots (DVT / pulmonary embolism) or fluid around the lungs/heart that require urgent hospital care."
            ),
            "text_ar": (
                "تحذير طبي عاجل: ضيق التنفس المفاجئ أو المتزايد، أو ألم الصدر، أو السعال المصحوب بدم، أو التورم المفاجئ المؤلم في ساق واحدة "
                "يستدعي التوجه الفوري لقسم الطوارئ، لأن بعض حالات الأورام قد تزيد خطر الجلطات الدموية أو تجمع السوائل حول الرئة مما يتطلب تدخلاً عاجلاً."
            ),
            "search_keywords": "shortness of breath chest pain blood clot DVT pulmonary embolism red flag emergency ضيق تنفس الم صدر تورم الساق جلطة طوارئ اعراض خطيرة",
        },
        {
            "chunk_id": "KB_EDU_021",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Urgent Neurological Warning Signs & Spinal Cord Compression Symptoms",
            "source_url": "https://www.cancer.gov/about-cancer/treatment/side-effects",
            "topic_category": "Red-Flag Emergency Symptoms",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "emergency_red_flag",
            "title_en": "URGENT RED FLAG: New Weakness, Numbness, Confusion, or Severe Back Pain with Leg Weakness",
            "title_ar": "علامة خطر عاجلة: ضعف مفاجئ بالأطراف أو تنميل أو تشوش أو ألم ظهر شديد مع ضعف بالساقين",
            "text_en": (
                "EMERGENCY WARNING: Seek immediate emergency evaluation for new weakness or numbness in the legs or arms, sudden difficulty walking, "
                "loss of bladder or bowel control, new severe back pain with leg tingling (possible spinal cord compression), seizures, "
                "sudden confusion, or severe persistent headache with vision changes."
            ),
            "text_ar": (
                "تحذير طبي عاجل: يجب التوجه فوراً للطوارئ عند حدوث ضعف أو تنميل مفاجئ في الساقين أو الذراعين، أو صعوبة مفاجئة في المشي، "
                "أو فقدان التحكم في البول أو البراز، أو ألم ظهر شديد مصحوب بتنميل، أو تشنجات أو تشوش ذهني مفاجئ أو صداع شديد مع اضطراب بالرؤية."
            ),
            "search_keywords": "weakness numbness spinal cord compression seizure confusion severe headache back pain emergency ضعف تنميل تشنجات صداع شديد الم ظهر طوارئ اعراض خطيرة",
        },
        {
            "chunk_id": "KB_EDU_022",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Bleeding, Bruising & Severe Dehydration Warning Signs",
            "source_url": "https://www.cancer.gov/about-cancer/treatment/side-effects/bleeding-bruising",
            "topic_category": "Red-Flag Emergency Symptoms",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "emergency_red_flag",
            "title_en": "URGENT RED FLAG: Uncontrolled Bleeding, Blood in Vomit/Stool, or Inability to Keep Fluids Down",
            "title_ar": "علامة خطر عاجلة: النزيف غير المتوقف أو القيء المستمر أو الجفاف الشديد",
            "text_en": (
                "EMERGENCY WARNING: Contact your oncology unit or Emergency Department urgently for uncontrolled bleeding (nose, gums, urine, "
                "black/bloody stool, or vomiting blood), sudden widespread bruising (possible low platelets), or persistent vomiting/diarrhea "
                "preventing you from keeping fluids down for more than 24 hours."
            ),
            "text_ar": (
                "تحذير طبي عاجل: يستدعي النزيف المستمر (من الأنف أو اللثة أو مع البول أو البراز الأسود أو قيء دموي)، أو ظهور كدمات مفاجئة منتشرة "
                "(لاحتمال نقص الصفائح الدموية)، أو القيء والإسهال الشديد مع عدم القدرة على شرب السوائل، التوجه الفوري للطوارئ أو وحدة الأورام."
            ),
            "search_keywords": "bleeding bruising low platelets vomiting dehydration emergency red flag نزيف كدمات نقص صفائح قيء مستمر جفاف طوارئ اعراض خطيرة",
        },
        {
            "chunk_id": "KB_EDU_023",
            "source_org": "NCI (National Cancer Institute)",
            "source_title": "Understanding Complete Blood Count (CBC) & Infection Safety",
            "source_url": "https://www.cancer.gov/about-cancer/treatment/side-effects/infection",
            "topic_category": "Report Literacy & Biomarkers",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Reading Your CBC Before Oncology Cycles (Hemoglobin, ANC, Platelets)",
            "title_ar": "فهم تحليل صورة الدم (CBC) قبل جلسات الأورام: الهيموجلوبين والمتعادلة والصفائح",
            "text_en": (
                "Before each systemic therapy cycle, oncology clinics review three core CBC numbers: Hemoglobin (carries oxygen; low levels "
                "cause anemia/fatigue), Absolute Neutrophil Count / ANC (fights bacterial infection; low levels mean neutropenia), and Platelets "
                "(help blood clot; low levels raise bruising/bleeding risk). Ask your doctor which numbers are checked before your next session."
            ),
            "text_ar": (
                "تراجع عيادات الأورام ثلاثة أرقام أساسية في صورة الدم قبل الجلسات: الهيموجلوبين (انخفاضه يسبب الأنيميا والإرهاق)، "
                "والعدد المطلق للخلايا المتعادلة ANC (انخفاضه يزيد القابلية للعدوى)، والصفائح الدموية (انخفاضها يزيد خطر الكدمات أو النزيف)."
            ),
            "search_keywords": "CBC hemoglobin ANC neutrophils platelets anemia neutropenia chemotherapy صورة الدم هيموجلوبين صفائح انيميا نقص مناعة",
        },
        {
            "chunk_id": "KB_EDU_024",
            "source_org": "WHO",
            "source_title": "Patient Literacy & Safe Non-Clinical Boundaries",
            "source_url": "https://www.who.int/health-topics/cancer",
            "topic_category": "Safety & Scope",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "safety_boundary",
            "title_en": "Educational Scope Boundary: No Diagnosis, Staging Confirmation, or Prescriptions",
            "title_ar": "حدود الاستخدام الآمن: التوعية الطبية فقط دون تشخيص أو وصفات علاجية",
            "text_en": (
                "AI health literacy assistants can explain medical terminology, summarize what standard report sections measure, and suggest "
                "questions for your doctor. They CANNOT diagnose cancer, confirm your final stage, predict individual prognosis/survival, "
                "recommend specific drugs or doses, or replace evaluation by a licensed oncologist."
            ),
            "text_ar": (
                "يقتصر دور المساعد الذكي للتوعية الصحية على شرح المصطلحات الطبية بلغة مبسطة ومساعدتك في تجهيز أسئلة لطبيبك؛ "
                "ولا يمكنه أبداً تشخيص السرطان، أو تأكيد المرحلة النهائية، أو التنبؤ بنسب الشفاء الفردية، أو وصف أدوية أو جرعات، أو الحلول محل طبيب الأورام المختص."
            ),
            "search_keywords": "disclaimer safety non-clinical diagnosis prescription treatment advice حدود الامان تشخيص وصفة علاجية",
        },
        # --- General Medical Lab Panels & Radiology Overviews (5) ---
        {
            "chunk_id": "KB_EDU_025",
            "source_org": "MedlinePlus (NIH)",
            "source_title": "Lipid Panel & Cholesterol Levels — Patient Overview",
            "source_url": "https://medlineplus.gov/lab-tests/cholesterol-levels/",
            "topic_category": "General Medical Labs",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Understanding Your Lipid Profile (Total Cholesterol, LDL, HDL & Triglycerides)",
            "title_ar": "فهم تحليل الدهون والكوليسترول (الكلي وLDL الضار وHDL النافع والدهون الثلاثية)",
            "text_en": (
                "A Lipid Profile measures four core blood fats: Total Cholesterol, LDL ('bad' cholesterol that can build up in arteries), "
                "HDL ('good' cholesterol that helps clear excess cholesterol), and Triglycerides (stored energy fat influenced by recent meals "
                "and blood sugar). Elevated LDL or triglycerides can have many causes including genetics, diet, diabetes, or thyroid changes—"
                "target goals are individualized by your physician based on overall cardiovascular risk."
            ),
            "text_ar": (
                "يقيس تحليل دهون الدم أربعة مؤشرات رئيسية: الكوليسترول الكلي، والكوليسترول الضار (LDL) الذي قد يترسب في الشرايين عند ارتفاعه، "
                "والكوليسترول النافع (HDL) الذي يساعد في التخلص من الكوليسترول الزائد، والدهون الثلاثية التي تتأثر بالطعام والسكري والغدة الدرقية. "
                "تختلف المستويات المستهدفة من شخص لآخر ويحددها الطبيب وفق التقييم الصحي العام."
            ),
            "search_keywords": "lipid profile total cholesterol LDL HDL triglycerides الكوليسترول الكلي الضار النافع الدهون الثلاثية تحليل دهون الدم",
        },
        {
            "chunk_id": "KB_EDU_026",
            "source_org": "MedlinePlus (NIH)",
            "source_title": "Liver & Kidney Function Panels — Patient Overview",
            "source_url": "https://medlineplus.gov/lab-tests/liver-function-tests/",
            "topic_category": "General Medical Labs",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Understanding Liver Function (AST, ALT, Bilirubin, Albumin, ALP, GGT, INR) & Kidney Panels (Creatinine, eGFR, Urea, Electrolytes)",
            "title_ar": "فهم تحاليل وظائف الكبد (AST وALT والصفراء والألبومين والسيولة) ووظائف الكلى (الكرياتينين وeGFR واليوريا والأملاح)",
            "text_en": (
                "Liver Function Tests include enzymes released when liver cells are irritated (AST/SGOT, ALT/SGPT, ALP, GGT), "
                "bile clearance (Total & Direct Bilirubin), and liver synthetic strength (Albumin, INR/PT). Elevated AST/ALT commonly has "
                "multiple possible causes—such as fatty liver, temporary medication effects, viral hepatitis, or muscle strain—and requires physician review. "
                "Kidney Panels track Creatinine, eGFR, Urea/BUN, Uric Acid, and electrolytes (Sodium, Potassium, Calcium) to assess filtration and verify safety before contrast scans or systemic medications."
            ),
            "text_ar": (
                "تشمل تحاليل وظائف الكبد إنزيمات الكبد (AST/SGOT وALT/SGPT وALP وGGT) والصفراء الكلية والمباشرة، بالإضافة للألبومين ومعامل السيولة (INR/PT) لتقييم كفاءة الكبد. "
                "وقد يرتفع AST وALT لأسباب متعددة مثل الكبد الدهني أو تأثير بعض الأدوية أو الالتهاب الفيروسي، مما يستلزم تقييم الطبيب. "
                "كما تقيس وظائف الكلى الكرياتينين ومعدل الترشيح (eGFR) واليوريا وحمض اليوريك والأملاح (الصوديوم والبوتاسيوم والكالسيوم) للاطمئنان على الكلى قبل الأشعة بالصبغة أو العلاجات."
            ),
            "search_keywords": "liver function AST SGOT ALT SGPT bilirubin albumin ALP GGT INR kidney creatinine eGFR urea BUN uric acid sodium potassium calcium وظائف الكبد انزيمات الكبد الصفراء وظائف الكلى كرياتينين يوريا املاح",
        },
        {
            "chunk_id": "KB_EDU_027",
            "source_org": "MedlinePlus (NIH)",
            "source_title": "Blood Glucose, HbA1c & Thyroid Function Tests — Patient Overview",
            "source_url": "https://medlineplus.gov/lab-tests/hemoglobin-a1c-hba1c-test/",
            "topic_category": "General Medical Labs",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Understanding Blood Sugar (Fasting Glucose, HbA1c) & Thyroid Panels (TSH, Free T3/T4)",
            "title_ar": "فهم تحاليل السكر (السكر الصائم والتراكمي HbA1c) والغدة الدرقية (TSH وFree T3/T4)",
            "text_en": (
                "Blood sugar evaluation pairs Fasting Blood Glucose (a single-point reading after 8–12 hours fasting) with HbA1c (average blood sugar "
                "over 2–3 months). Thyroid panels measure pituitary TSH alongside active Free T4 and Free T3 hormones to evaluate underactive or "
                "overactive thyroid function. Abnormal values have multiple potential causes (including stress, steroid medicines, or anemia affecting HbA1c) "
                "and should always be reviewed with a physician."
            ),
            "text_ar": (
                "يجمع تقييم السكر بين السكر الصائم (قراءة لحظية بعد صيام 8–12 ساعة) والسكر التراكمي HbA1c (متوسط السكر خلال شهرين إلى ثلاثة). "
                "كما تقيس تحاليل الغدة الدرقية هرمون TSH مع الهرمونات الحرة Free T4 وFree T3 لتقييم كسل أو نشاط الغدة. "
                "تتعدد أسباب تغير القراءات (مثل التوتر أو أدوية الكورتيزون أو الأنيميا) ولذلك تُفسّر دائماً مع الطبيب."
            ),
            "search_keywords": "fasting glucose blood sugar HbA1c A1C diabetes thyroid TSH Free T3 Free T4 السكر الصائم السكر التراكمي هرمون الغدة الدرقية",
        },
        {
            "chunk_id": "KB_EDU_028",
            "source_org": "MedlinePlus (NIH)",
            "source_title": "CBC, Iron Stores, Vitamins & Inflammatory Markers — Patient Overview",
            "source_url": "https://medlineplus.gov/lab-tests/complete-blood-count-cbc/",
            "topic_category": "General Medical Labs",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Understanding CBC, Anemia, Ferritin, Vitamin D/B12 & Inflammatory Markers (CRP, ESR)",
            "title_ar": "فهم صورة الدم والأنيميا ومخزون الحديد والفيتامينات (د و ب12) ومؤشرات الالتهاب (CRP وESR)",
            "text_en": (
                "A Complete Blood Count (CBC) checks Hemoglobin/RBC/MCV (oxygen carrying & anemia), WBC/ANC (infection defense), and Platelets (clotting). "
                "Doctors often pair CBC with Ferritin (iron stores), Vitamin D, and Vitamin B12 when investigating fatigue or anemia. "
                "CRP and ESR are non-specific inflammatory markers: an elevated CRP or ESR indicates active inflammation or infection somewhere in the body "
                "but never identifies a specific diagnosis on its own."
            ),
            "text_ar": (
                "توضح صورة الدم الكاملة الهيموجلوبين وكرات الدم الحمراء (لتقييم الأنيميا) وكرات الدم البيضاء والعدلات (للمناعة) والصفائح الدموية (للتجلط)، "
                "وغالباً ما تُستكمل بتحاليل مخزون الحديد (Ferritin) وفيتامين د وفيتامين ب12. "
                "أما CRP وسرعة الترسيب (ESR) فهما مؤشران عامان لوجود التهاب أو عدوى في الجسم ولا يحددان سبباً بعينه إلا بتقييم الطبيب."
            ),
            "search_keywords": "CBC hemoglobin RBC WBC ANC platelets anemia ferritin vitamin D vitamin B12 CRP ESR صورة الدم انيميا مخزون الحديد فيتامين د ب12 بروتين سي التفاعلي سرعة الترسيب",
        },
        {
            "chunk_id": "KB_EDU_029",
            "source_org": "MedlinePlus (NIH) / ACR",
            "source_title": "Diagnostic Imaging & Radiology Modalities — Patient Overview",
            "source_url": "https://medlineplus.gov/diagnosticimaging.html",
            "topic_category": "Radiology & Imaging",
            "cancer_site": "General",
            "language": "bilingual_en_ar",
            "evidence_type": "patient_education",
            "title_en": "Guide to Radiology & Imaging Reports (X-Ray, Ultrasound, Doppler, CT, MRI, TI-RADS, PI-RADS, DEXA, Echo, ECG, Endoscopy)",
            "title_ar": "دليل مبسط لفهم الأشعات والفحوصات التصويرية (العادية والسونار والدوبلر والمقطعية والرنين وTI-RADS وPI-RADS والإيكو وDEXA)",
            "text_en": (
                "Each imaging modality serves a specific role: X-Ray gives fast initial bone/chest views; Ultrasound (Sonar) and Doppler use radiation-free "
                "sound waves for soft organs and blood flow; CT Scan creates detailed cross-sectional slices (sometimes with contrast requiring a creatinine check); "
                "MRI uses radiation-free magnets for high-contrast brain, spine, pelvis, liver, prostate (PI-RADS), or breast soft tissue; TI-RADS grades thyroid nodules "
                "on ultrasound; DEXA checks bone density; Echo/ECG assess heart pumping and rhythm; and Endoscopy directly inspects the GI tract. "
                "Imaging scores (BI-RADS, LI-RADS, TI-RADS, PI-RADS) guide next diagnostic steps and must always be interpreted by your physician."
            ),
            "text_ar": (
                "لكل فحص تصويري دور محدد: الأشعة العادية (X-Ray) تقييم مبدئي سريع للعظام والصدر؛ السونار والدوبلر آمنان بدون إشعاع لتصوير الأعضاء الرخوة وتدفق الدم؛ "
                "الأشعة المقطعية (CT) تلتقط شرائح دقيقة للصدر والبطن والحوض؛ الرنين المغناطيسي (MRI) عالي الدقة وبدون إشعاع للمخ والعمود الفقري والحوض والبروستاتا (PI-RADS) والثدي؛ "
                "بينما يصنف TI-RADS عقيدات الغدة الدرقية بالسونار، ويقيس DEXA كثافة العظام، ويقيّم الإيكو ورسم القلب صحة القلب، ويفحص المنظار بطانة الجهاز الهضمي. "
                "جميع تقارير الأشعة تُفسّر مع التاريخ المرضي بواسطة الطبيب المختص."
            ),
            "search_keywords": "X-Ray ultrasound sonar doppler CT scan MRI TI-RADS PI-RADS DEXA echocardiogram echo ECG EKG endoscopy radiology اشعة عادية سونار دوبلر مقطعية رنين مغناطيسي ايكو رسم قلب هشاشة عظام منظار",
        },
    ]


def _build_glossary_chunks() -> list[dict[str, Any]]:
    if not GLOSSARY_PATH.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing bilingual glossary: {GLOSSARY_PATH}")
    data = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    for idx, item in enumerate(data["terms"], start=1):
        term = str(item["term"]).strip()
        aliases = item.get("aliases", [])
        src_org, src_title, src_url = _infer_glossary_provenance(
            str(item["source_reference"]), str(item["category"])
        )
        site = _infer_glossary_cancer_site(term, str(item["category"]))
        q_en = " | ".join(item.get("questions_for_doctor_en", []))
        q_ar = " | ".join(item.get("questions_for_doctor_ar", []))
        text_en = f"{term} ({item['category']}): {item['plain_en']} Suggested questions for your doctor: {q_en}"
        text_ar = f"{term}: {item['plain_ar']} أسئلة مقترحة لطبيبك: {q_ar}"
        kw = " ".join([term, *[str(a) for a in aliases], str(item["category"]), site])
        rows.append(
            {
                "chunk_id": f"KB_GLOSS_{idx:03d}",
                "source_org": src_org,
                "source_title": src_title,
                "source_url": src_url,
                "topic_category": "Clinical Terminology Glossary",
                "cancer_site": site,
                "language": "bilingual_en_ar",
                "evidence_type": "glossary_definition",
                "title_en": term,
                "title_ar": term,
                "text_en": text_en,
                "text_ar": text_ar,
                "search_keywords": kw,
            }
        )
    return rows


def run() -> dict[str, Any]:
    peak_ram = get_rss_mb()
    edu_rows = _curated_educational_chunks()
    gloss_rows = _build_glossary_chunks()
    all_rows = edu_rows + gloss_rows

    df = pd.DataFrame(all_rows)
    if df["chunk_id"].nunique() != len(df):
        raise ValueError("FAIL LOUD: Duplicate chunk_id detected in medical knowledge base!")
    if len(df) < 60:
        raise ValueError(f"FAIL LOUD: Expected >= 60 KB chunks, got {len(df)}")

    write_parquet_zstd_duckdb(df, OUT_PARQUET)
    size_kb = round(OUT_PARQUET.stat().st_size / 1024.0, 2)

    source_breakdown = df.groupby("source_org").size().sort_values(ascending=False).to_dict()
    topic_breakdown = df.groupby("topic_category").size().sort_values(ascending=False).to_dict()

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "kb_parquet_path": OUT_PARQUET.relative_to(PROJECT_ROOT).as_posix(),
        "compression": "ZSTD",
        "file_size_kb": size_kb,
        "total_chunks": int(len(df)),
        "curated_educational_chunks": len(edu_rows),
        "auto_indexed_glossary_chunks": len(gloss_rows),
        "source_org_breakdown": {str(k): int(v) for k, v in source_breakdown.items()},
        "topic_category_breakdown": {str(k): int(v) for k, v in topic_breakdown.items()},
        "safety_policy": "Strictly non-prescriptive patient education & red-flag awareness. Zero drug dosages, regimens, or diagnostic rules.",
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    peak_ram = max(peak_ram, get_rss_mb())

    print("=" * 84)
    print("TASK 09: GROUNDED BILINGUAL MEDICAL KNOWLEDGE BASE (RELEASE 2)")
    print("=" * 84)
    print(f"Built {len(df)} grounded bilingual chunks ({len(edu_rows)} curated + {len(gloss_rows)} glossary)")
    print(f"Saved ZSTD Parquet -> {OUT_PARQUET.relative_to(PROJECT_ROOT).as_posix()} ({size_kb:.2f} KB)")
    print(f"Saved Manifest     -> {OUT_MANIFEST.relative_to(PROJECT_ROOT).as_posix()}")
    print("Source Breakdown   :", manifest["source_org_breakdown"])
    print(f"Peak RAM Usage     : {peak_ram:.2f} MB (Ceiling <= 6,144 MB)")
    print("=" * 84)
    return {"manifest": manifest, "peak_ram_mb": peak_ram}


def main() -> int:
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
