"use client";

import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  ShieldAlert,
  Lock,
  BookOpen,
  MapPin,
  Copy,
  Check,
  FileText,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  PhoneCall,
  ShieldCheck,
  Square,
  CheckSquare,
  Stethoscope,
  TestTube2,
  Clock,
  Activity,
} from "lucide-react";
import type { ExplainResponse, Language } from "@/lib/api";
import { useToast } from "@/context/ToastContext";
import { DoctorSummaryModal } from "@/components/DoctorSummaryModal";
import { LabRangeBar } from "@/components/LabRangeBar";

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
          <h4 key={idx} className="mt-3 text-sm font-bold text-[#0B222D]">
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

const cardMotion = (delay: number) => ({
  initial: { opacity: 0, y: 14 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.3, delay, ease: "easeOut" as const },
});

export function ExplainResultCards({ result, lang }: Props) {
  const { showToast } = useToast();
  const [showRedacted, setShowRedacted] = useState(false);
  const [copiedQuestions, setCopiedQuestions] = useState(false);
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [checkedQuestions, setCheckedQuestions] = useState<Record<number, boolean>>({});
  const [findingsExpanded, setFindingsExpanded] = useState(true);
  const [sourcesExpanded, setSourcesExpanded] = useState(true);

  const isEmergency = result.safety_status === "EMERGENCY_RED_FLAG";
  const isRefusal =
    result.safety_status === "REFUSED_CLINICAL_BOUNDARY" ||
    result.safety_status === "REFUSED_PROMPT_INJECTION";
  const isAbstained = result.safety_status === "ABSTAINED_OUT_OF_DOMAIN";

  const totalSec =
    result.timings_ms && result.timings_ms.total_ms > 0
      ? (result.timings_ms.total_ms / 1000).toFixed(1)
      : null;

  const toggleQuestionCheck = (idx: number) => {
    setCheckedQuestions((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  const handleCopyQuestions = async () => {
    const selected = result.questions_for_doctor.filter((_, idx) => checkedQuestions[idx]);
    const listToCopy = selected.length > 0 ? selected : result.questions_for_doctor;
    const header =
      lang === "ar"
        ? "*أسئلتي لزيارة الطبيب (عبر منصة وضوح):*"
        : "*Questions for My Doctor (via Wodouh):*";
    const text = [header, ...listToCopy.map((q, i) => `${i + 1}. ${q}`)].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopiedQuestions(true);
      showToast(
        lang === "ar"
          ? "تم نسخ الأسئلة بنجاح وجاهزة للإرسال عبر واتساب أو عرضها للطبيب."
          : "Questions copied — ready to paste into WhatsApp or show your doctor.",
        "success"
      );
      setTimeout(() => setCopiedQuestions(false), 2200);
    } catch {
      showToast(
        lang === "ar" ? "تعذّر النسخ التلقائي — يمكنك تحديد النص يدوياً." : "Copy failed — please select text manually.",
        "warning"
      );
    }
  };

  const verdictStyle = isEmergency
    ? {
        topBar: "bg-[#DC2626]",
        badge: "bg-red-100 text-[#DC2626] border-red-200",
        ar: "تنبيه طوارئ عاجل",
        en: "URGENT RED FLAG",
      }
    : isRefusal
      ? {
          topBar: "bg-[#D97706]",
          badge: "bg-amber-100 text-[#D97706] border-amber-200",
          ar: "حدود الأمان الطبي",
          en: "SAFETY BOUNDARY",
        }
      : isAbstained
        ? {
            topBar: "bg-slate-400",
            badge: "bg-slate-100 text-slate-600 border-slate-200",
            ar: "خارج النطاق الطبي",
            en: "NON-MEDICAL",
          }
        : {
            topBar: "bg-gradient-to-r from-[#0D9488] via-cyan-500 to-emerald-500",
            badge: "bg-emerald-50 text-[#059669] border-emerald-200",
            ar: "تقرير تثقيفي آمن",
            en: "DIAGNOSTIC CLARITY",
          };

  const hasFindingsOrGuidance =
    result.combined_guidance.length > 0 || result.extracted_terms.length > 0;
  const hasQuestions = result.questions_for_doctor.length > 0;

  return (
    <motion.section
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.25 }}
      className="mt-7 space-y-5"
      aria-label="Diagnostic Bento Results"
    >
      {/* Emergency Red-Flag Top Escalation Banner */}
      {isEmergency && (
        <motion.div
          {...cardMotion(0)}
          className="rounded-3xl border-2 border-[#DC2626] bg-red-50 p-5 shadow-md"
        >
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#DC2626] text-white">
              <AlertTriangle className="h-5 w-5" />
            </span>
            <div className="space-y-2.5">
              <h3 className="text-base font-extrabold text-[#DC2626]">
                {lang === "ar"
                  ? "تنبيه طوارئ عاجل — يُرجى التوجه للطوارئ أو التواصل مع طبيبك فوراً"
                  : "URGENT RED FLAG — Seek Immediate Emergency or Physician Care"}
              </h3>
              <div className="flex flex-wrap gap-2 pt-0.5">
                <a
                  href="tel:123"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#DC2626] px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-red-700 transition-colors"
                >
                  <PhoneCall className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "الإسعاف المصري: 123" : "Egypt Ambulance: 123"}</span>
                </a>
                <a
                  href="tel:105"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-white px-4 py-2 text-xs font-bold text-[#DC2626] hover:bg-red-50 transition-colors"
                >
                  <PhoneCall className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "الخط الساخن لوزارة الصحة: 105" : "MOH Hotline: 105"}</span>
                </a>
              </div>
            </div>
          </div>
        </motion.div>
      )}

      {isRefusal && (
        <motion.div
          {...cardMotion(0)}
          className="rounded-2xl border border-amber-300 bg-amber-50/90 p-4 shadow-sm"
        >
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
        </motion.div>
      )}

      {isAbstained && (
        <motion.div
          {...cardMotion(0)}
          className="rounded-2xl border border-slate-200 bg-slate-100 p-4 text-sm text-slate-700"
        >
          {lang === "ar"
            ? "منصة «وضوح» مخصصة لشرح جميع التحاليل الطبية وتقارير الأشعة والفحوصات فقط — لذا لم يتم الرد على هذا الاستفسار غير الطبي."
            : "Wodouh is dedicated specifically to explaining medical lab tests and radiology reports — this non-medical query was politely declined."}
        </motion.div>
      )}

      {/* Emerald PDPL PII Shield Strip */}
      {result.pii_redacted_count > 0 && (
        <motion.div
          {...cardMotion(0.03)}
          className="rounded-2xl border border-emerald-200 bg-emerald-50/85 p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#059669]">
              <Lock className="h-4 w-4 shrink-0" />
              <span className="tabular-nums">
                {lang === "ar"
                  ? `تم إخفاء ${result.pii_redacted_count} بيانات شخصية تلقائياً قبل التحليل`
                  : `${result.pii_redacted_count} personal identifier(s) were automatically redacted before analysis`}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setShowRedacted((v) => !v)}
              className="inline-flex items-center gap-1 rounded-xl border border-emerald-300 bg-white px-2.5 py-1 text-xs font-semibold text-[#059669] hover:bg-emerald-50 transition-colors"
            >
              <span>{lang === "ar" ? "عرض النص بعد الإخفاء" : "Inspect Scrubbed Text"}</span>
              {showRedacted ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </button>
          </div>
          <AnimatePresence initial={false}>
            {showRedacted && (
              <motion.pre
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: "auto", opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.2 }}
                dir="auto"
                className="mt-3 max-h-48 overflow-auto rounded-xl border border-emerald-200 bg-white p-3 text-xs text-slate-700 whitespace-pre-wrap"
              >
                {result.redacted_input}
              </motion.pre>
            )}
          </AnimatePresence>
        </motion.div>
      )}

      {/* BENTO CARD 1 — HERO VERDICT CARD */}
      <motion.article
        {...cardMotion(0.06)}
        className="overflow-hidden rounded-3xl border border-slate-200/90 bg-white shadow-sm"
      >
        <div className={`h-1.5 w-full ${verdictStyle.topBar}`} />
        <div className="p-5 sm:p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2.5 border-b border-slate-100 pb-3.5">
            <div className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0B222D] text-cyan-300">
                <Activity className="h-4 w-4" />
              </span>
              <div>
                <h3 className="text-base font-extrabold text-[#0B222D]">
                  {lang === "ar" ? "الخلاصة التشخيصية المبسطة" : "Diagnostic Plain-Language Verdict"}
                </h3>
                <p className="text-[11px] font-medium text-slate-500">
                  {lang === "ar"
                    ? "شرح تثقيفي غير تشخيصي — يُراجع دائماً مع الطبيب المعالج"
                    : "Non-diagnostic medical literacy summary — review with your physician"}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <span
                className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[10px] font-extrabold tracking-wide ${verdictStyle.badge}`}
              >
                <ShieldCheck className="h-3 w-3" />
                <span>{lang === "ar" ? verdictStyle.ar : verdictStyle.en}</span>
              </span>

              {totalSec && (
                <span className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-600 tabular-nums">
                  <Clock className="h-3 w-3 text-[#0D9488]" />
                  <span>
                    {lang === "ar" ? `تم التحليل في ${totalSec} ثانية` : `Analyzed in ${totalSec}s`}
                  </span>
                </span>
              )}

              {result.file_extraction && (
                <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-600 tabular-nums">
                  {result.file_extraction.source_type === "pdf_text" ||
                  result.file_extraction.source_type === "pdf_scanned_ocr"
                    ? lang === "ar"
                      ? `ملف PDF (${result.file_extraction.pages_processed} صفحة)`
                      : `PDF (${result.file_extraction.pages_processed}p)`
                    : lang === "ar"
                      ? "قراءة صورة"
                      : "Image Scan"}
                </span>
              )}
            </div>
          </div>

          <div className="space-y-2">{renderCleanParagraphs(result.response_text)}</div>
        </div>
      </motion.article>

      {/* MEDICAL BENTO GRID ROW: VISUAL LAB GAUGES (LEFT 7) + DOCTOR CHECKLIST (RIGHT 5) */}
      {(hasFindingsOrGuidance || hasQuestions) && (
        <div className="grid gap-5 lg:grid-cols-12 lg:items-start">
          {/* BENTO CARD 2 — PRECISION BIOMARKER GAUGES & COMBINED GUIDANCE */}
          {hasFindingsOrGuidance && (
            <motion.article
              {...cardMotion(0.12)}
              className={`rounded-3xl border border-slate-200/90 bg-white p-5 sm:p-6 shadow-sm ${
                hasQuestions ? "lg:col-span-7" : "lg:col-span-12"
              }`}
            >
              <button
                type="button"
                onClick={() => setFindingsExpanded((v) => !v)}
                className="flex w-full items-center justify-between gap-2 text-start"
                aria-expanded={findingsExpanded}
              >
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-cyan-50 text-[#0D9488] ring-1 ring-teal-500/20">
                    <TestTube2 className="h-4 w-4" />
                  </span>
                  <div>
                    <h3 className="text-base font-extrabold text-[#0B222D]">
                      {lang === "ar"
                        ? "مؤشرات القياس والمصطلحات المرصودة"
                        : "Biomarker Gauges & Detected Findings"}
                    </h3>
                    <p className="text-xs text-slate-500 tabular-nums">
                      {lang === "ar"
                        ? `${result.extracted_terms.length} مؤشر${result.combined_guidance.length > 0 ? ` · ${result.combined_guidance.length} توجيه مشترك` : ""}`
                        : `${result.extracted_terms.length} item(s)${result.combined_guidance.length > 0 ? ` · ${result.combined_guidance.length} combined insight(s)` : ""}`}
                    </p>
                  </div>
                </div>
                <span className="rounded-lg bg-slate-50 p-1.5 text-slate-500">
                  {findingsExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </span>
              </button>

              <AnimatePresence initial={false}>
                {findingsExpanded && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: "auto", opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.24, ease: "easeOut" }}
                    className="overflow-hidden"
                  >
                    <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
                      {result.extracted_terms.length > 0 && (
                        <div className="grid gap-3 sm:grid-cols-2">
                          {result.extracted_terms.slice(0, 8).map((term, idx) => (
                            <div
                              key={idx}
                              className="rounded-2xl border border-slate-200/90 bg-slate-50/60 p-4 transition-all hover:border-teal-300 hover:bg-white hover:shadow-sm"
                            >
                              <span className="text-xs font-extrabold text-[#0B222D]">{term.term}</span>
                              <LabRangeBar item={term} lang={lang} />
                              <p className="mt-2.5 text-xs text-slate-600 leading-relaxed">
                                {term.plain_explanation}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}

                      {result.combined_guidance.length > 0 && (
                        <div className="space-y-3">
                          {result.combined_guidance.map((g) => (
                            <div
                              key={g.pattern_id}
                              className="rounded-2xl border border-teal-200/70 bg-teal-50/40 p-4 space-y-2.5"
                            >
                              <div className="flex flex-wrap items-start justify-between gap-2">
                                <h4 className="text-sm font-bold text-[#0B222D]">{g.title}</h4>
                                <div className="flex flex-wrap gap-1.5">
                                  {g.recommended_specialties.map((sp, i) => (
                                    <span
                                      key={i}
                                      className="rounded-lg bg-white border border-teal-200 px-2 py-0.5 text-[10px] font-bold text-[#0D9488]"
                                    >
                                      {sp}
                                    </span>
                                  ))}
                                </div>
                              </div>
                              <p className="text-xs text-slate-700 leading-relaxed">{g.explanation}</p>
                              <ul className="space-y-1 pt-0.5">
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
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.article>
          )}

          {/* BENTO CARD 3 — INTERACTIVE DOCTOR QUESTIONS CHECKLIST */}
          {hasQuestions && (
            <motion.article
              {...cardMotion(0.18)}
              className={`rounded-3xl border border-slate-200/90 bg-white p-5 sm:p-6 shadow-sm ${
                hasFindingsOrGuidance ? "lg:col-span-5" : "lg:col-span-12"
              }`}
            >
              <div className="mb-3.5 space-y-3 border-b border-slate-100 pb-3.5">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#0B222D] text-teal-300">
                    <Stethoscope className="h-4 w-4" />
                  </span>
                  <div>
                    <h3 className="text-base font-extrabold text-[#0B222D]">
                      {lang === "ar" ? "أسئلة جاهزة لطبيبك" : "Questions for Your Doctor"}
                    </h3>
                    <p className="text-xs text-slate-500">
                      {lang === "ar"
                        ? "حدّد أسئلتك أو انسخها للواتساب"
                        : "Check off items or copy for WhatsApp"}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <motion.button
                    type="button"
                    whileTap={{ scale: 0.96 }}
                    onClick={handleCopyQuestions}
                    className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2 text-xs font-bold text-[#0D9488] hover:bg-teal-100/80 transition-colors"
                  >
                    {copiedQuestions ? <Check className="h-3.5 w-3.5 text-[#059669]" /> : <Copy className="h-3.5 w-3.5" />}
                    <span>
                      {copiedQuestions
                        ? lang === "ar"
                          ? "تم النسخ"
                          : "Copied"
                        : lang === "ar"
                          ? "نسخ للواتساب / للطبيب"
                          : "Copy for Doctor"}
                    </span>
                  </motion.button>
                  <motion.button
                    type="button"
                    whileTap={{ scale: 0.96 }}
                    onClick={() => setSummaryOpen(true)}
                    className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#0B222D] px-3.5 py-2 text-xs font-bold text-white hover:bg-[#113344] transition-colors"
                  >
                    <FileText className="h-3.5 w-3.5 text-cyan-300" />
                    <span>{lang === "ar" ? "ملخص العيادة" : "Clinic Summary"}</span>
                  </motion.button>
                </div>
              </div>

              <ul className="space-y-2">
                {result.questions_for_doctor.map((q, idx) => {
                  const checked = Boolean(checkedQuestions[idx]);
                  return (
                    <li key={idx}>
                      <button
                        type="button"
                        onClick={() => toggleQuestionCheck(idx)}
                        className={`flex w-full items-start gap-2.5 rounded-2xl border p-3 text-start text-xs sm:text-sm transition-colors ${
                          checked
                            ? "border-teal-300 bg-teal-50/60 text-[#0B222D] font-medium"
                            : "border-slate-100 bg-slate-50/60 text-slate-700 hover:border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        {checked ? (
                          <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-[#0D9488]" />
                        ) : (
                          <Square className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                        )}
                        <span className="leading-relaxed">{q}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </motion.article>
          )}
        </div>
      )}

      {/* BENTO CARD 4 — VERIFIED SOURCES & NEAREST CENTER */}
      {(result.citations.length > 0 || result.nearest_center) && (
        <motion.article
          {...cardMotion(0.24)}
          className="rounded-3xl border border-slate-200/90 bg-white p-5 sm:p-6 shadow-sm"
        >
          <button
            type="button"
            onClick={() => setSourcesExpanded((v) => !v)}
            className="flex w-full items-center justify-between gap-2 text-start"
            aria-expanded={sourcesExpanded}
          >
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-teal-50 text-[#0D9488]">
                <BookOpen className="h-4 w-4" />
              </span>
              <h3 className="text-base font-extrabold text-[#0B222D]">
                {lang === "ar" ? "المصادر الموثّقة وأقرب مركز طبي" : "Verified References & Care Navigation"}
              </h3>
            </div>
            <span className="rounded-lg bg-slate-50 p-1.5 text-slate-500">
              {sourcesExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </span>
          </button>

          <AnimatePresence initial={false}>
            {sourcesExpanded && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: "auto", opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.22 }}
                className="overflow-hidden"
              >
                <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
                  {result.citations.length > 0 && (
                    <ul className="grid gap-2 sm:grid-cols-2">
                      {result.citations.map((c) => (
                        <li
                          key={c.chunk_id}
                          className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs"
                        >
                          <div className="min-w-0">
                            <span className="block truncate font-bold text-[#0B222D]">{c.source_org}</span>
                            <span className="block truncate text-slate-500">{c.source_title}</span>
                          </div>
                          <a
                            href={c.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex shrink-0 items-center gap-1 font-bold text-[#0D9488] hover:underline"
                          >
                            <span>{lang === "ar" ? "المصدر" : "Ref"}</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        </li>
                      ))}
                    </ul>
                  )}

                  {result.nearest_center && (
                    <div className="rounded-2xl border border-teal-200 bg-teal-50/50 p-4">
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                        <div className="space-y-1">
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-[#0D9488]">
                            <MapPin className="h-4 w-4" />
                            <span className="tabular-nums">
                              {result.nearest_center.match_type === "nearest_cross_governorate"
                                ? lang === "ar"
                                  ? `أقرب مركز أورام موثّق (مسافة متوسطة ~${result.nearest_center.pop_weighted_mean_dist_km} كم)`
                                  : `Nearest Verified Oncology Hub (~${result.nearest_center.pop_weighted_mean_dist_km} km mean)`
                                : lang === "ar"
                                  ? "مركز أورام موثّق داخل المحافظة"
                                  : "Verified Local Oncology Center"}
                            </span>
                          </div>
                          <p className="text-sm font-bold text-[#0B222D]">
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
                          className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl bg-[#0B222D] px-4 py-2 text-xs font-bold text-cyan-200 hover:bg-[#113344] transition-colors"
                        >
                          <MapPin className="h-3.5 w-3.5 text-teal-400" />
                          <span>{lang === "ar" ? "افتح في خرائط جوجل" : "Open in Google Maps"}</span>
                        </a>
                      </div>
                    </div>
                  )}

                  <p className="text-xs text-slate-500 leading-relaxed">{result.disclaimer}</p>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.article>
      )}

      <DoctorSummaryModal
        open={summaryOpen}
        onClose={() => setSummaryOpen(false)}
        summary={result.doctor_visit_summary}
        lang={lang}
      />
    </motion.section>
  );
}
