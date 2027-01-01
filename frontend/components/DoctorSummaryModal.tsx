"use client";

import React, { useState } from "react";
import { X, Printer, Copy, Check, Stethoscope } from "lucide-react";
import type { DoctorVisitSummary, Language } from "@/lib/api";

interface Props {
  open: boolean;
  onClose: () => void;
  summary: DoctorVisitSummary;
  lang: Language;
}

export function DoctorSummaryModal({ open, onClose, summary, lang }: Props) {
  const [copied, setCopied] = useState(false);

  if (!open) return null;

  const whatsappText = [
    `*${summary.title}*`,
    "",
    summary.key_findings.length > 0
      ? `${lang === "ar" ? "أبرز النقاط المرصودة:" : "Key Findings:"}\n${summary.key_findings.map((f) => `- ${f}`).join("\n")}`
      : "",
    summary.recommended_specialties.length > 0
      ? `${lang === "ar" ? "التخصص المقترح:" : "Suggested Specialty:"} ${summary.recommended_specialties.join(" / ")}`
      : "",
    summary.questions_for_doctor.length > 0
      ? `${lang === "ar" ? "أسئلة للطبيب:" : "Questions for Doctor:"}\n${summary.questions_for_doctor.map((q, i) => `${i + 1}. ${q}`).join("\n")}`
      : "",
    "",
    summary.disclaimer,
  ]
    .filter(Boolean)
    .join("\n");

  const handleCopyWhatsApp = async () => {
    try {
      await navigator.clipboard.writeText(whatsappText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-50 text-[#0D9488]">
              <Stethoscope className="h-5 w-5" />
            </span>
            <div>
              <h3 className="text-base font-bold text-[#1E3A5F]">{summary.title}</h3>
              <p className="text-xs text-slate-500">
                {lang === "ar"
                  ? "ملخص منظم لاصطحابه معك في العيادة أو مشاركته مع طبيبك"
                  : "Structured summary ready for your clinic appointment"}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="no-print rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-5 space-y-5 text-sm">
          {summary.key_findings.length > 0 && (
            <div>
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                {lang === "ar" ? "أبرز المصطلحات والقيم المرصودة" : "Detected Terms & Findings"}
              </h4>
              <div className="flex flex-wrap gap-2">
                {summary.key_findings.map((item, idx) => (
                  <span
                    key={idx}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-[#1E3A5F]"
                  >
                    {item}
                  </span>
                ))}
              </div>
            </div>
          )}

          {summary.recommended_specialties.length > 0 && (
            <div>
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                {lang === "ar" ? "التخصصات الطبية المناسبة للمتابعة" : "Suggested Medical Specialties"}
              </h4>
              <div className="flex flex-wrap gap-2">
                {summary.recommended_specialties.map((sp, idx) => (
                  <span
                    key={idx}
                    className="rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-[#0D9488]"
                  >
                    {sp}
                  </span>
                ))}
              </div>
            </div>
          )}

          {summary.questions_for_doctor.length > 0 && (
            <div>
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                {lang === "ar" ? "أسئلة مقترحة لمناقشتها مع الدكتور" : "Questions to Discuss with Your Doctor"}
              </h4>
              <ol className="list-decimal space-y-2 ps-5 text-slate-700 leading-relaxed">
                {summary.questions_for_doctor.map((q, idx) => (
                  <li key={idx}>{q}</li>
                ))}
              </ol>
            </div>
          )}

          <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500 leading-relaxed">
            {summary.disclaimer}
          </p>
        </div>

        <div className="no-print mt-6 flex flex-wrap items-center justify-end gap-2.5 border-t border-slate-100 pt-4">
          <button
            type="button"
            onClick={handleCopyWhatsApp}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-[#1E3A5F] hover:border-[#0D9488] hover:text-[#0D9488]"
          >
            {copied ? <Check className="h-4 w-4 text-[#059669]" /> : <Copy className="h-4 w-4" />}
            <span>
              {copied
                ? lang === "ar"
                  ? "تم النسخ بصيغة واتساب"
                  : "Copied for WhatsApp"
                : lang === "ar"
                  ? "نسخ بصيغة واتساب"
                  : "Copy for WhatsApp"}
            </span>
          </button>

          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#0D9488] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0F766E]"
          >
            <Printer className="h-4 w-4" />
            <span>{lang === "ar" ? "طباعة / حفظ PDF" : "Print / Save PDF"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
