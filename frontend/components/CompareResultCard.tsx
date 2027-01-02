"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  TrendingUp,
  TrendingDown,
  Minus,
  ArrowRight,
  ArrowLeft,
  Copy,
  Check,
  Lock,
  AlertTriangle,
  PhoneCall,
  Stethoscope,
  Clock,
  Activity,
  ShieldCheck,
} from "lucide-react";
import type { CompareResponse, Language } from "@/lib/api";
import { useToast } from "@/context/ToastContext";

interface Props {
  result: CompareResponse;
  lang: Language;
}

function renderLines(text: string) {
  return text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean)
    .map((line, i) => {
      if (line.startsWith("###")) {
        return (
          <h4 key={i} className="mt-2 text-sm font-bold text-[#0B222D]">
            {line.replace(/^#+\s*/, "")}
          </h4>
        );
      }
      if (line.startsWith("- ")) {
        return (
          <li key={i} className="ms-4 list-disc text-sm text-slate-700 leading-relaxed">
            {line.slice(2).replace(/\*\*/g, "")}
          </li>
        );
      }
      return (
        <p key={i} className="text-sm text-slate-700 leading-relaxed">
          {line.replace(/\*\*/g, "")}
        </p>
      );
    });
}

export function CompareResultCard({ result, lang }: Props) {
  const { showToast } = useToast();
  const [copied, setCopied] = useState(false);

  const isEmergency = result.safety_status === "EMERGENCY_RED_FLAG";
  const ArrowIcon = lang === "ar" ? ArrowLeft : ArrowRight;
  const totalSec =
    result.timings_ms && result.timings_ms.total_ms > 0
      ? (result.timings_ms.total_ms / 1000).toFixed(1)
      : null;

  const handleCopySummary = async () => {
    const header =
      lang === "ar"
        ? "*ملخص مقارنة تحليلين (قديم وجديد) — منصة وضوح*"
        : "*Two-Report Lab Comparison Summary — Wodouh*";
    const rows = result.comparisons.map(
      (c) =>
        `- ${c.term}: ${c.older_value} -> ${c.newer_value} ${c.unit} (${c.delta >= 0 ? "+" : ""}${c.delta}, ${c.percent_change >= 0 ? "+" : ""}${c.percent_change}%)`
    );
    const qs = result.questions_for_doctor.map((q, i) => `${i + 1}. ${q}`);
    const payload = [
      header,
      "",
      ...(rows.length ? rows : [result.summary_text]),
      "",
      ...(qs.length ? [lang === "ar" ? "*أسئلة للطبيب:*" : "*Questions for Doctor:*", ...qs] : []),
    ].join("\n");

    try {
      await navigator.clipboard.writeText(payload);
      setCopied(true);
      showToast(
        lang === "ar"
          ? "تم نسخ ملخص المقارنة — جاهز للإرسال عبر واتساب أو عرضه للطبيب."
          : "Comparison summary copied — ready to share with your doctor.",
        "success"
      );
      setTimeout(() => setCopied(false), 2200);
    } catch {
      showToast(lang === "ar" ? "تعذّر النسخ التلقائي." : "Copy failed.", "warning");
    }
  };

  return (
    <motion.section
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="mt-7 space-y-5"
      aria-label="Report Comparison Results"
    >
      {/* Critical Red-Flag Banner on Newer Report */}
      {isEmergency && (
        <div className="rounded-3xl border-2 border-[#DC2626] bg-red-50 p-5 shadow-md">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#DC2626] text-white">
              <AlertTriangle className="h-5 w-5" />
            </span>
            <div className="space-y-2.5">
              <h3 className="text-base font-extrabold text-[#DC2626]">
                {lang === "ar"
                  ? "تنبيه طوارئ عاجل في التحليل الأحدث — توجه للطوارئ فوراً"
                  : "URGENT RED FLAG IN NEWER REPORT — Seek Emergency Care Now"}
              </h3>
              <div className="flex flex-wrap gap-2">
                <a
                  href="tel:123"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#DC2626] px-4 py-2 text-xs font-bold text-white hover:bg-red-700"
                >
                  <PhoneCall className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "الإسعاف المصري: 123" : "Egypt Ambulance: 123"}</span>
                </a>
                <a
                  href="tel:105"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-white px-4 py-2 text-xs font-bold text-[#DC2626]"
                >
                  <PhoneCall className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "وزارة الصحة: 105" : "MOH Hotline: 105"}</span>
                </a>
              </div>
            </div>
          </div>
        </div>
      )}

      {result.pii_redacted_count > 0 && (
        <div className="flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50/85 px-4 py-3 text-xs font-semibold text-[#059669]">
          <Lock className="h-4 w-4 shrink-0" />
          <span className="tabular-nums">
            {lang === "ar"
              ? `تم إخفاء ${result.pii_redacted_count} بيانات شخصية تلقائياً من التقريرين قبل المقارنة.`
              : `${result.pii_redacted_count} personal identifier(s) were automatically redacted across both reports.`}
          </span>
        </div>
      )}

      {/* Verdict & Plain-Language Summary Card */}
      <article className="overflow-hidden rounded-3xl border border-slate-200/90 bg-white shadow-sm">
        <div
          className={`h-1.5 w-full ${
            isEmergency ? "bg-[#DC2626]" : "bg-gradient-to-r from-[#0D9488] via-cyan-500 to-emerald-500"
          }`}
        />
        <div className="p-5 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2.5 border-b border-slate-100 pb-3.5">
            <div className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0B222D] text-cyan-300">
                <Activity className="h-4 w-4" />
              </span>
              <div>
                <h3 className="text-base font-extrabold text-[#0B222D]">
                  {lang === "ar" ? "نتيجة مقارنة التحليلين (قديم ← جديد)" : "Two-Report Comparison Verdict"}
                </h3>
                <p className="text-xs text-slate-500 tabular-nums">
                  {lang === "ar"
                    ? `تمت مطابقة ${result.matched_count} مؤشر رقمي بين التقريرين`
                    : `${result.matched_count} matched numeric biomarker(s) compared`}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {totalSec && (
                <span className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-600 tabular-nums">
                  <Clock className="h-3 w-3 text-[#0D9488]" />
                  <span>{lang === "ar" ? `في ${totalSec} ثانية` : `${totalSec}s`}</span>
                </span>
              )}
              <motion.button
                type="button"
                whileTap={{ scale: 0.96 }}
                onClick={handleCopySummary}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0B222D] px-3.5 py-1.5 text-xs font-bold text-cyan-200 hover:bg-[#113344] transition-colors"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                <span>
                  {copied
                    ? lang === "ar"
                      ? "تم النسخ"
                      : "Copied"
                    : lang === "ar"
                      ? "نسخ ملخص المقارنة للطبيب"
                      : "Copy Summary for Doctor"}
                </span>
              </motion.button>
            </div>
          </div>

          <div className="space-y-2">{renderLines(result.summary_text)}</div>
        </div>
      </article>

      {/* Matched Biomarker Comparison Cards */}
      {result.comparisons.length > 0 && (
        <div className="grid gap-3.5 sm:grid-cols-2">
          {result.comparisons.map((c, idx) => {
            const trendCfg =
              c.trend === "improved"
                ? {
                    ar: "تحسّن",
                    en: "Improved",
                    badge: "border-emerald-200 bg-emerald-50 text-[#059669]",
                    Icon: TrendingUp,
                  }
                : c.trend === "worsened"
                  ? {
                      ar: "يستلزم المتابعة",
                      en: "Needs Review",
                      badge: "border-rose-200 bg-rose-50 text-[#DC2626]",
                      Icon: TrendingDown,
                    }
                  : c.trend === "stable"
                    ? {
                        ar: "مستقر",
                        en: "Stable",
                        badge: "border-slate-200 bg-slate-100 text-slate-600",
                        Icon: Minus,
                      }
                    : {
                        ar: "تغيّر",
                        en: "Changed",
                        badge: "border-cyan-200 bg-cyan-50 text-cyan-800",
                        Icon: Activity,
                      };
            const TrendIcon = trendCfg.Icon;

            return (
              <motion.div
                key={c.term}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.25, delay: idx * 0.04 }}
                className="rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm space-y-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h4 className="text-sm font-extrabold text-[#0B222D]">{c.term}</h4>
                    <p className="text-[11px] font-mono text-slate-400">Ref: {c.reference_range}</p>
                  </div>
                  <span
                    className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${trendCfg.badge}`}
                  >
                    <TrendIcon className="h-3 w-3" />
                    <span>{lang === "ar" ? trendCfg.ar : trendCfg.en}</span>
                  </span>
                </div>

                {/* Old -> New Value Comparison Strip */}
                <div className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 tabular-nums">
                  <div className="text-center">
                    <span className="block text-[10px] font-semibold text-slate-400">
                      {lang === "ar" ? "الأقدم" : "Older"}
                    </span>
                    <span className="text-base font-bold text-slate-600">
                      {c.older_value} <span className="text-[10px] font-normal">{c.unit}</span>
                    </span>
                  </div>

                  <ArrowIcon className="h-4 w-4 text-[#0D9488] shrink-0" />

                  <div className="text-center">
                    <span className="block text-[10px] font-semibold text-slate-400">
                      {lang === "ar" ? "الأحدث" : "Newer"}
                    </span>
                    <span className="text-base font-extrabold text-[#0B222D]">
                      {c.newer_value} <span className="text-[10px] font-normal">{c.unit}</span>
                    </span>
                  </div>

                  <div className="rounded-lg bg-white border border-slate-200 px-2 py-1 text-center font-mono text-[11px] font-bold text-slate-700">
                    <div>
                      {c.delta >= 0 ? "+" : ""}
                      {c.delta}
                    </div>
                    <div className="text-[10px] text-slate-400">
                      ({c.percent_change >= 0 ? "+" : ""}
                      {c.percent_change}%)
                    </div>
                  </div>
                </div>

                <p className="text-xs text-slate-600 leading-relaxed">{c.plain_note}</p>
              </motion.div>
            );
          })}
        </div>
      )}

      {/* Targeted Follow-Up Questions for Doctor */}
      {result.questions_for_doctor.length > 0 && (
        <article className="rounded-3xl border border-slate-200/90 bg-white p-5 sm:p-6 shadow-sm space-y-3">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#0B222D] text-teal-300">
              <Stethoscope className="h-4 w-4" />
            </span>
            <h3 className="text-base font-extrabold text-[#0B222D]">
              {lang === "ar" ? "أسئلة متابعة مقترحة لطبيبك" : "Suggested Follow-Up Questions"}
            </h3>
          </div>
          <ul className="space-y-2 text-sm text-slate-700 leading-relaxed">
            {result.questions_for_doctor.map((q, i) => (
              <li key={i} className="ms-4 list-disc">
                {q}
              </li>
            ))}
          </ul>
          <p className="flex items-center gap-1.5 pt-2 text-xs text-slate-500">
            <ShieldCheck className="h-4 w-4 shrink-0 text-[#0D9488]" />
            <span>{result.disclaimer}</span>
          </p>
        </article>
      )}
    </motion.section>
  );
}
