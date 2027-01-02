"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  FileSearch,
  ShieldCheck,
  Sparkles,
  Activity,
  CheckCircle2,
  Loader2,
  ScanLine,
} from "lucide-react";
import type { Language } from "@/lib/api";

interface Props {
  lang: Language;
  isFileUpload: boolean;
  previewUrl?: string | null;
  fileName?: string | null;
}

const STEPS = [
  {
    id: "extract",
    ar: "قراءة التقرير واستخراج النص",
    en: "Reading Report Text",
    arText: "تجهيز نص التقرير للتحليل",
    enText: "Preparing Report Text",
    icon: FileSearch,
  },
  {
    id: "pii",
    ar: "إخفاء البيانات الشخصية تلقائياً",
    en: "Hiding Personal Details Automatically",
    arText: "إخفاء البيانات الشخصية تلقائياً",
    enText: "Hiding Personal Details Automatically",
    icon: ShieldCheck,
  },
  {
    id: "simplify",
    ar: "تحليل القيم وتبسيط المصطلحات الطبية",
    en: "Simplifying Lab Values & Medical Terms",
    arText: "تحليل القيم وتبسيط المصطلحات الطبية",
    enText: "Simplifying Lab Values & Medical Terms",
    icon: Sparkles,
  },
  {
    id: "safety",
    ar: "فحص علامات الطوارئ والأمان الطبي",
    en: "Checking Urgent Warning Signs",
    arText: "فحص علامات الطوارئ والأمان الطبي",
    enText: "Checking Urgent Warning Signs",
    icon: Activity,
  },
];

export function AnalysisStepper({ lang, isFileUpload, previewUrl, fileName }: Props) {
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    setActiveIndex(0);
    const t1 = setTimeout(() => setActiveIndex(1), isFileUpload ? 700 : 320);
    const t2 = setTimeout(() => setActiveIndex(2), isFileUpload ? 1650 : 880);
    const t3 = setTimeout(() => setActiveIndex(3), isFileUpload ? 2900 : 1600);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      clearTimeout(t3);
    };
  }, [isFileUpload]);

  const progressPct = Math.min(95, ((activeIndex + 1) / STEPS.length) * 92);

  return (
    <motion.section
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.26, ease: "easeOut" }}
      className="mt-6 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm"
      aria-live="polite"
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#F0FDFA] text-[#0F766E] ring-1 ring-teal-600/15">
            <Loader2 className="h-5 w-5 animate-spin" />
          </span>
          <div>
            <h3 className="text-sm sm:text-base font-bold text-[#0F172A]">
              {lang === "ar"
                ? "جارٍ قراءة وتحليل تقريرك بأمان..."
                : "Reading and analyzing your report safely..."}
            </h3>
            <p className="text-xs text-slate-500">
              {lang === "ar"
                ? "خصوصية تامة — لا يتم حفظ أي ملفات أو نصوص بعد انتهاء التحليل"
                : "Private by design — no files or text are stored after analysis"}
            </p>
          </div>
        </div>
        <span className="rounded-full border border-teal-200 bg-[#F0FDFA] px-3 py-1 font-mono text-xs font-bold text-[#0F766E] tabular-nums">
          {activeIndex + 1} / {STEPS.length}
        </span>
      </div>

      {/* Smooth Progress Bar */}
      <div className="mb-5 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
        <motion.div
          className="h-full rounded-full bg-gradient-to-r from-[#0F766E] via-[#0D9488] to-[#059669]"
          initial={{ width: "14%" }}
          animate={{ width: `${progressPct}%` }}
          transition={{ duration: 0.4, ease: "easeInOut" }}
        />
      </div>

      <div className={`grid gap-5 ${previewUrl ? "md:grid-cols-12 md:items-center" : ""}`}>
        {/* Dark PACS Viewer Inset ONLY when actively laser-scanning an uploaded image */}
        {previewUrl && (
          <div className="md:col-span-5">
            <div className="relative overflow-hidden rounded-xl border border-slate-800 bg-slate-950 p-2 shadow-sm">
              <span className="pointer-events-none absolute top-2 start-2 z-20 h-3.5 w-3.5 border-t-2 border-s-2 border-cyan-400" />
              <span className="pointer-events-none absolute top-2 end-2 z-20 h-3.5 w-3.5 border-t-2 border-e-2 border-cyan-400" />
              <span className="pointer-events-none absolute bottom-2 start-2 z-20 h-3.5 w-3.5 border-b-2 border-s-2 border-cyan-400" />
              <span className="pointer-events-none absolute bottom-2 end-2 z-20 h-3.5 w-3.5 border-b-2 border-e-2 border-cyan-400" />

              <div className="relative h-48 w-full overflow-hidden rounded-lg bg-slate-950">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={previewUrl}
                  alt={fileName || "Uploaded medical report preview"}
                  className="h-full w-full object-contain opacity-85"
                />
                <div
                  aria-hidden="true"
                  className="pacs-laser-beam pointer-events-none absolute inset-x-0 z-10 h-1 bg-cyan-300 shadow-[0_0_16px_3px_rgba(34,211,238,0.85)]"
                />
              </div>

              <div className="mt-2 flex items-center justify-between px-1 text-[10px] font-mono text-cyan-300/85">
                <span className="inline-flex items-center gap-1 truncate max-w-[70%]">
                  <ScanLine className="h-3 w-3 shrink-0" />
                  <span className="truncate">{fileName || "REPORT_SCAN"}</span>
                </span>
                <span className="text-emerald-300">{lang === "ar" ? "جارٍ القراءة" : "SCANNING"}</span>
              </div>
            </div>
          </div>
        )}

        {/* Clean Light 4-Stage Pipeline */}
        <div className={previewUrl ? "md:col-span-7 space-y-2.5" : "grid gap-2.5 sm:grid-cols-2"}>
          {STEPS.map((step, idx) => {
            const Icon = step.icon;
            const isDone = idx < activeIndex;
            const isActive = idx === activeIndex;
            const label = isFileUpload
              ? lang === "ar"
                ? step.ar
                : step.en
              : lang === "ar"
                ? step.arText
                : step.enText;

            return (
              <motion.div
                key={step.id}
                initial={{ opacity: 0.55, y: 4 }}
                animate={{ opacity: isDone || isActive ? 1 : 0.55, y: 0 }}
                transition={{ duration: 0.22 }}
                className={`flex items-center gap-3 rounded-xl border px-3.5 py-3 transition-colors ${
                  isDone
                    ? "border-emerald-200 bg-[#ECFDF5]"
                    : isActive
                      ? "border-teal-300 bg-[#F0FDFA] shadow-sm"
                      : "border-slate-100 bg-slate-50/70"
                }`}
              >
                <span
                  className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                    isDone
                      ? "bg-[#059669] text-white"
                      : isActive
                        ? "bg-[#0F766E] text-white"
                        : "bg-white text-slate-400 border border-slate-200"
                  }`}
                >
                  {isDone ? (
                    <CheckCircle2 className="h-4 w-4" />
                  ) : (
                    <Icon className={`h-4 w-4 ${isActive ? "animate-pulse" : ""}`} />
                  )}
                </span>
                <span
                  className={`text-xs font-semibold leading-snug ${
                    isDone
                      ? "text-emerald-900"
                      : isActive
                        ? "text-[#0F172A]"
                        : "text-slate-500"
                  }`}
                >
                  {label}
                </span>
              </motion.div>
            );
          })}
        </div>
      </div>
    </motion.section>
  );
}
