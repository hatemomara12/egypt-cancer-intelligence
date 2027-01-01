"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  ShieldAlert,
  Lock,
  Sparkles,
  BookOpen,
  HeartPulse,
  MessageSquareText,
  MapPin,
  Copy,
  Check,
  FileText,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  PhoneCall,
} from "lucide-react";
import type { ExplainResponse, Language } from "@/lib/api";
import { DoctorSummaryModal } from "@/components/DoctorSummaryModal";

interface Props {
  result: ExplainResponse;
  lang: Language;
}

function renderCleanParagraphs(text: string) {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line, idx) => {
      if (line.startsWith("###")) {
        return (
          <h4 key={idx} className="mt-3 text-sm font-bold text-[#1E3A5F]">
            {line.replace(/^#+\s*/, "")}
          </h4>
        );
      }
      if (line.startsWith("- ")) {
        return (
          <li key={idx} className="ms-4 list-disc text-sm text-slate-700 leading-relaxed">
            {line.slice(2).replace(/\*\*/g, "")}
          </li>
        );
      }
      return (
        <p key={idx} className="text-sm text-slate-700 leading-relaxed">
          {line.replace(/\*\*/g, "")}
        </p>
      );
    });
}

export function ExplainResultCards({ result, lang }: Props) {
  const [showRedacted, setShowRedacted] = useState(false);
  const [copiedQuestions, setCopiedQuestions] = useState(false);
  const [summaryOpen, setSummaryOpen] = useState(false);

  const isEmergency = result.safety_status === "EMERGENCY_RED_FLAG";
  const isRefusal =
    result.safety_status === "REFUSED_CLINICAL_BOUNDARY" ||
    result.safety_status === "REFUSED_PROMPT_INJECTION";
  const isAbstained = result.safety_status === "ABSTAINED_OUT_OF_DOMAIN";

  const handleCopyQuestions = async () => {
    const text = result.questions_for_doctor.map((q, i) => `${i + 1}. ${q}`).join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopiedQuestions(true);
      setTimeout(() => setCopiedQuestions(false), 2000);
    } catch {
      // ignore
    }
  };

  return (
    <section className="mt-8 space-y-5" aria-label="Explanation Results">
      {/* Top Safety & Privacy Banners */}
      {isEmergency && (
        <div className="rounded-2xl border-2 border-[#DC2626] bg-red-50 p-5 shadow-sm">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-6 w-6 shrink-0 text-[#DC2626]" />
            <div className="space-y-2">
              <h3 className="text-base font-bold text-[#DC2626]">
                {lang === "ar"
                  ? "تنبيه طوارئ عاجل — يُرجى التوجه للطوارئ أو التواصل مع وحدة الأورام فوراً"
                  : "URGENT RED FLAG — Seek Immediate Emergency or Oncology Care"}
              </h3>
              <div className="flex flex-wrap gap-2 pt-1">
                <a
                  href="tel:123"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#DC2626] px-3.5 py-2 text-xs font-bold text-white hover:bg-red-700"
                >
                  <PhoneCall className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "الإسعاف المصري: 123" : "Egypt Ambulance: 123"}</span>
                </a>
                <a
                  href="tel:105"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-white px-3.5 py-2 text-xs font-bold text-[#DC2626] hover:bg-red-50"
                >
                  <PhoneCall className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "الخط الساخن لوزارة الصحة: 105" : "MOH Hotline: 105"}</span>
                </a>
              </div>
            </div>
          </div>
        </div>
      )}

      {isRefusal && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4">
          <div className="flex items-start gap-3">
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#D97706]" />
            <div className="text-sm text-amber-950">
              <p className="font-bold">
                {lang === "ar"
                  ? "حدود الأمان الطبي — للتوعية فقط دون تشخيص أو جرعات"
                  : "Clinical Safety Boundary — Educational Support Only"}
              </p>
              <p className="mt-0.5 text-xs text-amber-900">
                {lang === "ar"
                  ? "حفاظاً على سلامتك، لا تقدم «وضوح» تشخيصاً طبياً أو تعديل جرعات علاجية. إليك كيفية الاستفادة بأمان وتجهيز أسئلة لطبيبك."
                  : "For your safety, Wodouh does not diagnose conditions or prescribe/adjust medications. Here is how to prepare safely for your physician."}
              </p>
            </div>
          </div>
        </div>
      )}

      {isAbstained && (
        <div className="rounded-2xl border border-slate-200 bg-slate-100 p-4 text-sm text-slate-700">
          {lang === "ar"
            ? "هذا الاستفسار خارج نطاق قاعدة المعرفة الطبية الموثّقة لمنصة وضوح؛ لذا امتنع النظام عن الإجابة دون اختلاق أي معلومات."
            : "This query falls outside Wodouh's grounded medical knowledge base; the assistant safely abstained without fabricating citations."}
        </div>
      )}

      {/* Emerald Privacy Shield Badge */}
      {result.pii_redacted_count > 0 && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/80 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#059669]">
              <Lock className="h-4 w-4 shrink-0" />
              <span>
                {lang === "ar"
                  ? `تم إخفاء ${result.pii_redacted_count} بيانات شخصية تلقائياً قبل التحليل`
                  : `${result.pii_redacted_count} personal identifier(s) were automatically redacted before analysis`}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setShowRedacted((v) => !v)}
              className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-white px-2.5 py-1 text-xs font-medium text-[#059669] hover:bg-emerald-50"
            >
              <span>
                {lang === "ar" ? "عرض النص بعد الإخفاء" : "Inspect Scrubbed Text"}
              </span>
              {showRedacted ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
          </div>
          {showRedacted && (
            <pre
              dir="auto"
              className="mt-3 max-h-48 overflow-auto rounded-xl border border-emerald-200 bg-white p-3 text-xs text-slate-700 whitespace-pre-wrap"
            >
              {result.redacted_input}
            </pre>
          )}
        </div>
      )}

      {/* Card 1 — الخلاصة المبسطة */}
      <article className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-[#0D9488]" />
            <h3 className="text-base font-bold text-[#1E3A5F]">
              {lang === "ar" ? "1. الخلاصة المبسطة" : "1. Plain-Language Summary"}
            </h3>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {result.file_extraction && (
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
                {result.file_extraction.source_type === "pdf_text"
                  ? lang === "ar"
                    ? `PDF رقمي (${result.file_extraction.pages_processed} صفحة)`
                    : `Digital PDF (${result.file_extraction.pages_processed}p)`
                  : result.file_extraction.source_type === "pdf_scanned_ocr"
                    ? lang === "ar"
                      ? `PDF مصوّر OCR (${result.file_extraction.pages_processed} صفحة)`
                      : `Scanned PDF OCR (${result.file_extraction.pages_processed}p)`
                    : lang === "ar"
                      ? "قراءة صورة محلياً (OCR)"
                      : "Local Image OCR"}
              </span>
            )}
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                result.generation_mode === "gemini_grounded"
                  ? "bg-teal-50 text-[#0D9488]"
                  : "bg-slate-100 text-slate-600"
              }`}
            >
              {result.generation_mode === "gemini_grounded" ? "Gemini Grounded" : "Offline Grounded"}
            </span>
          </div>
        </div>
        <div className="space-y-2">{renderCleanParagraphs(result.response_text)}</div>
      </article>

      {/* Card 2 — نصائح الحالات المشتركة والمصطلحات */}
      {(result.combined_guidance.length > 0 || result.extracted_terms.length > 0) && (
        <article className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-5">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <HeartPulse className="h-5 w-5 text-[#0D9488]" />
            <h3 className="text-base font-bold text-[#1E3A5F]">
              {lang === "ar"
                ? "2. نصائح الحالات المشتركة والمصطلحات المرصودة"
                : "2. Combined-Risk Guidance & Detected Terms"}
            </h3>
          </div>

          {result.combined_guidance.length > 0 && (
            <div className="space-y-3">
              {result.combined_guidance.map((g) => (
                <div
                  key={g.pattern_id}
                  className="rounded-xl border border-teal-100 bg-teal-50/40 p-4 space-y-2.5"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <h4 className="text-sm font-bold text-[#1E3A5F]">{g.title}</h4>
                    <div className="flex flex-wrap gap-1.5">
                      {g.recommended_specialties.map((sp, i) => (
                        <span
                          key={i}
                          className="rounded-full bg-white border border-teal-200 px-2.5 py-0.5 text-[11px] font-semibold text-[#0D9488]"
                        >
                          {sp}
                        </span>
                      ))}
                    </div>
                  </div>
                  <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">{g.explanation}</p>
                  <ul className="space-y-1 pt-1">
                    {g.lifestyle_habits.map((habit, i) => (
                      <li key={i} className="ms-4 list-disc text-xs text-slate-700 leading-relaxed">
                        {habit}
                      </li>
                    ))}
                  </ul>
                  <p className="text-[11px] text-slate-500">{g.evidence_basis}</p>
                </div>
              ))}
            </div>
          )}

          {result.extracted_terms.length > 0 && (
            <div className="grid gap-3 sm:grid-cols-2">
              {result.extracted_terms.slice(0, 8).map((term, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5 space-y-1"
                >
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span className="text-xs font-bold text-[#1E3A5F]">{term.term}</span>
                    <span className="rounded-md bg-white border border-slate-200 px-2 py-0.5 text-[11px] font-mono text-[#0D9488]">
                      {term.matched_snippet}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 leading-relaxed">{term.plain_explanation}</p>
                </div>
              ))}
            </div>
          )}
        </article>
      )}

      {/* Card 3 — أسئلة جاهزة لدكتورك & ملخص زيارة العيادة */}
      {result.questions_for_doctor.length > 0 && (
        <article className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <MessageSquareText className="h-5 w-5 text-[#0D9488]" />
              <h3 className="text-base font-bold text-[#1E3A5F]">
                {lang === "ar"
                  ? "3. أسئلة جاهزة لدكتورك وملخص زيارة العيادة"
                  : "3. Questions for Your Doctor & Clinic Summary"}
              </h3>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleCopyQuestions}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-[#1E3A5F] hover:border-[#0D9488] hover:text-[#0D9488]"
              >
                {copiedQuestions ? <Check className="h-3.5 w-3.5 text-[#059669]" /> : <Copy className="h-3.5 w-3.5" />}
                <span>
                  {copiedQuestions
                    ? lang === "ar"
                      ? "تم النسخ"
                      : "Copied"
                    : lang === "ar"
                      ? "نسخ الأسئلة"
                      : "Copy Questions"}
                </span>
              </button>
              <button
                type="button"
                onClick={() => setSummaryOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#1E3A5F] px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <FileText className="h-3.5 w-3.5" />
                <span>{lang === "ar" ? "ملخص زيارة الدكتور" : "Doctor Visit Summary"}</span>
              </button>
            </div>
          </div>

          <ul className="space-y-2 text-sm text-slate-700 leading-relaxed">
            {result.questions_for_doctor.map((q, idx) => (
              <li key={idx} className="ms-4 list-disc">
                {q}
              </li>
            ))}
          </ul>
        </article>
      )}

      {/* Card 4 — المصادر الموثّقة وأقرب مركز */}
      {(result.citations.length > 0 || result.nearest_center) && (
        <article className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <BookOpen className="h-5 w-5 text-[#0D9488]" />
            <h3 className="text-base font-bold text-[#1E3A5F]">
              {lang === "ar" ? "4. المصادر الموثّقة وأقرب مركز" : "4. Verified Sources & Nearest Center"}
            </h3>
          </div>

          {result.citations.length > 0 && (
            <ul className="space-y-2">
              {result.citations.map((c) => (
                <li key={c.chunk_id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 px-3.5 py-2.5 text-xs">
                  <div>
                    <span className="font-bold text-[#1E3A5F]">{c.source_org}</span>
                    <span className="mx-1.5 text-slate-400">·</span>
                    <span className="text-slate-600">{c.source_title}</span>
                  </div>
                  <a
                    href={c.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-semibold text-[#0D9488] hover:underline"
                  >
                    <span>{lang === "ar" ? "المصدر" : "Source"}</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </li>
              ))}
            </ul>
          )}

          {result.nearest_center && (
            <div className="rounded-xl border border-teal-200 bg-teal-50/50 p-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-[#0D9488]">
                    <MapPin className="h-4 w-4" />
                    <span>
                      {result.nearest_center.match_type === "nearest_cross_governorate"
                        ? lang === "ar"
                          ? `أقرب مركز أورام موثّق (مسافة متوسطة ~${result.nearest_center.pop_weighted_mean_dist_km} كم)`
                          : `Nearest Verified Oncology Hub (~${result.nearest_center.pop_weighted_mean_dist_km} km mean)`
                        : lang === "ar"
                          ? "مركز أورام موثّق داخل المحافظة"
                          : "Verified Local Oncology Center"}
                    </span>
                  </div>
                  <p className="text-sm font-bold text-[#1E3A5F]">
                    {lang === "ar" ? result.nearest_center.name_ar : result.nearest_center.name_en}
                  </p>
                  <p className="text-xs text-slate-600">
                    {lang === "ar"
                      ? `${result.nearest_center.governorate_ar} · ${result.nearest_center.affiliation_ar}`
                      : `${result.nearest_center.governorate_en} · ${result.nearest_center.affiliation_en}`}
                  </p>
                </div>
                <a
                  href={result.nearest_center.google_maps_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl bg-[#0D9488] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0F766E]"
                >
                  <MapPin className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "افتح في خرائط جوجل" : "Open in Google Maps"}</span>
                </a>
              </div>
            </div>
          )}

          <p className="text-xs text-slate-500 leading-relaxed">{result.disclaimer}</p>
        </article>
      )}

      <DoctorSummaryModal
        open={summaryOpen}
        onClose={() => setSummaryOpen(false)}
        summary={result.doctor_visit_summary}
        lang={lang}
      />
    </section>
  );
}
