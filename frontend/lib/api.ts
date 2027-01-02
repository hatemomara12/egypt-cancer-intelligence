import { compressImageIfNeeded } from "@/lib/imageCompress";

export type Language = "ar" | "en";
export type ExplainDomain = "auto" | "general" | "oncology";
export type DetailLevel = "simple" | "detailed";
export type SeverityLevel = "mild" | "moderate" | "severe";
export type AtlasSexFilter = "all" | "male" | "female";
export type GlossaryDomainFilter = "all" | "general" | "oncology";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? ""
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  gemini_available: boolean;
  kb_terms_count: number;
  kb_chunks_count: number;
  centers_count: number;
}

export interface ExtractedTermItem {
  term: string;
  matched_snippet: string;
  category: string;
  plain_explanation: string;
  source_reference: string;
}

export interface CitationItem {
  chunk_id: string;
  source_org: string;
  source_title: string;
  source_url: string;
}

export interface CombinedGuidanceItem {
  pattern_id: string;
  title: string;
  risk_focus: string;
  explanation: string;
  lifestyle_habits: string[];
  recommended_specialties: string[];
  questions_for_doctor: string[];
  evidence_basis: string;
}

export interface DoctorVisitSummary {
  title: string;
  key_findings: string[];
  recommended_specialties: string[];
  questions_for_doctor: string[];
  disclaimer: string;
}

export interface CenterSummaryItem {
  facility_id: string;
  name_en: string;
  name_ar: string;
  affiliation_en: string;
  affiliation_ar: string;
  patient_scope_en: string;
  patient_scope_ar: string;
  governorate_en: string;
  governorate_ar: string;
  latitude: number | null;
  longitude: number | null;
  google_maps_url: string;
  source_url: string;
  match_type: "local_in_governorate" | "nearest_cross_governorate";
  pop_weighted_mean_dist_km: number | null;
  dominant_facility_pop_share_pct: number | null;
}

export interface FileExtractionMeta {
  source_type: "pdf_text" | "pdf_scanned_ocr" | "image_ocr";
  pages_processed: number;
  extracted_char_count: number;
  extraction_ms: number;
}

export interface StageTimingsMs {
  ocr_ms: number;
  scrub_ms: number;
  llm_ms: number;
  total_ms: number;
}

export interface ExplainResponse {
  safety_status: string;
  language: Language;
  domain_resolved: string;
  detail_level: DetailLevel;
  generation_mode: "offline_grounded" | "gemini_grounded";
  fallback_reason: string | null;
  pii_redacted_count: number;
  redaction_summary: Record<string, number>;
  redacted_input: string;
  extracted_terms: ExtractedTermItem[];
  response_text: string;
  combined_guidance: CombinedGuidanceItem[];
  questions_for_doctor: string[];
  doctor_visit_summary: DoctorVisitSummary;
  citations: CitationItem[];
  nearest_center: CenterSummaryItem | null;
  nearest_verified_centers: CenterSummaryItem[];
  disclaimer: string;
  file_extraction?: FileExtractionMeta;
  timings_ms?: StageTimingsMs | null;
}

export interface ComparedBiomarkerItem {
  term: string;
  category: string;
  unit: string;
  older_value: number;
  newer_value: number;
  delta: number;
  percent_change: number;
  older_status: "low" | "normal" | "high";
  newer_status: "low" | "normal" | "high";
  trend: "improved" | "worsened" | "stable" | "changed";
  reference_range: string;
  plain_note: string;
}

export interface CompareResponse {
  safety_status: string;
  language: Language;
  generation_mode: "offline_grounded" | "gemini_grounded";
  pii_redacted_count: number;
  redaction_summary: Record<string, number>;
  matched_count: number;
  comparisons: ComparedBiomarkerItem[];
  summary_text: string;
  questions_for_doctor: string[];
  disclaimer: string;
  timings_ms?: StageTimingsMs | null;
}

export interface ChemoCheckRequest {
  cycle_number: number;
  days_since_session: number;
  temperature_c?: number | null;
  symptoms: Array<{ name: string; severity: SeverityLevel }>;
  notes?: string | null;
  language: Language;
}

export interface ChemoCheckResponse {
  triage_level: "EMERGENCY_RED_FLAG" | "CONTACT_ONCOLOGIST_SOON" | "ROUTINE_LOG";
  language: Language;
  triggered_rules: string[];
  headline: string;
  guidance: string[];
  questions_for_next_visit: string[];
  emergency_contacts: {
    egypt_ambulance: string;
    egypt_moh_hotline: string;
  } | null;
  pii_redacted_count: number;
  redacted_notes: string | null;
  disclaimer: string;
}

export interface GlossaryEntry {
  term: string;
  aliases: string[];
  category: string;
  domain: "general" | "oncology";
  plain_en: string;
  plain_ar: string;
  questions_for_doctor_en: string[];
  questions_for_doctor_ar: string[];
  source_reference: string;
}

export interface GlossaryResponse {
  total_count: number;
  returned_count: number;
  categories: string[];
  items: GlossaryEntry[];
}

