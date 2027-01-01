"""Task 10: Structured Oncology Report Parser & Release 1 Verified Center Navigator.

Functions:
  1. `extract_report_findings(redacted_text: str) -> dict`:
     Extracts recognized clinical terms and matched value snippets from PII-redacted text using
     `configs/oncology_glossary_bilingual.json` + structured clinical regex patterns, and infers
     a non-diagnostic `report_topic_site` solely to focus educational KB retrieval.
  2. `lookup_verified_centers_for_governorate(governorate_query: str | None) -> list[dict]`:
     Reads directly from Release 1's `data/mart/fact_oncology_centers.parquet`,
     `dim_governorate.parquet`, and `fact_spatial_access.parquet` to connect patients with
     verified Egyptian oncology centers (and surfaces the dominant nearest verified center for
     governorates with 0 local facilities, such as Suez or frontier governorates).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from src.etl.normalize_geo import map_governorate_to_pcode

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GLOSSARY_PATH = PROJECT_ROOT / "configs" / "oncology_glossary_bilingual.json"
MART_DIR = PROJECT_ROOT / "data" / "mart"

# Human-readable labels aligned with Release 1 bilingual UI
AFFILIATION_EN: dict[str, str] = {
    "MOHP_SMC": "MOHP Specialized Centers",
    "University": "University Hospital",
    "NGO": "Non-Profit / Charity",
    "MOHP_GOTHI": "Teaching Hospitals (GOTHI)",
    "UHI": "Universal Health Insurance",
    "Private": "Private Center",
    "Military_Police": "Military / Police Hospital",
}
AFFILIATION_AR: dict[str, str] = {
    "MOHP_SMC": "وزارة الصحة (أمانة المراكز المتخصصة)",
    "University": "مستشفى جامعي",
    "NGO": "مستشفى خيري / غير هادف للربح",
    "MOHP_GOTHI": "هيئة المستشفيات التعليمية",
    "UHI": "التأمين الصحي الشامل",
    "Private": "مركز خاص",
    "Military_Police": "مستشفى عسكري / شرطة",
}
SCOPE_EN: dict[str, str] = {
    "All": "All Patients (General Oncology)",
    "Adults": "Adults Oncology",
    "Pediatric": "Pediatric Oncology",
    "Women_Breast": "Women's Breast Cancer",
}
SCOPE_AR: dict[str, str] = {
    "All": "جميع المرضى (أورام عامة)",
    "Adults": "أورام البالغين",
    "Pediatric": "أورام الأطفال",
    "Women_Breast": "سرطان الثدي للسيدات",
}

# Rich structured value-capture patterns mapped directly to canonical glossary `term` keys
_STRUCTURED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("BI-RADS", re.compile(r"\bBI-?RADS(?:\s*(?:category\s*)?[0-6][A-Ca-c]?)?\b", flags=re.IGNORECASE)),
    ("LI-RADS", re.compile(r"\b(?:LI-?RADS|LR)[-\s]*[1-5]\b|\bLI-?RADS\b", flags=re.IGNORECASE)),
    ("TNM Staging", re.compile(r"\b[cp]?T[0-4][a-c]?N[0-3][a-c]?M[01]\b|\bTNM\b", flags=re.IGNORECASE)),
    ("Tumor Grade (Grade I-III)", re.compile(r"\b(?:Nottingham\s+)?(?:Histologic\s+)?Grade\s*(?:III|II|I|[1-3])\b|\b(?:High|Low)-grade\b", flags=re.IGNORECASE)),
    ("ER (Estrogen Receptor)", re.compile(r"\bER\s*[\+\-](?:\s*\(\d+%\))?|\bEstrogen\s+Receptor\b", flags=re.IGNORECASE)),
    ("PR (Progesterone Receptor)", re.compile(r"\bPR\s*[\+\-](?:\s*\(\d+%\))?|\bProgesterone\s+Receptor\b", flags=re.IGNORECASE)),
    ("HER2", re.compile(r"\bHER2(?:/neu)?(?:\s*(?:score\s*)?[0-3]\+?)?(?![A-Za-z0-9])", flags=re.IGNORECASE)),
    ("Ki-67", re.compile(r"\bKi-?67(?:\s*(?:proliferation\s+index\s*[:=]?\s*)?\d+\s*%)?(?![A-Za-z0-9])", flags=re.IGNORECASE)),
    ("AFP (Alpha-Fetoprotein)", re.compile(r"\bAFP(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*(?:ng/mL|IU/mL)?)?\b|\bAlpha-?Fetoprotein\b", flags=re.IGNORECASE)),
    ("CEA (Carcinoembryonic Antigen)", re.compile(r"\bCEA(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*ng/mL)?\b|\bCarcinoembryonic\s+Antigen\b", flags=re.IGNORECASE)),
    ("CA 15-3", re.compile(r"\bCA\s*15[\-\.]3(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*U/mL)?\b", flags=re.IGNORECASE)),
    ("CA 125", re.compile(r"\bCA[\-\s]*125(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*U/mL)?\b", flags=re.IGNORECASE)),
    ("PSA (Prostate-Specific Antigen)", re.compile(r"\b(?:Total\s+|Free\s+)?PSA(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*ng/mL)?\b", flags=re.IGNORECASE)),
    ("SUVmax", re.compile(r"\bSUV\s*max(?:\s*[:=]?\s*\d+(?:\.\d+)?)?\b", flags=re.IGNORECASE)),
    ("CD20", re.compile(r"\bCD20\+?(?:\s*positive)?(?![A-Za-z0-9])", flags=re.IGNORECASE)),
    ("EGFR", re.compile(r"\bEGFR(?:\s*(?:Exon\s*\d+|L858R|Mutation))?\b", flags=re.IGNORECASE)),
    ("ALK", re.compile(r"\bALK(?:\s*(?:Rearrangement|Translocation|\+))?(?![A-Za-z0-9])", flags=re.IGNORECASE)),
    ("PD-L1", re.compile(r"\bPD-?L1(?:\s*(?:TPS|CPS)\s*\d+\s*%)?(?![A-Za-z0-9])", flags=re.IGNORECASE)),
    ("Surgical Margins", re.compile(r"\b(?:clear|free|negative|positive|close|surgical)\s+margins?\b", flags=re.IGNORECASE)),
    ("Lymphovascular Invasion (LVI)", re.compile(r"\bLymphovascular\s+Invasion\b|\bLVI\b", flags=re.IGNORECASE)),
    ("Neutropenia", re.compile(r"\b(?:mild\s+|borderline\s+|febrile\s+)?neutropenia\b|\bANC\s*[:=]?\s*\d+(?:\.\d+)?", flags=re.IGNORECASE)),
    ("CBC (Complete Blood Count)", re.compile(r"\bComplete\s+Blood\s+Count\b|\bCBC\b", flags=re.IGNORECASE)),
    # General Medical Labs & Radiology Structured Value Extractors
    ("Total Cholesterol (الكوليسترول الكلي)", re.compile(r"\bTotal\s+Cholesterol(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|الكوليسترول\s+الكلي", flags=re.IGNORECASE)),
    ("LDL Cholesterol (الكوليسترول الضار)", re.compile(r"\bLDL(?:-C|\s+Cholesterol)?(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|الكوليسترول\s+الضار", flags=re.IGNORECASE)),
    ("HDL Cholesterol (الكوليسترول النافع)", re.compile(r"\bHDL(?:-C|\s+Cholesterol)?(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|الكوليسترول\s+النافع", flags=re.IGNORECASE)),
    ("Triglycerides (الدهون الثلاثية)", re.compile(r"\bTriglycerides(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|الدهون\s+الثلاثية", flags=re.IGNORECASE)),
    ("AST / SGOT (إنزيم الكبد AST)", re.compile(r"\b(?:AST|SGOT)(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*(?:U/L|IU/L)?)?\b", flags=re.IGNORECASE)),
    ("ALT / SGPT (إنزيم الكبد ALT)", re.compile(r"\b(?:ALT|SGPT)(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*(?:U/L|IU/L)?)?\b", flags=re.IGNORECASE)),
    ("Bilirubin — Total & Direct (الصفراء / البيليروبين)", re.compile(r"\b(?:Total\s+|Direct\s+)?Bilirubin(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|البيليروبين|الصفراء", flags=re.IGNORECASE)),
    ("Albumin (الألبومين)", re.compile(r"\b(?:Serum\s+)?Albumin(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*g/dL)?\b|الألبومين", flags=re.IGNORECASE)),
    ("ALP (Alkaline Phosphatase)", re.compile(r"\b(?:ALP|Alkaline\s+Phosphatase)(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*U/L)?\b", flags=re.IGNORECASE)),
    ("GGT (Gamma-Glutamyl Transferase)", re.compile(r"\bGGT(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*U/L)?\b", flags=re.IGNORECASE)),
    ("INR / PT (سيولة الدم)", re.compile(r"\bINR(?:\s*[:=]?\s*\d+(?:\.\d+)?)?\b|\bProthrombin\s+Time\b|سيولة\s+الدم", flags=re.IGNORECASE)),
    ("Creatinine (الكرياتينين)", re.compile(r"\b(?:Serum\s+)?Creatinine(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|الكرياتينين", flags=re.IGNORECASE)),
    ("eGFR (معدل الترشيح الكلوي)", re.compile(r"\beGFR(?:\s*[:=]?\s*\d+(?:\.\d+)?)?\b|معدل\s+الترشيح\s+الكلوي", flags=re.IGNORECASE)),
    ("Urea / BUN (اليوريا / البولينا)", re.compile(r"\b(?:Blood\s+Urea\s+Nitrogen|Urea|BUN)(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|اليوريا|البولينا", flags=re.IGNORECASE)),
    ("Uric Acid (حمض اليوريك / النقرس)", re.compile(r"\bUric\s+Acid(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|حمض\s+اليوريك", flags=re.IGNORECASE)),
    ("Fasting Blood Glucose (السكر الصائم)", re.compile(r"\bFasting\s+(?:Blood\s+)?Glucose(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/dL)?\b|السكر\s+الصائم", flags=re.IGNORECASE)),
    ("HbA1c (السكر التراكمي)", re.compile(r"\bHbA1c(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*%)?(?![A-Za-z0-9])|السكر\s+التراكمي", flags=re.IGNORECASE)),
    ("TSH (هرمون الغدة الدرقية)", re.compile(r"\bTSH(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*(?:mIU/L|uIU/mL)?)?\b|هرمون\s+الغدة\s+الدرقية", flags=re.IGNORECASE)),
    ("Free T3 / Free T4 (هرمونات الغدة الدرقية الحرة)", re.compile(r"\b(?:Free\s*T[34]|FT[34])(?:\s*[:=]?\s*\d+(?:\.\d+)?)?\b", flags=re.IGNORECASE)),
    ("Hemoglobin / Hb (الهيموجلوبين / الأنيميا)", re.compile(r"\bHemoglobin(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*g/dL)?\b|\bHb\s*[:=]?\s*\d+(?:\.\d+)?\s*g/dL|الهيموجلوبين", flags=re.IGNORECASE)),
    ("Platelets / PLT (الصفائح الدموية)", re.compile(r"\bPlatelets(?:\s*[:=]?\s*\d+(?:\.\d+)?)?\b|\bPLT\s*[:=]?\s*\d+|الصفائح\s+الدموية", flags=re.IGNORECASE)),
    ("Ferritin (مخزون الحديد)", re.compile(r"\bFerritin(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*ng/mL)?\b|مخزون\s+الحديد", flags=re.IGNORECASE)),
    ("Vitamin D (فيتامين د)", re.compile(r"\b(?:25-OH\s+)?Vitamin\s+D(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*ng/mL)?\b|فيتامين\s+د", flags=re.IGNORECASE)),
    ("Vitamin B12 (فيتامين ب12)", re.compile(r"\bVitamin\s+B12(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*pg/mL)?\b|فيتامين\s+ب12", flags=re.IGNORECASE)),
    ("CRP (بروتين سي التفاعلي)", re.compile(r"\b(?:hs-)?CRP(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mg/L)?\b|بروتين\s+سي\s+التفاعلي", flags=re.IGNORECASE)),
    ("ESR (سرعة الترسيب)", re.compile(r"\bESR(?:\s*[:=]?\s*\d+(?:\.\d+)?\s*mm/hr)?\b|سرعة\s+الترسيب", flags=re.IGNORECASE)),
    ("TI-RADS (تصنيف عقيدات الغدة الدرقية)", re.compile(r"\bTI-?RADS(?:\s*[1-5])?\b|\bTR[1-5]\b", flags=re.IGNORECASE)),
    ("PI-RADS (تصنيف رنين البروستاتا)", re.compile(r"\bPI-?RADS(?:\s*[1-5])?\b", flags=re.IGNORECASE)),
    ("MRI (أشعة الرنين المغناطيسي)", re.compile(r"\b(?:Pelvic\s+|Brain\s+|Prostate\s+|Breast\s+)?MRI\b|\bMagnetic\s+Resonance\s+Imaging\b|الرنين\s+المغناطيسي|رنين\s+مغناطيسي", flags=re.IGNORECASE)),
    ("Ultrasound / Sonar (سونار / موجات فوق صوتية)", re.compile(r"\b(?:Abdominal\s+|Pelvic\s+|Breast\s+|Thyroid\s+)?Ultrasound\b|\bSonar\b|السونار|سونار|موجات\s+فوق\s+صوتية", flags=re.IGNORECASE)),
    ("Doppler Ultrasound (أشعة دوبلر)", re.compile(r"\b(?:Color\s+)?Doppler(?:\s+Ultrasound)?\b|\bDuplex\b|دوبلر", flags=re.IGNORECASE)),
    ("CT Scan (أشعة مقطعية بالصبغة وبدون)", re.compile(r"\b(?:Contrast(?:-Enhanced)?\s+)?CT\s*(?:Scan|Chest|Abdomen|Pelvis)?\b|الأشعة\s+المقطعية|أشعة\s+مقطعية", flags=re.IGNORECASE)),
    ("X-Ray (أشعة عادية / سينية)", re.compile(r"\b(?:Chest\s+)?X-?Ray\b|\bCXR\b|أشعة\s+عادية|أشعة\s+سينية", flags=re.IGNORECASE)),
    ("DEXA Scan (قياس كثافة العظام / الهشاشة)", re.compile(r"\bDEXA(?:\s+Scan)?\b|\bDXA\b|كثافة\s+العظام", flags=re.IGNORECASE)),
    ("Echocardiogram / Echo (إيكو / موجات صوتية على القلب)", re.compile(r"\bEchocardiogram\b|\bLVEF\b|\bEcho\b|إيكو|ايكو", flags=re.IGNORECASE)),
    ("ECG / EKG (رسم قلب)", re.compile(r"\bECG\b|\bEKG\b|\bElectrocardiogram\b|رسم\s+قلب", flags=re.IGNORECASE)),
    ("Endoscopy (منظار المعدة أو القولون)", re.compile(r"\b(?:Upper\s+)?Endoscopy\b|\bGastroscopy\b|\bEGD\b|منظار\s+المعدة", flags=re.IGNORECASE)),
]


@lru_cache(maxsize=1)
def _load_glossary_map() -> dict[str, dict[str, Any]]:
    if not GLOSSARY_PATH.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing glossary at {GLOSSARY_PATH}")
    data = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
    return {str(item["term"]): item for item in data["terms"]}


@lru_cache(maxsize=1)
def _load_mart_navigation_tables() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    gov = pd.read_parquet(MART_DIR / "dim_governorate.parquet")
    centers = pd.read_parquet(MART_DIR / "fact_oncology_centers.parquet")
    spatial = pd.read_parquet(MART_DIR / "fact_spatial_access.parquet")
    return gov, centers, spatial


def _infer_topic_site(text: str, matched_terms: list[dict[str, Any]]) -> str:
    """Infer a high-level educational topic site strictly to guide KB retrieval (non-diagnostic)."""
    low = text.lower()
    term_names = " ".join(m["term"].lower() for m in matched_terms)
    combined = f"{low} {term_names}"

    site_scores: dict[str, int] = {
        "Breast": sum(1 for k in ("bi-rads", "mammog", "breast", "her2", "er ", "pr ", "ca 15-3", "idc", "dcis", "ثدي") if k in combined),
        "Liver / HCC": sum(1 for k in ("li-rads", "triphasic", "cirrhosis", "afp", "hcc", "portal vein") if k in combined),
        "Non-Hodgkin Lymphoma": sum(1 for k in ("lymphoma", "nhl", "dlbcl", "cd20", "suvmax", "pet-ct", "ليمفوما") if k in combined),
        "Bladder": sum(1 for k in ("bladder", "cystoscopy", "turbt", "urothelial", "detrusor", "mibc", "مثان") if k in combined),
        "Lung": sum(1 for k in ("lung", "pulmonary", "nsclc", "bronchoscopy", "egfr", "alk", "pd-l1", "chest ct", "رئه", "رئة") if k in combined),
        "Colorectal": sum(1 for k in ("colon", "colorectal", "sigmoid", "colonoscopy", "cea", "msi", "mmr", "قولون") if k in combined),
        "Ovarian": sum(1 for k in ("ovarian", "adnexa", "ca 125", "pelvic ultrasound", "مبيض") if k in combined),
    }
    best_site, best_score = max(site_scores.items(), key=lambda kv: kv[1])
    if best_score > 0:
        return best_site
    if any(k in combined for k in ("cholesterol", "ldl", "hdl", "triglycerides", "ast", "alt", "creatinine", "hba1c", "tsh", "ferritin", "كوليسترول", "كرياتينين")):
        return "General Medical Labs"
    if any(k in combined for k in ("mri", "ti-rads", "pi-rads", "dexa", "doppler", "ultrasound", "x-ray", "echo", "ecg", "رنين", "سونار")):
        return "Radiology & Imaging"
    return "General"


def extract_report_findings(redacted_text: str) -> dict[str, Any]:
    """Extract recognized clinical terms & matched snippets from PII-redacted text."""
    if not isinstance(redacted_text, str) or not redacted_text.strip():
        return {"report_topic_site": "General", "extracted_terms": []}

    glossary_map = _load_glossary_map()
    found_by_term: dict[str, dict[str, Any]] = {}

    # 1. Structured value-preserving clinical regex extraction
    for canonical_term, pat in _STRUCTURED_PATTERNS:
        m = pat.search(redacted_text)
        if m and canonical_term in glossary_map:
            g = glossary_map[canonical_term]
            found_by_term[canonical_term] = {
                "term": canonical_term,
                "matched_snippet": m.group(0).strip(),
                "category": str(g["category"]),
                "plain_en": str(g["plain_en"]),
                "plain_ar": str(g["plain_ar"]),
                "questions_for_doctor_en": list(g["questions_for_doctor_en"]),
                "questions_for_doctor_ar": list(g["questions_for_doctor_ar"]),
                "source_reference": str(g["source_reference"]),
            }

    # 2. Broad glossary term + alias sweep (exact word boundaries)
    for canonical_term, g in glossary_map.items():
        if canonical_term in found_by_term:
            continue
        candidates = [canonical_term, *[str(a) for a in g.get("aliases", [])]]
        for cand in candidates:
            c_clean = cand.strip()
            if len(c_clean) < 3:
                continue
            pat = re.compile(rf"(?<![A-Za-z0-9]){re.escape(c_clean)}(?![A-Za-z0-9])", flags=re.IGNORECASE)
            m = pat.search(redacted_text)
            if m:
                found_by_term[canonical_term] = {
                    "term": canonical_term,
                    "matched_snippet": m.group(0).strip(),
                    "category": str(g["category"]),
                    "plain_en": str(g["plain_en"]),
                    "plain_ar": str(g["plain_ar"]),
                    "questions_for_doctor_en": list(g["questions_for_doctor_en"]),
                    "questions_for_doctor_ar": list(g["questions_for_doctor_ar"]),
                    "source_reference": str(g["source_reference"]),
                }
                break

    extracted = list(found_by_term.values())
    topic_site = _infer_topic_site(redacted_text, extracted)
    return {
        "report_topic_site": topic_site,
        "extracted_terms": extracted,
    }


def lookup_verified_centers_for_governorate(governorate_query: str | None) -> list[dict[str, Any]]:
    """Bridge Release 1 verified oncology centers & GIS dominance into Release 2 patient navigation.

    - If the queried governorate has >= 1 local active center, returns all local centers.
    - If the queried governorate has 0 local centers (e.g., Suez, Matrouh, New Valley, Qalyubia),
      surfaces its Release 1 dominant nearest verified center from `fact_spatial_access.parquet`.
    """
    if not governorate_query or not str(governorate_query).strip():
        return []

    gov_df, centers_df, spatial_df = _load_mart_navigation_tables()

    # Resolve governorate string to canonical gov_pcode
    pcode: str | None = None
    try:
        pcode = map_governorate_to_pcode(governorate_query)
    except ValueError:
        q_low = str(governorate_query).strip().lower()
        match = gov_df.loc[
            (gov_df["gov_pcode"].astype(str).str.lower() == q_low)
            | (gov_df["governorate_en"].astype(str).str.lower() == q_low)
            | (gov_df["governorate_ar"].astype(str).str.strip() == str(governorate_query).strip())
        ]
        if len(match) == 1:
            pcode = str(match["gov_pcode"].iloc[0])

    if not pcode:
        return []

    gov_lookup = gov_df.set_index("gov_pcode")[["governorate_en", "governorate_ar"]].to_dict(orient="index")
    local = centers_df.loc[
        (centers_df["gov_pcode"] == pcode) & (centers_df["operational_status"] == "Active")
    ].copy()

    def _format_center(row: pd.Series, match_type: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        c_pcode = str(row["gov_pcode"])
        g_meta = gov_lookup.get(c_pcode, {"governorate_en": c_pcode, "governorate_ar": c_pcode})
        aff = str(row["affiliation"])
        scp = str(row["patient_scope"])
        item: dict[str, Any] = {
            "facility_id": str(row["facility_id"]),
            "name_en": str(row["name_en"]),
            "name_ar": str(row["name_ar"]),
            "affiliation_en": AFFILIATION_EN.get(aff, aff),
            "affiliation_ar": AFFILIATION_AR.get(aff, aff),
            "patient_scope_en": SCOPE_EN.get(scp, scp),
            "patient_scope_ar": SCOPE_AR.get(scp, scp),
            "governorate_en": str(g_meta["governorate_en"]),
            "governorate_ar": str(g_meta["governorate_ar"]),
            "source_url": str(row["source_url"]),
            "match_type": match_type,
        }
        if extra:
            item.update(extra)
        return item

    if len(local) > 0:
        # Show general adult centers first, then specialized centers
        local["_sort_scope"] = local["patient_scope"].apply(lambda s: 0 if s in ("All", "Adults") else 1)
        local = local.sort_values(["_sort_scope", "facility_id"])
        return [_format_center(r, "local_in_governorate") for _, r in local.iterrows()]

    # 0 local centers -> surface Release 1 dominant nearest verified center via fact_spatial_access
    sp_row = spatial_df.loc[spatial_df["gov_pcode"] == pcode]
    if len(sp_row) != 1:
        return []
    sp = sp_row.iloc[0]
    dom_id = str(sp["dominant_nearest_facility_id"])
    dom_center = centers_df.loc[centers_df["facility_id"] == dom_id]
    if len(dom_center) != 1:
        return []

    return [
        _format_center(
            dom_center.iloc[0],
            "nearest_cross_governorate",
            extra={
                "queried_governorate_en": str(gov_lookup[pcode]["governorate_en"]),
                "queried_governorate_ar": str(gov_lookup[pcode]["governorate_ar"]),
                "pop_weighted_mean_dist_km": round(float(sp["pop_weighted_mean_dist_km"]), 2),
                "dominant_facility_pop_share_pct": round(float(sp["dominant_facility_pop_share_pct"]), 1),
            },
        )
    ]
