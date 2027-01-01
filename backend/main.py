"""Wodouh (وضوح) Medical Clarity API — Stateless FastAPI Backend (Phase 1).

Launch locally from project root:
    uvicorn backend.main:app --reload --port 8000

Swagger UI available at: http://127.0.0.1:8000/docs

Zero-Retention Privacy Policy:
  - Never persists user text, medical reports, or symptom logs.
  - Never logs raw user text, PII, or GEMINI_API_KEY.
  - Every medical text passes `scrub_pii()` FIRST before any parsing, retrieval, or LLM call.
"""

from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env")
except Exception:
    pass

from backend.schemas import (  # noqa: E402
    AtlasSexFilter,
    AtlasSummaryResponse,
    CentersResponse,
    ChemoCheckRequest,
    ChemoCheckResponse,
    DetailLevel,
    ExplainDomain,
    ExplainFileResponse,
    ExplainRequest,
    ExplainResponse,
    GlossaryDomainFilter,
    GlossaryResponse,
    HealthResponse,
    LanguageCode,
)
from backend.services.chemo_safety import evaluate_chemo_entry  # noqa: E402
from backend.services.combined_risk import evaluate_combined_risk  # noqa: E402
from backend.services.data_service import (  # noqa: E402
    get_assistant_engine,
    get_atlas_summary,
    get_health_stats,
    is_gemini_available,
    query_centers,
    search_glossary,
)
from backend.services.file_extractor import (  # noqa: E402
    MAX_FILE_BYTES,
    extract_text_from_bytes,
)
from src.medical_ai.guardrails import (  # noqa: E402
    STATUS_CLINICAL_REFUSAL,
    STATUS_EMERGENCY,
    STATUS_INJECTION,
    STATUS_SAFE,
    classify_safety_intent,
)
from src.medical_ai.pii_scrubber import scrub_pii  # noqa: E402
from src.medical_ai.report_explainer import extract_report_findings  # noqa: E402

# Strict zero-retention logger (structured operational telemetry ONLY; never raw text, PII, or secrets)
logger = logging.getLogger("wodouh.api")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


def _is_rate_limit_enabled() -> bool:
    return os.getenv("DISABLE_RATE_LIMIT", "0").strip() != "1"


limiter = Limiter(key_func=get_remote_address, enabled=_is_rate_limit_enabled())