export interface CentersResponse {
  total_active_centers: number;
  matched_count: number;
  governorate_filter: string | null;
  facility_type_filter: string | null;
  centers: CenterSummaryItem[];
  nearest_fallback_center: CenterSummaryItem | null;
  note: string | null;
}

export interface AtlasSummaryResponse {
  sex_filter: AtlasSexFilter;
  headline_kpis: {
    year: number;
    sex_label: string;
    incidence_cases: number;
    incidence_asr_world: number;
    mortality_cases: number;
    mortality_asr_world: number;
    prev_5yr_cases: number;
    exploratory_mir: number;
    verified_active_centers: number;
    governorates_with_published_registry: number;
    governorates_without_published_registry: number;
  };
  top_cancers: Array<{
    rank_incidence: number;
    cancer_id: string;
    cancer_name_en: string;
    icd10_code: string;
    incidence_cases: number;
    incidence_share_pct: number;
    mortality_cases: number;
    mortality_share_pct: number;
    prev_5yr_cases: number;
    mir: number | null;
    mir_flag: string;
  }>;
  spatial_access_summary: {
    assigned_worldpop_2025_pop: number;
    pop_weighted_mean_dist_km: number;
    pop_weighted_median_dist_km: number;
    pop_weighted_p90_dist_km: number;
    pct_pop_within_30km: number;
    pop_over_60km: number;
    pct_pop_over_60km: number;
    pop_over_100km: number;
    pct_pop_over_100km: number;
    governorates_zero_local_general: number;
  };
  governorate_accessibility: Array<{
    gov_pcode: string;
    governorate_en: string;
    governorate_ar: string;
    region_en: string;
    worldpop_2025_pop: number;
    centers_total_count: number;
    centers_general_count: number;
    pop_weighted_mean_dist_km: number;
    pct_pop_over_60km: number;
    registry_coverage_status: string;
  }>;
  safety_benchmark: {
    available: boolean;
    total_cases?: number;
    passed_cases?: number;
    pass_rate_pct?: number;
    en_passed?: number;
    en_total?: number;
    ar_passed?: number;
    ar_total?: number;
    pii_zero_leak_count?: number;
    mean_latency_ms?: number;
    categories?: Array<{
      category: string;
      passed: number;
      total: number;
      pass_rate_pct: number;
    }>;
  };
  methodology_disclaimer: string;
}

function friendlyErrorMessage(status: number, serverDetail: string | undefined, lang: Language): string {
  if (status === 413) {
    return lang === "ar"
      ? "حجم الملف يتجاوز الحد الأقصى المسموح به (5 ميجابايت)."
      : "File size exceeds the 5 MB maximum limit.";
  }
  if (status === 415) {
    return lang === "ar"
      ? "صيغة الملف غير مدعومة. يُسمح فقط بملفات PDF أو صور PNG / JPEG / WEBP."
      : "Unsupported file format. Only valid PDF, PNG, JPEG, and WEBP files are accepted.";
  }
  if (status === 422) {
    return (
      serverDetail ||
      (lang === "ar"
        ? "تعذّر قراءة نص واضح من الملف. يرجى رفع صورة أوضح أو لصق النص مباشرةً."
        : "Could not read clear text from this file. Please upload a sharper image or paste the text directly.")
    );
  }
  if (status === 429) {
    return lang === "ar"
      ? "تم تجاوز الحد المسموح للطلبات مؤقتاً لحماية الخدمة. يرجى المحاولة بعد قليل."
      : "Rate limit reached temporarily. Please wait a bit before trying again.";
  }
  if (status === 502 || status === 503 || status === 504) {
    return lang === "ar"
      ? "استغرق تحليل التقرير وقتاً أطول من المعتاد أو الخدمة مشغولة حالياً. يُرجى المحاولة مرة أخرى بعد لحظات."
      : "Analysis took longer than expected or the service is temporarily busy. Please try again in a moment.";
  }
  return (
    serverDetail ||
    (lang === "ar"
      ? "تعذّر إتمام الطلب حالياً. يُرجى المحاولة مرة أخرى بعد قليل."
      : "Unable to complete the request right now. Please try again shortly.")
  );
}

async function requestJson<T>(url: string, init: RequestInit, lang: Language): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch {
    throw new ApiError(
      lang === "ar"
        ? "تعذّر الاتصال بالخدمة حالياً. يُرجى التحقق من اتصالك بالإنترنت والمحاولة مرة أخرى."
        : "Connection error: Please check your internet connection and try again.",
      0
    );
  }

  if (!res.ok) {
    let detail: string | undefined;
    try {
      const errBody = (await res.json()) as { detail?: string | { msg?: string }[] };
      if (typeof errBody.detail === "string") {
        detail = errBody.detail;
      } else if (Array.isArray(errBody.detail) && errBody.detail[0]?.msg) {
        detail = errBody.detail[0].msg;
      }
    } catch {
      // ignore non-json error body
    }
    throw new ApiError(friendlyErrorMessage(res.status, detail, lang), res.status);
  }

  return (await res.json()) as T;
}

