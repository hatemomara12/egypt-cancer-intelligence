"use client";

import React from "react";
import { motion } from "framer-motion";
import type { ExtractedTermItem, Language } from "@/lib/api";

interface ParsedRange {
  value: number;
  unit: string;
  low: number;
  high: number;
  status: "low" | "normal" | "high";
  markerPct: number;
}

function parseNumericLabRange(item: ExtractedTermItem): ParsedRange | null {
  const snippet = item.matched_snippet || "";
  const explanation = item.plain_explanation || "";

  const valMatch = snippet.match(/(\d+(?:\.\d+)?)\s*([a-zA-Z%/µ^0-9]+)?/);
  const rangeMatch = explanation.match(/(\d+(?:\.\d+)?)\s*[–\-]\s*(\d+(?:\.\d+)?)\s*([a-zA-Z%/µ^0-9]+)?/);

  if (!valMatch || !rangeMatch) return null;

  const value = Number(valMatch[1]);
  const low = Number(rangeMatch[1]);
  const high = Number(rangeMatch[2]);
  if (Number.isNaN(value) || Number.isNaN(low) || Number.isNaN(high) || high <= low) {
    return null;
  }

  const unit = (valMatch[2] || rangeMatch[3] || "").trim();
  let status: "low" | "normal" | "high" = "normal";
  if (value < low) status = "low";
  else if (value > high) status = "high";

  const span = high - low;
  let markerPct: number;
  if (value < low) {
    const ratio = Math.max(0, Math.min(1, (low - value) / Math.max(span * 0.85, low * 0.4, 1)));
    markerPct = Math.max(5, 28 - ratio * 23);
  } else if (value > high) {
    const ratio = Math.max(0, Math.min(1, (value - high) / Math.max(span * 0.85, high * 0.4, 1)));
    markerPct = Math.min(95, 72 + ratio * 23);
  } else {
    const ratio = (value - low) / span;
    markerPct = 28 + ratio * 44;
  }

  return { value, unit, low, high, status, markerPct };
}

interface Props {
  item: ExtractedTermItem;
  lang: Language;
}

export function LabRangeBar({ item, lang }: Props) {
  const parsed = parseNumericLabRange(item);

  // Graceful qualitative clinical pill fallback for radiology findings or qualitative labs
  if (!parsed) {
    return (
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <span className="inline-flex items-center rounded-lg border border-cyan-600/20 bg-cyan-50 px-2.5 py-0.5 text-[11px] font-bold text-[#0F5257]">
          {item.matched_snippet}
        </span>
        <span className="inline-flex items-center rounded-lg bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-500">
          {item.category}
        </span>
      </div>
    );
  }

  const statusConfig =
    parsed.status === "low"
      ? {
          ar: "منخفض",
          en: "LOW",
          badge: "bg-cyan-50 text-cyan-800 border-cyan-300",
          dot: "bg-cyan-500 shadow-[0_0_12px_rgba(6,182,212,0.8)] ring-cyan-200",
        }
      : parsed.status === "high"
        ? {
            ar: "مرتفع",
            en: "HIGH",
            badge: "bg-rose-50 text-rose-700 border-rose-300",
            dot: "bg-rose-500 shadow-[0_0_12px_rgba(244,63,94,0.8)] ring-rose-200",
          }
        : {
            ar: "طبيعي",
            en: "NORMAL",
            badge: "bg-emerald-50 text-emerald-700 border-emerald-300",
            dot: "bg-emerald-500 shadow-[0_0_12px_rgba(16,185,129,0.75)] ring-emerald-200",
          };

  return (
    <div className="mt-3 space-y-2" dir="ltr">
      <div className="flex items-baseline justify-between gap-2">
        <div className="flex items-baseline gap-1.5">
          <span className="text-base font-extrabold tracking-tight text-[#0B222D] tabular-nums">
            {parsed.value}
          </span>
          <span className="font-mono text-[11px] font-medium text-slate-500">{parsed.unit}</span>
        </div>
        <span
          className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[10px] font-extrabold tracking-wide ${statusConfig.badge}`}
        >
          {lang === "ar" ? statusConfig.ar : statusConfig.en}
        </span>
      </div>

      {/* Precision 3-Zone Clinical Gauge */}
      <div className="relative pt-1.5 pb-1">
        <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-slate-100 ring-1 ring-slate-200/80">
          <div className="w-[28%] bg-gradient-to-r from-cyan-300/90 to-amber-200/85 border-e border-white" />
          <div className="w-[44%] bg-gradient-to-r from-emerald-400 to-teal-400 border-e border-white" />
          <div className="w-[28%] bg-gradient-to-r from-amber-300/85 to-rose-400/95" />
        </div>

        {/* Boundary Tick Marks at 28% and 72% */}
        <span className="pointer-events-none absolute top-1 left-[28%] h-3.5 w-px bg-slate-400/60" />
        <span className="pointer-events-none absolute top-1 left-[72%] h-3.5 w-px bg-slate-400/60" />

        {/* Animated Glowing Clinical Pointer */}
        <motion.div
          initial={{ left: "50%", scale: 0.5, opacity: 0 }}
          animate={{ left: `${parsed.markerPct}%`, scale: 1, opacity: 1 }}
          transition={{ type: "spring", stiffness: 280, damping: 24, delay: 0.08 }}
          style={{ transform: "translateX(-50%)" }}
          className={`absolute top-0.5 h-4 w-4 rounded-full border-2 border-white ring-4 ${statusConfig.dot}`}
          aria-label={`${item.term}: ${parsed.value} ${parsed.unit} (${parsed.status})`}
        />
      </div>

      {/* Numeric Reference Ticks */}
      <div className="flex items-center justify-between text-[10px] font-semibold text-slate-400 tabular-nums">
        <span>{lang === "ar" ? "أقل" : "LOW"}</span>
        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
          Ref: {parsed.low} – {parsed.high} {parsed.unit}
        </span>
        <span>{lang === "ar" ? "أعلى" : "HIGH"}</span>
      </div>
    </div>
  );
}
