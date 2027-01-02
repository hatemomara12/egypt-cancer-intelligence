"""Strict Pydantic v2 request and response schemas for the Wodouh (وضوح) Medical Clarity API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

LanguageCode = Literal["ar", "en"]
ExplainDomain = Literal["auto", "general", "oncology"]
DetailLevel = Literal["simple", "detailed"]
SeverityLevel = Literal["mild", "moderate", "severe"]
AtlasSexFilter = Literal["all", "male", "female"]
GlossaryDomainFilter = Literal["general", "oncology", "all"]


# ---------------------------------------------------------------------------
# 1. Health Endpoint
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "Wodouh (وضوح) Medical Clarity API"
    version: str = "2.0.0"
    gemini_available: bool
    kb_terms_count: int
    kb_chunks_count: int
    centers_count: int


# ---------------------------------------------------------------------------
# 2. Explain Report / Lab / Question Endpoint
# ---------------------------------------------------------------------------


class ExplainRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=12000, description="De-identified report excerpt or medical literacy question.")
    domain: ExplainDomain = Field(default="auto", description="auto | general | oncology")
    language: LanguageCode = Field(default="ar", description="ar | en (default: ar)")
    detail_level: DetailLevel = Field(default="simple", description="simple | detailed")
    governorate: str | None = Field(default=None, max_length=80, description="Optional Egyptian governorate for verified center lookup.")
    use_llm: bool = Field(default=True, description="Use grounded Gemini phrasing when GEMINI_API_KEY is available.")


class ExtractedTermItem(BaseModel):
    term: str
    matched_snippet: str
    category: str
    plain_explanation: str
    source_reference: str


class CitationItem(BaseModel):
    chunk_id: str
    source_org: str
    source_title: str
    source_url: str


class CombinedGuidanceItem(BaseModel):
    pattern_id: str
    title: str
    risk_focus: str
    explanation: str
    lifestyle_habits: list[str]
    recommended_specialties: list[str]
    questions_for_doctor: list[str]
    evidence_basis: str


class DoctorVisitSummary(BaseModel):
    title: str
    key_findings: list[str]
    recommended_specialties: list[str]
    questions_for_doctor: list[str]
    disclaimer: str


class CenterSummaryItem(BaseModel):
    facility_id: str
    name_en: str
    name_ar: str
    affiliation_en: str
    affiliation_ar: str
    patient_scope_en: str
    patient_scope_ar: str
    governorate_en: str
    governorate_ar: str
    latitude: float | None = None
    longitude: float | None = None
    google_maps_url: str
    source_url: str
    match_type: Literal["local_in_governorate", "nearest_cross_governorate"]
    pop_weighted_mean_dist_km: float | None = None
    dominant_facility_pop_share_pct: float | None = None


class StageTimingsMs(BaseModel):
    ocr_ms: float = 0.0
    scrub_ms: float = 0.0
    llm_ms: float = 0.0
    total_ms: float = 0.0


class ExplainResponse(BaseModel):
    safety_status: str
    language: LanguageCode
    domain_resolved: str
    detail_level: DetailLevel
    generation_mode: Literal["offline_grounded", "gemini_grounded"]
    fallback_reason: str | None = None
    pii_redacted_count: int
    redaction_summary: dict[str, int]
    redacted_input: str
    extracted_terms: list[ExtractedTermItem]
    response_text: str
    combined_guidance: list[CombinedGuidanceItem]
    questions_for_doctor: list[str]
    doctor_visit_summary: DoctorVisitSummary
    citations: list[CitationItem]
    nearest_center: CenterSummaryItem | None = None
    nearest_verified_centers: list[CenterSummaryItem] = Field(default_factory=list)
    disclaimer: str
    timings_ms: StageTimingsMs | None = None


class FileExtractionMeta(BaseModel):
    source_type: Literal["pdf_text", "pdf_scanned_ocr", "image_ocr"]
    pages_processed: int
    extracted_char_count: int
    extraction_ms: float


class ExplainFileResponse(ExplainResponse):
    file_extraction: FileExtractionMeta


class ComparedBiomarkerItem(BaseModel):
    term: str
    category: str
    unit: str
    older_value: float
    newer_value: float
    delta: float
    percent_change: float
    older_status: Literal["low", "normal", "high"]
    newer_status: Literal["low", "normal", "high"]
    trend: Literal["improved", "worsened", "stable", "changed"]
    reference_range: str
    plain_note: str


class CompareResponse(BaseModel):
    safety_status: str
    language: LanguageCode
    generation_mode: Literal["offline_grounded", "gemini_grounded"]
    pii_redacted_count: int
    redaction_summary: dict[str, int]
    matched_count: int
    comparisons: list[ComparedBiomarkerItem]
    summary_text: str
    questions_for_doctor: list[str]
    disclaimer: str
    timings_ms: StageTimingsMs | None = None


# ---------------------------------------------------------------------------
# 3. Stateless Chemotherapy Symptom Tracker Check Endpoint
# ---------------------------------------------------------------------------


class SymptomInputItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    severity: SeverityLevel = Field(default="mild")


class ChemoCheckRequest(BaseModel):
    cycle_number: int = Field(default=1, ge=1, le=99)
    days_since_session: int = Field(default=1, ge=0, le=365)
    temperature_c: float | None = Field(default=None, ge=34.0, le=43.5)
    symptoms: list[SymptomInputItem] | dict[str, SeverityLevel] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=2000)
    language: LanguageCode = Field(default="ar")


class EmergencyContacts(BaseModel):
    egypt_ambulance: str = "123"
    egypt_moh_hotline: str = "105"


class ChemoCheckResponse(BaseModel):
    triage_level: Literal["EMERGENCY_RED_FLAG", "CONTACT_ONCOLOGIST_SOON", "ROUTINE_LOG"]
    language: LanguageCode
    triggered_rules: list[str]
    headline: str
    guidance: list[str]
    questions_for_next_visit: list[str]
    emergency_contacts: EmergencyContacts | None = None
    pii_redacted_count: int
    redacted_notes: str | None = None
    disclaimer: str


# ---------------------------------------------------------------------------
# 4. Bilingual Glossary Endpoint
# ---------------------------------------------------------------------------


class GlossaryEntry(BaseModel):
    term: str
    aliases: list[str]
    category: str
    domain: Literal["general", "oncology"]
    plain_en: str
    plain_ar: str
    questions_for_doctor_en: list[str]
    questions_for_doctor_ar: list[str]
    source_reference: str


class GlossaryResponse(BaseModel):
    total_count: int
    returned_count: int
    categories: list[str]
    items: list[GlossaryEntry]


# ---------------------------------------------------------------------------
# 5. Verified Oncology Centers Directory Endpoint
# ---------------------------------------------------------------------------


class CentersResponse(BaseModel):
    total_active_centers: int
    matched_count: int
    governorate_filter: str | None = None
    facility_type_filter: str | None = None
    centers: list[CenterSummaryItem]
    nearest_fallback_center: CenterSummaryItem | None = None
    note: str | None = None


# ---------------------------------------------------------------------------
# 6. Atlas & Safety Benchmark Summary Endpoint
# ---------------------------------------------------------------------------


class AtlasSummaryResponse(BaseModel):
    sex_filter: AtlasSexFilter
    headline_kpis: dict[str, Any]
    top_cancers: list[dict[str, Any]]
    spatial_access_summary: dict[str, Any]
    governorate_accessibility: list[dict[str, Any]]
    safety_benchmark: dict[str, Any]
    methodology_disclaimer: str