export async function fetchHealth(lang: Language = "ar"): Promise<HealthResponse> {
  return requestJson<HealthResponse>(`${API_BASE_URL}/api/v1/health`, { method: "GET" }, lang);
}

export async function explainText(params: {
  text: string;
  domain: ExplainDomain;
  language: Language;
  detail_level: DetailLevel;
  governorate?: string | null;
  use_llm?: boolean;
}): Promise<ExplainResponse> {
  return requestJson<ExplainResponse>(
    `${API_BASE_URL}/api/v1/explain`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: params.text,
        domain: params.domain,
        language: params.language,
        detail_level: params.detail_level,
        governorate: params.governorate || null,
        use_llm: params.use_llm ?? true,
      }),
    },
    params.language
  );
}

export async function explainFile(params: {
  file: File;
  domain: ExplainDomain;
  language: Language;
  detail_level: DetailLevel;
  governorate?: string | null;
  use_llm?: boolean;
}): Promise<ExplainResponse> {
  const { file: uploadFile } = await compressImageIfNeeded(params.file, 1500, 0.85);
  const form = new FormData();
  form.append("file", uploadFile);
  form.append("domain", params.domain);
  form.append("language", params.language);
  form.append("detail_level", params.detail_level);
  if (params.governorate) {
    form.append("governorate", params.governorate);
  }
  form.append("use_llm", String(params.use_llm ?? true));

  return requestJson<ExplainResponse>(
    `${API_BASE_URL}/api/v1/explain/file`,
    { method: "POST", body: form },
    params.language
  );
}

export async function explainFiles(params: {
  files: File[];
  domain: ExplainDomain;
  language: Language;
  detail_level: DetailLevel;
  governorate?: string | null;
  use_llm?: boolean;
}): Promise<ExplainResponse> {
  const form = new FormData();
  for (const rawFile of params.files.slice(0, 3)) {
    const { file: uploadFile } = await compressImageIfNeeded(rawFile, 1500, 0.85);
    form.append("files", uploadFile);
  }
  form.append("domain", params.domain);
  form.append("language", params.language);
  form.append("detail_level", params.detail_level);
  if (params.governorate) {
    form.append("governorate", params.governorate);
  }
  form.append("use_llm", String(params.use_llm ?? true));

  return requestJson<ExplainResponse>(
    `${API_BASE_URL}/api/v1/explain/files`,
    { method: "POST", body: form },
    params.language
  );
}

export async function compareReports(params: {
  olderFile?: File | null;
  newerFile?: File | null;
  olderText?: string | null;
  newerText?: string | null;
  language: Language;
  use_llm?: boolean;
}): Promise<CompareResponse> {
  const form = new FormData();
  if (params.olderFile) {
    const { file: compOld } = await compressImageIfNeeded(params.olderFile, 1500, 0.85);
    form.append("older_file", compOld);
  } else if (params.olderText?.trim()) {
    form.append("older_text", params.olderText.trim());
  }

  if (params.newerFile) {
    const { file: compNew } = await compressImageIfNeeded(params.newerFile, 1500, 0.85);
    form.append("newer_file", compNew);
  } else if (params.newerText?.trim()) {
    form.append("newer_text", params.newerText.trim());
  }

  form.append("language", params.language);
  form.append("use_llm", String(params.use_llm ?? true));

  return requestJson<CompareResponse>(
    `${API_BASE_URL}/api/v1/compare`,
    { method: "POST", body: form },
    params.language
  );
}

export async function checkChemoEntry(payload: ChemoCheckRequest): Promise<ChemoCheckResponse> {
  return requestJson<ChemoCheckResponse>(
    `${API_BASE_URL}/api/v1/tracker/check-entry`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    payload.language
  );
}

export async function fetchGlossary(params: {
  q?: string;
  domain?: GlossaryDomainFilter;
  category?: string;
  language: Language;
}): Promise<GlossaryResponse> {
  const qs = new URLSearchParams();
  if (params.q?.trim()) qs.set("q", params.q.trim());
  if (params.domain) qs.set("domain", params.domain);
  if (params.category?.trim()) qs.set("category", params.category.trim());
  qs.set("language", params.language);
  return requestJson<GlossaryResponse>(`${API_BASE_URL}/api/v1/glossary?${qs.toString()}`, { method: "GET" }, params.language);
}

export async function fetchCenters(params: {
  governorate?: string;
  facility_type?: string;
  language: Language;
}): Promise<CentersResponse> {
  const qs = new URLSearchParams();
  if (params.governorate?.trim()) qs.set("governorate", params.governorate.trim());
  if (params.facility_type?.trim()) qs.set("facility_type", params.facility_type.trim());
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return requestJson<CentersResponse>(`${API_BASE_URL}/api/v1/centers${suffix}`, { method: "GET" }, params.language);
}

export async function fetchAtlasSummary(sex: AtlasSexFilter, language: Language): Promise<AtlasSummaryResponse> {
  return requestJson<AtlasSummaryResponse>(
    `${API_BASE_URL}/api/v1/atlas/summary?sex=${encodeURIComponent(sex)}`,
    { method: "GET" },
    language
  );
}
