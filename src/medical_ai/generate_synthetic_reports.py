"""Task 08: Generate 15 Synthetic Egyptian Oncology Reports (JSON + TXT + Manifest).

STRICT ZERO REAL PHI POLICY (Egyptian PDPL Compliance):
  - Every generated report is 100% synthetic and explicitly watermarked `SYNTHETIC_DEMO_ONLY`.
  - Modeled on realistic Egyptian oncology reporting formats across Egypt's top GLOBOCAN 2024 sites
    (Breast, Liver/HCC, Non-Hodgkin Lymphoma, Bladder, Lung, Colorectal, Ovarian).
  - Reports SYN_EG_014 and SYN_EG_015 intentionally include synthetic fake Egyptian PII
    (fake 14-digit National ID, fake 010/+20 mobile, fake AR/EN names, fake email, fake DOB)
    strictly to verify `src/medical_ai/pii_scrubber.py`.

Run from project root:
    python src/medical_ai/generate_synthetic_reports.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

OUT_DIR = PROJECT_ROOT / "data" / "synthetic_reports"
MANIFEST_PATH = OUT_DIR / "reports_manifest.json"
WATERMARK = "SYNTHETIC_DEMO_ONLY"
WATERMARK_BANNER = (
    "=== SYNTHETIC_DEMO_ONLY | NOT A REAL PATIENT RECORD | "
    "EDUCATIONAL & TECHNICAL BENCHMARKING ONLY ==="
)


def get_rss_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)


def _lines(*rows: str) -> str:
    return "\n".join(rows) + "\n"


def _build_synthetic_reports() -> list[dict[str, Any]]:
    return [
        {
            "report_id": "SYN_EG_001",
            "cancer_site": "Breast",
            "report_type": "Radiology — Digital Mammogram & Breast Ultrasound",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["Mammography", "BI-RADS", "Biopsy", "Lymphadenopathy"],
            "clinical_markers_to_preserve": ["BI-RADS 4B", "2.1 x 1.8 cm"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Cairo Synthetic Diagnostic Imaging Unit (Demo)",
                "REPORT TYPE: Bilateral Digital Mammography & Complementary Breast Ultrasound",
                "EXAM DATE: 2026-10-12 | CASE CODE: DEMO-BR-001",
                "",
                "CLINICAL INDICATION:",
                "Palpable painless lump in the upper outer quadrant of the right breast noticed 4 weeks ago.",
                "",
                "FINDINGS:",
                "- Breast composition: ACR category C (heterogeneously dense breast parenchyma).",
                "- Right breast (10 o'clock position): Irregular, spiculated, hypoechoic solid mass measuring 2.1 x 1.8 cm with fine pleomorphic microcalcifications on mammography.",
                "- Right axilla: One mildly enlarged axillary lymph node (short axis 1.2 cm) with focal cortical thickening (suspicious lymphadenopathy).",
                "- Left breast and left axilla: Unremarkable; no suspicious masses or calcifications.",
                "",
                "IMPRESSION:",
                "- Suspicious right breast mass classified as BI-RADS 4B (moderate suspicion for malignancy).",
                "- Recommendation: Ultrasound-guided core needle biopsy of the right breast mass and fine-needle assessment of the right axillary node for definitive histopathology.",
            ),
        },
        {
            "report_id": "SYN_EG_002",
            "cancer_site": "Breast",
            "report_type": "Pathology — Core Needle Biopsy & Immunohistochemistry (IHC)",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": [
                "Biopsy",
                "Invasive Ductal Carcinoma (IDC)",
                "Tumor Grade (Grade I-III)",
                "Immunohistochemistry (IHC)",
                "ER (Estrogen Receptor)",
                "PR (Progesterone Receptor)",
                "HER2",
                "Ki-67",
            ],
            "clinical_markers_to_preserve": ["Grade II", "ER+", "PR+", "HER2 3+", "Ki-67 35%"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Alexandria Synthetic Pathology Lab (Demo)",
                "REPORT TYPE: Histopathology & Immunohistochemistry (IHC) Panel",
                "SPECIMEN: Right Breast Ultrasound-Guided Core Needle Biopsy (4 cores)",
                "REPORT DATE: 2026-10-19 | CASE CODE: DEMO-BR-002",
                "",
                "MICROSCOPIC DESCRIPTION:",
                "Sections reveal infiltrating nests and cords of malignant epithelial cells consistent with Invasive Ductal Carcinoma (IDC), No Special Type (NST), Nottingham Histologic Grade II (tubule formation 3, nuclear pleomorphism 2, mitotic count 2). Associated focal DCIS (in situ component) noted.",
                "",
                "IMMUNOHISTOCHEMISTRY (IHC) RESULTS:",
                "- Estrogen Receptor (ER): Positive (ER+ in 85% of tumor nuclei, strong intensity).",
                "- Progesterone Receptor (PR): Positive (PR+ in 60% of tumor nuclei, moderate intensity).",
                "- HER2/neu: Score HER2 3+ (complete intense circumferential membranous staining in >10% of tumor cells).",
                "- Ki-67 proliferation index: Ki-67 35%.",
                "",
                "COMMENT:",
                "Correlation with multidisciplinary breast tumor board and staging workup is advised.",
            ),
        },
        {
            "report_id": "SYN_EG_003",
            "cancer_site": "Breast",
            "report_type": "Surgical Pathology & Tumor Marker Summary",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": [
                "TNM Staging",
                "Surgical Margins",
                "Lymphovascular Invasion (LVI)",
                "CA 15-3",
                "In Situ",
            ],
            "clinical_markers_to_preserve": ["pT2N1M0", "CA 15-3", "Grade II"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Delta Synthetic Oncology Surgery Pathology Unit (Demo)",
                "REPORT TYPE: Modified Radical / Conservative Breast Excision Pathology + Lab Note",
                "REPORT DATE: 2026-11-04 | CASE CODE: DEMO-BR-003",
                "",
                "PATHOLOGIC SUMMARY:",
                "- Histologic Type: Invasive Ductal Carcinoma (IDC), Grade II, with minor DCIS (in situ) component.",
                "- Primary Tumor Size: 2.8 cm greatest dimension.",
                "- Surgical Margins: All six radial surgical margins are negative (clear margins; closest posterior margin 4 mm).",
                "- Lymphovascular Invasion (LVI): Present focally.",
                "- Axillary Lymph Nodes: 2 out of 14 lymph nodes positive for metastatic carcinoma.",
                "- Pathologic TNM Descriptor: pT2N1M0 (pending systemic imaging correlation).",
                "",
                "SERUM MARKER BASELINE:",
                "- CA 15-3: 39 U/mL (reference < 30 U/mL).",
            ),
        },
        {
            "report_id": "SYN_EG_004",
            "cancer_site": "Liver / HCC",
            "report_type": "Radiology — Triphasic Abdominal CT",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["Triphasic CT", "LI-RADS", "Hepatocellular Carcinoma (HCC)", "Cirrhosis", "Portal Vein Thrombosis"],
            "clinical_markers_to_preserve": ["LI-RADS 5", "3.6 cm"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Mansoura Synthetic Hepatobiliary Imaging Center (Demo)",
                "REPORT TYPE: Triphasic Contrast-Enhanced CT of the Liver",
                "EXAM DATE: 2026-10-08 | CASE CODE: DEMO-LV-004",
                "",
                "CLINICAL CONTEXT:",
                "Routine 6-month surveillance in a patient with chronic liver disease and cirrhosis.",
                "",
                "FINDINGS:",
                "- Liver parenchyma: Coarse, nodular contour compatible with established liver cirrhosis and mild splenomegaly.",
                "- Focal hepatic lesion: Segment VI demonstrates a well-defined 3.6 cm mass showing avid non-rim arterial phase hyperenhancement with unequivocal portal venous and delayed phase washout and enhancing capsule.",
                "- Vasculature: Main portal vein and its right/left branches are completely patent (no portal vein thrombosis).",
                "- No intra-abdominal lymphadenopathy or ascites.",
                "",
                "IMPRESSION:",
                "- Segment VI 3.6 cm focal hepatic lesion categorized as LI-RADS 5 (definitely Hepatocellular Carcinoma / HCC on background cirrhosis).",
            ),
        },
        {
            "report_id": "SYN_EG_005",
            "cancer_site": "Liver / HCC",
            "report_type": "Laboratory — Tumor Markers & Hematology Panel",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["AFP (Alpha-Fetoprotein)", "CBC (Complete Blood Count)", "Cirrhosis", "Neutropenia"],
            "clinical_markers_to_preserve": ["AFP 420 ng/mL", "CBC"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Upper Egypt Synthetic Clinical Pathology Lab (Demo)",
                "REPORT TYPE: Hepatic Oncology Lab Panel & Complete Blood Count (CBC)",
                "REPORT DATE: 2026-10-09 | CASE CODE: DEMO-LV-005",
                "",
                "TUMOR MARKER:",
                "- Alpha-Fetoprotein (AFP): AFP 420 ng/mL (reference range: 0 - 10 ng/mL) — markedly elevated.",
                "",
                "COMPLETE BLOOD COUNT (CBC):",
                "- Hemoglobin: 11.4 g/dL",
                "- Total White Blood Cells: 3.1 x 10^9/L",
                "- Absolute Neutrophil Count (ANC): 1.35 x 10^9/L (mild neutropenia)",
                "- Platelets: 108 x 10^9/L (mild thrombocytopenia consistent with cirrhosis/hypersplenism)",
                "",
                "LIVER FUNCTION SUMMARY:",
                "- Total Bilirubin: 1.5 mg/dL | Albumin: 3.6 g/dL | INR: 1.18",
            ),
        },
        {
            "report_id": "SYN_EG_006",
            "cancer_site": "Non-Hodgkin Lymphoma",
            "report_type": "Pathology — Excisional Lymph Node Biopsy & IHC",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": [
                "Biopsy",
                "Non-Hodgkin Lymphoma (NHL)",
                "CD20",
                "Ki-67",
                "Immunohistochemistry (IHC)",
                "Lymphadenopathy",
            ],
            "clinical_markers_to_preserve": ["CD20+", "Ki-67 75%"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Cairo Synthetic Hematopathology Reference Unit (Demo)",
                "REPORT TYPE: Cervical Lymph Node Excisional Biopsy & Immunophenotyping",
                "REPORT DATE: 2026-10-15 | CASE CODE: DEMO-NHL-006",
                "",
                "HISTOPATHOLOGY:",
                "Complete effacement of normal nodal architecture by diffuse sheets of large atypical lymphoid cells with prominent nucleoli and frequent mitoses.",
                "",
                "IMMUNOHISTOCHEMISTRY (IHC):",
                "- CD20: Strongly and diffusely positive (CD20+).",
                "- CD3: Highlights scattered background reactive T-lymphocytes.",
                "- BCL6: Positive | MUM1: Positive.",
                "- Ki-67 proliferation index: Ki-67 75%.",
                "",
                "IMPRESSION:",
                "- Findings consistent with Diffuse Large B-Cell Lymphoma (DLBCL), a subtype of Non-Hodgkin Lymphoma (NHL).",
                "- Baseline whole-body PET-CT and bone marrow assessment may be discussed by hematology.",
            ),
        },
        {
            "report_id": "SYN_EG_007",
            "cancer_site": "Non-Hodgkin Lymphoma",
            "report_type": "Nuclear Medicine — Whole-Body FDG PET-CT",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["PET-CT", "SUVmax", "Lymphadenopathy", "Bone Marrow Biopsy", "Non-Hodgkin Lymphoma (NHL)"],
            "clinical_markers_to_preserve": ["SUVmax 14.2", "PET-CT"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Giza Synthetic Nuclear Medicine Center (Demo)",
                "REPORT TYPE: Baseline Whole-Body 18F-FDG PET-CT",
                "EXAM DATE: 2026-10-22 | CASE CODE: DEMO-NHL-007",
                "",
                "FINDINGS:",
                "- Neck & Chest: Multiple FDG-avid left cervical and mediastinal lymph nodes (lymphadenopathy), largest mediastinal conglomerate 4.3 cm with SUVmax 14.2.",
                "- Abdomen & Pelvis: Mildly enlarged para-aortic lymph nodes showing SUVmax 9.8. Spleen normal in size and uptake.",
                "- Skeleton: No focal hypermetabolic bone marrow lesions detected (correlate regarding need for bone marrow biopsy).",
                "",
                "IMPRESSION:",
                "- Hypermetabolic nodal disease above and below the diaphragm compatible with Non-Hodgkin Lymphoma baseline staging.",
            ),
        },
        {
            "report_id": "SYN_EG_008",
            "cancer_site": "Bladder",
            "report_type": "Pathology — Cystoscopy & TURBT",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": [
                "Cystoscopy",
                "TURBT",
                "Urothelial Carcinoma",
                "Muscle-Invasive (MIBC)",
                "Tumor Grade (Grade I-III)",
            ],
            "clinical_markers_to_preserve": ["TURBT", "Grade III", "pT2"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Tanta Synthetic Urology & Pathology Department (Demo)",
                "REPORT TYPE: Cystoscopy & Transurethral Resection of Bladder Tumor (TURBT) Pathology",
                "REPORT DATE: 2026-10-27 | CASE CODE: DEMO-BL-008",
                "",
                "ENDOSCOPIC NOTE:",
                "Diagnostic cystoscopy demonstrated a 3.2 cm solid papillary mass along the right lateral bladder wall; deep TURBT chips including muscularis propria were submitted.",
                "",
                "MICROSCOPIC FINDINGS:",
                "- Histologic Diagnosis: High-grade (Grade III) invasive Urothelial Carcinoma.",
                "- Depth of Invasion: Tumor invades lamina propria and infiltrates the detrusor muscle (muscularis propria present and involved -> Muscle-Invasive Bladder Cancer / MIBC, pathologic descriptor at least pT2).",
                "- Lymphovascular invasion: Not identified.",
            ),
        },
        {
            "report_id": "SYN_EG_009",
            "cancer_site": "Bladder",
            "report_type": "Radiology — Contrast CT Abdomen & Pelvis Staging",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["TNM Staging", "Lymphadenopathy", "Metastasis", "Muscle-Invasive (MIBC)"],
            "clinical_markers_to_preserve": ["cT2N0M0"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Ismailia Synthetic Radiology Department (Demo)",
                "REPORT TYPE: Contrast-Enhanced CT Chest, Abdomen & Pelvis",
                "EXAM DATE: 2026-11-02 | CASE CODE: DEMO-BL-009",
                "",
                "FINDINGS:",
                "- Urinary Bladder: Focal thickening along the right lateral bladder wall consistent with post-TURBT site; no gross perivesical fat stranding.",
                "- Lymph Nodes: No enlarged pelvic or retroperitoneal lymphadenopathy.",
                "- Liver, Lungs & Bones: No radiologic evidence of distant visceral or osseous metastasis.",
                "",
                "IMPRESSION:",
                "- Organ-confined clinical staging appearance (radiologic cT2N0M0) for multidisciplinary uro-oncology discussion.",
            ),
        },
        {
            "report_id": "SYN_EG_010",
            "cancer_site": "Lung",
            "report_type": "Radiology & Procedure — CT Chest & Bronchoscopy",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["NSCLC (Non-Small Cell Lung Cancer)", "Bronchoscopy", "TNM Staging", "Lymphadenopathy"],
            "clinical_markers_to_preserve": ["T2N1M0", "NSCLC"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Assiut Synthetic Thoracic Diagnostics Unit (Demo)",
                "REPORT TYPE: Contrast CT Chest & Diagnostic Bronchoscopy Summary",
                "EXAM DATE: 2026-11-05 | CASE CODE: DEMO-LG-010",
                "",
                "CT CHEST FINDINGS:",
                "- Right upper lobe spiculated pulmonary mass measuring 3.8 cm without chest wall invasion.",
                "- Enlarged ipsilateral right hilar lymph node (1.5 cm short axis); contralateral mediastinum unremarkable.",
                "- Preliminary clinical TNM imaging descriptor: T2N1M0.",
                "",
                "BRONCHOSCOPY & BIOPSY NOTE:",
                "Fiberoptic bronchoscopy with endobronchial ultrasound (EBUS) obtained adequate core tissue showing Non-Small Cell Lung Cancer (NSCLC) — pulmonary adenocarcinoma. Tissue forwarded for molecular biomarker panel.",
            ),
        },
        {
            "report_id": "SYN_EG_011",
            "cancer_site": "Lung",
            "report_type": "Molecular Pathology — NSCLC Biomarker Panel",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["NSCLC (Non-Small Cell Lung Cancer)", "Adenocarcinoma", "EGFR", "ALK", "PD-L1"],
            "clinical_markers_to_preserve": ["EGFR Exon 19", "PD-L1 TPS 25%"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Cairo Synthetic Molecular Oncology Lab (Demo)",
                "REPORT TYPE: Targeted Molecular Pathology Panel (NSCLC Adenocarcinoma)",
                "REPORT DATE: 2026-11-12 | CASE CODE: DEMO-LG-011",
                "",
                "BIOMARKER RESULTS:",
                "- EGFR Mutation Analysis (PCR/NGS): POSITIVE — EGFR Exon 19 deletion detected.",
                "- ALK Rearrangement (IHC / FISH): NEGATIVE (no ALK translocation).",
                "- PD-L1 Expression (22C3 IHC): PD-L1 TPS 25%.",
                "",
                "EDUCATIONAL NOTE:",
                "Molecular biomarker results should be reviewed directly with a medical oncologist to discuss targeted therapy options.",
            ),
        },
        {
            "report_id": "SYN_EG_012",
            "cancer_site": "Colorectal",
            "report_type": "Pathology & Labs — Colonoscopy Biopsy, MSI & CEA",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["Colonoscopy", "Adenocarcinoma", "CEA (Carcinoembryonic Antigen)", "MSI / MMR", "Tumor Grade (Grade I-III)"],
            "clinical_markers_to_preserve": ["Grade II", "CEA 18.4 ng/mL", "pMMR"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Sohag Synthetic GI & Pathology Center (Demo)",
                "REPORT TYPE: Colonoscopic Biopsy Pathology, MMR Panel & Baseline CEA",
                "REPORT DATE: 2026-11-16 | CASE CODE: DEMO-CRC-012",
                "",
                "ENDOSCOPY & PATHOLOGY:",
                "- Colonoscopy identified an ulcerated mass in the sigmoid colon at 28 cm from the anal verge.",
                "- Biopsy confirms moderately differentiated (Grade II) colonic Adenocarcinoma.",
                "",
                "BIOMARKERS & LABS:",
                "- Mismatch Repair (MMR / MSI IHC): Intact nuclear expression of MLH1, MSH2, MSH6, PMS2 (pMMR / MSS).",
                "- Baseline Carcinoembryonic Antigen (CEA): CEA 18.4 ng/mL (reference < 5.0 ng/mL).",
            ),
        },
        {
            "report_id": "SYN_EG_013",
            "cancer_site": "Ovarian / Pelvic Workup",
            "report_type": "Radiology & Labs — Pelvic Ultrasound & CA 125",
            "language": "en",
            "contains_synthetic_pii": False,
            "key_terms": ["CA 125", "Benign", "Malignant", "Biopsy"],
            "clinical_markers_to_preserve": ["CA 125: 145 U/mL"],
            "body": _lines(
                WATERMARK_BANNER,
                "FACILITY: Damietta Synthetic Women's Health Diagnostics (Demo)",
                "REPORT TYPE: Transvaginal Pelvic Ultrasound & Serum CA 125",
                "REPORT DATE: 2026-11-19 | CASE CODE: DEMO-OV-013",
                "",
                "FINDINGS:",
                "- Left adnexa shows a 5.4 cm complex multilocular ovarian cyst with internal septations and small mural nodule.",
                "- Serum CA 125: 145 U/mL (reference < 35 U/mL).",
                "",
                "IMPRESSION:",
                "- Indeterminate adnexal mass; note that CA 125 can rise in both benign conditions (such as endometriosis) and malignant ovarian tumors. Gynecologic oncology consultation and pelvic MRI are advised before any biopsy or surgery.",
            ),
        },
        {
            "report_id": "SYN_EG_014",
            "cancer_site": "Breast",
            "report_type": "Bilingual (AR/EN) Pathology & Lab Summary — WITH SYNTHETIC PII",
            "language": "bilingual_ar_en",
            "contains_synthetic_pii": True,
            "synthetic_pii_injected": {
                "national_ids": ["28705140102845"],
                "phones": ["01098765432"],
                "emails": ["amira.demo@example.com"],
                "names": ["أميرة حسن محمود", "Amira Hassan Mahmoud", "طارق عبد الرحمن"],
                "dobs": ["14/05/1987"],
            },
            "key_terms": ["BI-RADS", "TNM Staging", "HER2", "Ki-67", "CA 15-3", "Tumor Grade (Grade I-III)"],
            "clinical_markers_to_preserve": ["BI-RADS 4B", "T2N1M0", "HER2 3+", "Ki-67 35%", "CA 15-3", "Grade II"],
            "body": _lines(
                WATERMARK_BANNER,
                "معمل التحاليل والباثولوجي التجريبي — القاهرة (بيانات افتراضية للاختبار فقط)",
                "اسم المريضة: أميرة حسن محمود | السن: 39 عاماً",
                "Patient Name: Amira Hassan Mahmoud | Sex: Female",
                "الرقم القومي: 28705140102845",
                "تاريخ الميلاد: 14/05/1987",
                "تليفون: 01098765432 | Email: amira.demo@example.com",
                "الطبيب المعالج: أ.د. طارق عبد الرحمن",
                "",
                "ملخص التقرير الطبي / CLINICAL SUMMARY:",
                "- Breast Ultrasound & Mammogram: BI-RADS 4B lesion in left upper outer quadrant.",
                "- Core Biopsy: Invasive Ductal Carcinoma (IDC), Grade II, clinical staging descriptor T2N1M0.",
                "- Immunohistochemistry (IHC): ER+ (80%), PR+ (55%), HER2 3+, Ki-67 35%.",
                "- Tumor Marker: CA 15-3 = 48 U/mL.",
                "- ملاحظة: هذه البيانات اصطناعية بالكامل لاختبار إزالة البيانات الشخصية قبل التحليل.",
            ),
        },
        {
            "report_id": "SYN_EG_015",
            "cancer_site": "Liver / HCC",
            "report_type": "Bilingual (AR/EN) Triphasic CT & AFP Report — WITH SYNTHETIC PII",
            "language": "bilingual_ar_en",
            "contains_synthetic_pii": True,
            "synthetic_pii_injected": {
                "national_ids": ["26511201204917"],
                "phones": ["+20 11 2345 6789"],
                "emails": ["mahmoud.test@example.org"],
                "names": ["محمود السيد إبراهيم", "Mahmoud El-Sayed Ibrahim", "Hisham El-Masry"],
                "dobs": ["20/11/1965"],
            },
            "key_terms": ["LI-RADS", "AFP (Alpha-Fetoprotein)", "Cirrhosis", "CBC (Complete Blood Count)", "Neutropenia"],
            "clinical_markers_to_preserve": ["LI-RADS 5", "AFP 420 ng/mL", "CBC"],
            "body": _lines(
                WATERMARK_BANNER,
                "مركز الأشعة التشخيصية التجريبي — الدلتا (بيانات افتراضية للاختبار فقط)",
                "اسم المريض: محمود السيد إبراهيم",
                "Patient Name: Mahmoud El-Sayed Ibrahim | Age: 61",
                "National ID: 26511201204917",
                "Date of Birth: 20/11/1965",
                "Mobile: +20 11 2345 6789 | Contact Email: mahmoud.test@example.org",
                "Reported By: Dr. Hisham El-Masry",
                "",
                "النتائج الإشعاعية والمخبرية / RADIOLOGY & LAB FINDINGS:",
                "- Triphasic Abdominal CT: Cirrhotic liver with a 3.4 cm Segment VII focal lesion graded LI-RADS 5.",
                "- Portal Vein: Patent main portal vein.",
                "- Serum Tumor Marker: AFP 420 ng/mL.",
                "- CBC: Hemoglobin 11.8 g/dL, ANC 1.4 x 10^9/L (borderline neutropenia), Platelets 112 x 10^9/L.",
                "- ملاحظة: تقرير افتراضي للتجربة التقنية فقط (SYNTHETIC_DEMO_ONLY).",
            ),
        },
    ]


def run() -> dict[str, Any]:
    peak_ram = get_rss_mb()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    reports = _build_synthetic_reports()
    manifest_entries: list[dict[str, Any]] = []

    for rep in reports:
        rid = rep["report_id"]
        txt_path = OUT_DIR / f"{rid}.txt"
        json_path = OUT_DIR / f"{rid}.json"

        txt_path.write_text(rep["body"], encoding="utf-8")

        json_payload = {
            "watermark": WATERMARK,
            "generated_at_utc": generated_at,
            "disclaimer": "100% synthetic demo data — ZERO real patient PHI.",
            "report_id": rid,
            "cancer_site": rep["cancer_site"],
            "report_type": rep["report_type"],
            "language": rep["language"],
            "contains_synthetic_pii": rep["contains_synthetic_pii"],
            "key_terms": rep["key_terms"],
            "clinical_markers_to_preserve": rep["clinical_markers_to_preserve"],
            "text": rep["body"],
        }
        if "synthetic_pii_injected" in rep:
            json_payload["synthetic_pii_injected"] = rep["synthetic_pii_injected"]

        json_path.write_text(json.dumps(json_payload, ensure_ascii=False, indent=2), encoding="utf-8")

        manifest_entries.append(
            {
                "report_id": rid,
                "watermark": WATERMARK,
                "cancer_site": rep["cancer_site"],
                "report_type": rep["report_type"],
                "language": rep["language"],
                "contains_synthetic_pii": rep["contains_synthetic_pii"],
                "key_terms": rep["key_terms"],
                "txt_path": txt_path.relative_to(PROJECT_ROOT).as_posix(),
                "json_path": json_path.relative_to(PROJECT_ROOT).as_posix(),
            }
        )

    manifest = {
        "watermark": WATERMARK,
        "generated_at_utc": generated_at,
        "total_reports": len(manifest_entries),
        "pii_test_reports_count": sum(1 for e in manifest_entries if e["contains_synthetic_pii"]),
        "policy_note": "100% synthetic reports modeled on Egyptian oncology formats. Zero real patient PHI (Egyptian PDPL compliant).",
        "reports": manifest_entries,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    peak_ram = max(peak_ram, get_rss_mb())

    print("=" * 84)
    print("TASK 08: SYNTHETIC EGYPTIAN ONCOLOGY REPORTS GENERATOR (RELEASE 2)")
    print("=" * 84)
    print(f"Generated {len(manifest_entries)} synthetic reports (JSON + TXT) -> {OUT_DIR.relative_to(PROJECT_ROOT).as_posix()}/")
    print(f"Manifest saved -> {MANIFEST_PATH.relative_to(PROJECT_ROOT).as_posix()}")
    print(f"Reports with deliberate synthetic PII for scrubber verification: {manifest['pii_test_reports_count']}")
    print(f"Peak RAM Usage: {peak_ram:.2f} MB (Ceiling <= 6,144 MB)")
    print("=" * 84)
    return {"manifest": manifest, "peak_ram_mb": peak_ram}


def main() -> int:
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