app = FastAPI(
    title="Wodouh (وضوح) Medical Clarity API",
    version="2.0.0",
    description=(
        "Stateless, privacy-first bilingual (AR/EN) medical report literacy, general lab/radiology clarity, "
        "oncology safety triage, and Egypt verified oncology center navigation API. "
        "Strictly non-clinical: zero diagnosis, staging confirmation, or drug prescriptions."
    ),
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

_raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
_allowed_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def _resolve_domain(requested_domain: str, extracted_terms: list[dict[str, Any]], report_topic_site: str | None) -> str:
    if requested_domain in {"general", "oncology"}:
        return requested_domain
    if report_topic_site in {"General Medical Labs", "Radiology & Imaging"}:
        return "general"
    if report_topic_site in {"Breast", "Liver / HCC", "Non-Hodgkin Lymphoma", "Bladder", "Lung", "Colorectal", "Ovarian"}:
        return "oncology"
    cats = {str(t.get("category", "")) for t in extracted_terms}
    general_cats = {
        "Lipid Profile",
        "Liver Function Panel",
        "Kidney Function & Electrolytes",
        "Blood Sugar & Thyroid",
        "CBC, Anemia & Vitamins",
        "Inflammatory Markers",
        "Radiology & Imaging",
    }
    if cats and cats.issubset(general_cats):
        return "general"
    return "oncology" if cats else "general"


def _adapt_response_for_detail_level(
    response_text: str,
    extracted_terms: list[dict[str, Any]],
    combined_guidance: list[dict[str, Any]],
    detail_level: str,
    language: str,
    generation_mode: str,
) -> str:
    """Adapt offline deterministic formatting cleanly for `simple` vs `detailed` level."""
    if generation_mode == "gemini_grounded" or detail_level == "simple":
        return response_text

    # In `detailed` offline mode, enrich with combined-pattern awareness bullets cleanly
    if not combined_guidance:
        return response_text

    extra: list[str] = ["", "### تفاصيل التوجيه التوعوي المشترك" if language == "ar" else "### Combined Pattern Context"]
    for g in combined_guidance[:3]:
        extra.append(f"- **{g['title']}**: {g['explanation']}")
    return response_text + "\n" + "\n".join(extra)


# ---------------------------------------------------------------------------
# 0. GET / (Friendly Service Root)
# ---------------------------------------------------------------------------


@app.get("/", tags=["System"])
def root() -> dict[str, str]:
    return {
        "service": "Wodouh (وضوح) Medical Clarity API",
        "status": "ok",
        "docs": "/docs",
        "health": "/api/v1/health",
    }


# ---------------------------------------------------------------------------
# 1. GET /api/v1/health
# ---------------------------------------------------------------------------


@app.get("/api/v1/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
    return HealthResponse(**get_health_stats())


# ---------------------------------------------------------------------------
# 2. POST /api/v1/explain
# ---------------------------------------------------------------------------


def _run_explain_pipeline(
    raw_text: str,
    *,
    domain: ExplainDomain,
    language: LanguageCode,
    detail_level: DetailLevel,
    governorate: str | None,
    use_llm: bool,
    force_document_mode: bool = False,
) -> dict[str, Any]:
    """Shared privacy-first explanation pipeline used by both `/explain` and `/explain-file`.

    Pipeline order:
      1. `scrub_pii()` FIRST (zero raw PII reaches guardrails, parser, retriever, or Gemini).
      2. `classify_safety_intent()` -> hard safety responses NEVER call LLM.
      3. `OncologyAssistantEngine` -> grounded explanation + citations.
      4. `evaluate_combined_risk()` -> bilingual combined guidance + clinic-ready Doctor Visit Summary.
      5. Release 1 verified center navigation (if `governorate` provided).
    """
    # Step 1: Mandatory Privacy Gate FIRST
    pii_preview = scrub_pii(raw_text)
    redacted_text = pii_preview["redacted_text"]

    # Step 2: Determine report-document mode vs conversational question
    is_document_like = (
        force_document_mode
        or "SYNTHETIC_DEMO_ONLY" in redacted_text
        or redacted_text.count("\n") >= 3
        or len(redacted_text) >= 260
    )
    conv_safety = classify_safety_intent(redacted_text, is_report=is_document_like)
    parsed_preview = extract_report_findings(redacted_text)

    engine = get_assistant_engine()
    if conv_safety["safety_status"] in {STATUS_INJECTION, STATUS_EMERGENCY, STATUS_CLINICAL_REFUSAL}:
        res = engine.answer_question(
            raw_text,
            language=language,
            governorate=governorate,
            use_llm=False,  # Hard safety responses NEVER call LLM
        )
    elif is_document_like or (len(parsed_preview["extracted_terms"]) >= 2 and "?" not in redacted_text and "؟" not in redacted_text):
        res = engine.explain_report(
            raw_text,
            language=language,
            governorate=governorate,
            use_llm=use_llm,
        )
    else:
        res = engine.answer_question(
            raw_text,
            language=language,
            governorate=governorate,
            use_llm=use_llm,
        )

    # Step 3: Combined-risk guidance & 1-click clinic-ready Doctor Visit Summary (only for SAFE_EDUCATIONAL)
    if res["safety_status"] == STATUS_SAFE:
        combined_guidance, visit_summary = evaluate_combined_risk(
            res["redacted_input"],
            res.get("extracted_terms", []),
            language=language,
            disclaimer=res["disclaimer"],
        )
    else:
        combined_guidance = []
        visit_summary = {
            "title": "ملخص جاهز لزيارة الطبيب — منصة وضوح" if language == "ar" else "Clinic-Ready Doctor Visit Summary — Wodouh",
            "key_findings": [],
            "recommended_specialties": (
                ["وحدة الأورام / قسم الطوارئ" if res["safety_status"] == STATUS_EMERGENCY else "الطبيب المختص"]
                if language == "ar"
                else ["Oncology Unit / Emergency Department" if res["safety_status"] == STATUS_EMERGENCY else "Licensed Physician"]
            ),
            "questions_for_doctor": res.get("questions_for_doctor", [])[:5],
            "disclaimer": res["disclaimer"],
        }

    # Merge tailored doctor questions cleanly (without duplicates)
    merged_questions: list[str] = list(res.get("questions_for_doctor", []))
    for q in visit_summary.get("questions_for_doctor", []):
        if q not in merged_questions:
            merged_questions.append(q)
    merged_questions = merged_questions[:6]
    visit_summary["questions_for_doctor"] = merged_questions

    # Step 4: Resolve Release 1 verified centers with direct Google Maps links when governorate is provided
    centers_list: list[dict[str, Any]] = []
    nearest_center: dict[str, Any] | None = None
    if governorate and governorate.strip():
        c_res = query_centers(governorate=governorate)
        if c_res["centers"]:
            centers_list = c_res["centers"]
            nearest_center = centers_list[0]
        elif c_res["nearest_fallback_center"]:
            nearest_center = c_res["nearest_fallback_center"]
            centers_list = [nearest_center]

    # Step 5: Safe fallback reason transparency (never exposes secrets)
    fallback_reason: str | None = None
    if res["generation_mode"] == "offline_grounded":
        if not use_llm:
            fallback_reason = "offline_mode_requested"
        elif res["safety_status"] != STATUS_SAFE:
            fallback_reason = "deterministic_safety_guardrail"
        elif not is_gemini_available():
            fallback_reason = "gemini_api_key_not_configured"
        else:
            fallback_reason = "gemini_unavailable_or_safety_fallback"

    domain_resolved = _resolve_domain(
        domain,
        res.get("extracted_terms", []),
        res.get("report_topic_site"),
    )
    adapted_text = _adapt_response_for_detail_level(
        res["response_text"],
        res.get("extracted_terms", []),
        combined_guidance,
        detail_level,
        language,
        res["generation_mode"],
    )

    return {
        "safety_status": res["safety_status"],
        "language": language,
        "domain_resolved": domain_resolved,
        "detail_level": detail_level,
        "generation_mode": res["generation_mode"],
        "fallback_reason": fallback_reason,
        "pii_redacted_count": int(res["pii_redacted_count"]),
        "redaction_summary": res["redaction_summary"],
        "redacted_input": res["redacted_input"],
        "extracted_terms": res.get("extracted_terms", []),
        "response_text": adapted_text,
        "combined_guidance": combined_guidance,
        "questions_for_doctor": merged_questions,
        "doctor_visit_summary": visit_summary,
        "citations": res.get("citations", []),
        "nearest_center": nearest_center,
        "nearest_verified_centers": centers_list,
        "disclaimer": res["disclaimer"],
    }


@app.post("/api/v1/explain", response_model=ExplainResponse, tags=["Medical Clarity"])
@limiter.limit("15/hour")
def explain_medical_text(request: Request, payload: ExplainRequest) -> ExplainResponse:
    t0 = time.perf_counter()
    out = _run_explain_pipeline(
        payload.text,
        domain=payload.domain,
        language=payload.language,
        detail_level=payload.detail_level,
        governorate=payload.governorate,
        use_llm=payload.use_llm,
        force_document_mode=False,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    logger.info(
        "endpoint=/api/v1/explain status=%s mode=%s lang=%s domain=%s pii_redacted=%d latency_ms=%.1f",
        out["safety_status"],
        out["generation_mode"],
        payload.language,
        out["domain_resolved"],
        out["pii_redacted_count"],
        elapsed_ms,
    )
    return ExplainResponse(**out)


# ---------------------------------------------------------------------------
# 2b. POST /api/v1/explain-file (Zero-Retention In-Memory PDF & Image Extractor)
# ---------------------------------------------------------------------------


@app.post("/api/v1/explain-file", response_model=ExplainFileResponse, tags=["Medical Clarity"])
@limiter.limit("5/hour")
async def explain_medical_file(
    request: Request,
    file: UploadFile = File(...),
    domain: ExplainDomain = Form(default="auto"),
    language: LanguageCode = Form(default="ar"),
    detail_level: DetailLevel = Form(default="simple"),
    governorate: str | None = Form(default=None),
    use_llm: bool = Form(default=True),
) -> ExplainFileResponse:
    t0 = time.perf_counter()
    chunks: list[bytes] = []
    total_read = 0
    file_bytes: bytes | None = None
    extracted_text: str | None = None

    try:
        # Read strictly in RAM in bounded chunks, aborting immediately if > 5 MB
        while True:
            chunk = await file.read(262_144)
            if not chunk:
                break
            total_read += len(chunk)
            if total_read > MAX_FILE_BYTES:
                msg = (
                    "حجم الملف يتجاوز الحد الأقصى المسموح به (5 ميجابايت)."
                    if language == "ar"
                    else "File size exceeds the maximum allowed limit of 5 MB."
                )
                raise HTTPException(status_code=413, detail=msg)
            chunks.append(chunk)

        file_bytes = b"".join(chunks)
        chunks.clear()

        # Local in-memory text extraction ONLY (NEVER sends raw PDF/image to external vision APIs)
        ext = extract_text_from_bytes(file_bytes, language=language)
        extracted_text = ext["extracted_text"]

        # Pass immediately into privacy-first pipeline (`scrub_pii()` runs FIRST; raw text never returned)
        out = _run_explain_pipeline(
            extracted_text,
            domain=domain,
            language=language,
            detail_level=detail_level,
            governorate=governorate,
            use_llm=use_llm,
            force_document_mode=True,
        )
        file_meta = {
            "source_type": ext["source_type"],
            "pages_processed": ext["pages_processed"],
            "extracted_char_count": ext["extracted_char_count"],
            "extraction_ms": ext["extraction_ms"],
        }

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        logger.info(
            "endpoint=/api/v1/explain-file source_type=%s pages=%d status=%s mode=%s lang=%s pii_redacted=%d latency_ms=%.1f",
            file_meta["source_type"],
            file_meta["pages_processed"],
            out["safety_status"],
            out["generation_mode"],
            language,
            out["pii_redacted_count"],
            elapsed_ms,
        )
        return ExplainFileResponse(**out, file_extraction=file_meta)
    finally:
        chunks.clear()
        file_bytes = None
        extracted_text = None
        await file.close()


# ---------------------------------------------------------------------------
# 3. POST /api/v1/tracker/check-entry
# ---------------------------------------------------------------------------


@app.post("/api/v1/tracker/check-entry", response_model=ChemoCheckResponse, tags=["Chemo Safety Tracker"])
@limiter.limit("30/hour")
def check_chemo_tracker_entry(request: Request, payload: ChemoCheckRequest) -> ChemoCheckResponse:
    t0 = time.perf_counter()
    if isinstance(payload.symptoms, dict):
        sym_input: list[dict[str, str]] | dict[str, str] = payload.symptoms
    else:
        sym_input = [{"name": s.name, "severity": s.severity} for s in payload.symptoms]

    result = evaluate_chemo_entry(
        cycle_number=payload.cycle_number,
        days_since_session=payload.days_since_session,
        temperature_c=payload.temperature_c,
        symptoms=sym_input,
        notes=payload.notes,
        language=payload.language,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    logger.info(
        "endpoint=/api/v1/tracker/check-entry triage=%s lang=%s pii_redacted=%d latency_ms=%.1f",
        result["triage_level"],
        payload.language,
        result["pii_redacted_count"],
        elapsed_ms,
    )
    return ChemoCheckResponse(**result)


# ---------------------------------------------------------------------------
# 4. GET /api/v1/glossary
# ---------------------------------------------------------------------------


@app.get("/api/v1/glossary", response_model=GlossaryResponse, tags=["Knowledge Base"])
@limiter.limit("60/minute")
def get_glossary(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    domain: GlossaryDomainFilter = Query(default="all"),
    category: str | None = Query(default=None, max_length=80),
    language: LanguageCode = Query(default="ar"),
) -> GlossaryResponse:
    return GlossaryResponse(**search_glossary(q=q, domain=domain, category=category, language=language))


# ---------------------------------------------------------------------------
# 5. GET /api/v1/centers
# ---------------------------------------------------------------------------


@app.get("/api/v1/centers", response_model=CentersResponse, tags=["Egypt Oncology Navigation"])
@limiter.limit("60/minute")
def get_verified_centers(
    request: Request,
    governorate: str | None = Query(default=None, max_length=80),
    facility_type: str | None = Query(default=None, max_length=80),
) -> CentersResponse:
    return CentersResponse(**query_centers(governorate=governorate, facility_type=facility_type))


# ---------------------------------------------------------------------------
# 6. GET /api/v1/atlas/summary
# ---------------------------------------------------------------------------


@app.get("/api/v1/atlas/summary", response_model=AtlasSummaryResponse, tags=["Egypt Cancer Atlas"])
@limiter.limit("60/minute")
def get_atlas_dashboard_summary(
    request: Request,
    sex: AtlasSexFilter = Query(default="all"),
) -> AtlasSummaryResponse:
    return AtlasSummaryResponse(**get_atlas_summary(sex=sex))
