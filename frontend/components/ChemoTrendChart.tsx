"use client";

import React, { useMemo, useState } from "react";
import { motion } from "framer-motion";
import { Thermometer, Activity } from "lucide-react";
import type { Language } from "@/lib/api";
import type { TrackerLogEntry } from "@/lib/supabase";

interface Props {
  entries: TrackerLogEntry[];
  lang: Language;
}

export function ChemoTrendChart({ entries, lang }: Props) {
  const [activeIdx, setActiveIdx] = useState<number | null>(null);

  // Chronological order (oldest -> newest) of up to the 10 most recent entries
  const points = useMemo(() => {
    const recent = entries.slice(0, 10).reverse();
    return recent.map((entry, index) => {
      const hasSevere = entry.symptoms.some((s) => s.severity === "severe");
      const hasModerate = entry.symptoms.some((s) => s.severity === "moderate");
      const maxSev = hasSevere ? "severe" : hasModerate ? "moderate" : entry.symptoms.length > 0 ? "mild" : "none";
      return {
        index,
        entry,
        temp: entry.temperature_c,
        symptomCount: entry.symptoms.length,
        maxSev,
      };
    });
  }, [entries]);

  const tempPoints = points.filter((p) => p.temp !== null);
  if (entries.length === 0) return null;

  const width = 620;
  const height = 190;
  const padL = 44;
  const padR = 24;
  const padT = 22;
  const padB = 34;

  const temps = tempPoints.map((p) => p.temp as number);
  const minY = Math.min(35.8, ...(temps.length ? temps : [36.5])) - 0.2;
  const maxY = Math.max(38.6, ...(temps.length ? temps : [38.2])) + 0.2;

  const xFor = (i: number) => {
    if (points.length <= 1) return padL + (width - padL - padR) / 2;
    return padL + (i / (points.length - 1)) * (width - padL - padR);
  };
  const yFor = (t: number) => {
    const ratio = (t - minY) / Math.max(0.5, maxY - minY);
    return height - padB - ratio * (height - padT - padB);
  };

  const feverY = yFor(38.0);
  const pathD = tempPoints
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${xFor(p.index).toFixed(1)} ${yFor(p.temp as number).toFixed(1)}`)
    .join(" ");

  const focused = activeIdx !== null ? points[activeIdx] : points[points.length - 1];

  return (
    <motion.section
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="rounded-3xl border border-slate-200/90 bg-white p-5 sm:p-6 shadow-sm space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-teal-50 text-[#0D9488]">
            <Thermometer className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-sm sm:text-base font-bold text-[#1E3A5F]">
              {lang === "ar"
                ? "مؤشر الحرارة اليومية وحدّ الطوارئ (38.0°C)"
                : "Temperature Trend & 38.0°C Fever Threshold"}
            </h2>
            <p className="text-xs text-slate-500">
              {lang === "ar"
                ? `آخر ${points.length} تسجيلات · اضغط على أي نقطة لعرض تفاصيل اليوم`
                : `Last ${points.length} log(s) · Tap any point to inspect daily details`}
            </p>
          </div>
        </div>

        <span className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-2.5 py-1 text-[11px] font-bold text-[#DC2626]">
          <span className="h-1.5 w-3 border-t-2 border-dashed border-[#DC2626]" />
          <span>{lang === "ar" ? "خط الحمى الطارئة 38.0°C" : "38.0°C Red-Flag Line"}</span>
        </span>
      </div>

      {/* Responsive Clean SVG Chart (LTR coordinates for clinical precision) */}
      <div className="w-full overflow-x-auto" dir="ltr">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-48 w-full min-w-[320px]"
          role="img"
          aria-label="Chemotherapy daily temperature trend"
        >
          {/* Reference Gridlines */}
          {[36.5, 37.0, 37.5, 38.0, 38.5].map((tick) => {
            if (tick < minY || tick > maxY) return null;
            const y = yFor(tick);
            const isFever = tick === 38.0;
            return (
              <g key={tick}>
                <line
                  x1={padL}
                  x2={width - padR}
                  y1={y}
                  y2={y}
                  stroke={isFever ? "#DC2626" : "#E2E8F0"}
                  strokeWidth={isFever ? 1.8 : 1}
                  strokeDasharray={isFever ? "6 4" : undefined}
                />
                <text
                  x={padL - 8}
                  y={y + 3.5}
                  textAnchor="end"
                  fontSize="10"
                  fontWeight={isFever ? "700" : "500"}
                  fill={isFever ? "#DC2626" : "#64748B"}
                >
                  {tick.toFixed(1)}°
                </text>
              </g>
            );
          })}

          {/* Soft Danger Shading Above 38.0°C */}
          <rect
            x={padL}
            y={padT}
            width={width - padL - padR}
            height={Math.max(0, feverY - padT)}
            fill="#FEF2F2"
            opacity="0.55"
          />

          {/* Animated Temperature Polyline */}
          {tempPoints.length >= 2 && (
            <motion.path
              d={pathD}
              fill="none"
              stroke="#0D9488"
              strokeWidth="2.6"
              strokeLinecap="round"
              strokeLinejoin="round"
              initial={{ pathLength: 0, opacity: 0.4 }}
              animate={{ pathLength: 1, opacity: 1 }}
              transition={{ duration: 0.65, ease: "easeOut" }}
            />
          )}

          {/* Data Points & X-Axis Dates */}
          {points.map((p) => {
            const cx = xFor(p.index);
            const cy = p.temp !== null ? yFor(p.temp) : null;
            const isRed = p.temp !== null && p.temp >= 38.0;
            const isAmber = p.temp !== null && p.temp >= 37.5 && p.temp < 38.0;
            const isFocused = focused?.index === p.index;
            const dotColor = isRed ? "#DC2626" : isAmber ? "#D97706" : "#0D9488";

            return (
              <g
                key={`${p.entry.source ?? "local"}-${p.entry.id}`}
                onMouseEnter={() => setActiveIdx(p.index)}
                onClick={() => setActiveIdx(p.index)}
                className="cursor-pointer"
              >
                {cy !== null && (
                  <>
                    {isFocused && (
                      <circle cx={cx} cy={cy} r={10} fill={dotColor} opacity={0.16} />
                    )}
                    <circle
                      cx={cx}
                      cy={cy}
                      r={isFocused ? 5.5 : 4.5}
                      fill={dotColor}
                      stroke="#FFFFFF"
                      strokeWidth="2"
                    />
                  </>
                )}
                <text
                  x={cx}
                  y={height - 10}
                  textAnchor="middle"
                  fontSize="9.5"
                  fontWeight={isFocused ? "700" : "500"}
                  fill={isFocused ? "#1E3A5F" : "#64748B"}
                >
                  {p.entry.date.slice(5)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Interactive Daily Symptom Count & Severity Strip */}
      {focused && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-100 bg-slate-50/80 px-3.5 py-2.5 text-xs">
          <div className="flex items-center gap-2 font-semibold text-[#1E3A5F]">
            <Activity className="h-3.5 w-3.5 text-[#0D9488]" />
            <span>{focused.entry.date}</span>
            <span className="text-slate-400">·</span>
            <span>
              {lang === "ar"
                ? `الدورة ${focused.entry.cycle_number} (يوم ${focused.entry.days_since_session})`
                : `Cycle ${focused.entry.cycle_number} (Day ${focused.entry.days_since_session})`}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {focused.temp !== null && (
              <span
                className={`rounded-full px-2.5 py-0.5 font-mono font-bold ${
                  focused.temp >= 38.0
                    ? "bg-[#DC2626] text-white"
                    : focused.temp >= 37.5
                      ? "bg-amber-100 text-[#D97706]"
                      : "bg-teal-50 text-[#0D9488]"
                }`}
              >
                {focused.temp.toFixed(1)}°C
              </span>
            )}
            <span
              className={`rounded-full px-2.5 py-0.5 font-semibold ${
                focused.maxSev === "severe"
                  ? "bg-red-100 text-[#DC2626]"
                  : focused.maxSev === "moderate"
                    ? "bg-amber-100 text-[#D97706]"
                    : "bg-white border border-slate-200 text-slate-600"
              }`}
            >
              {lang === "ar"
                ? `${focused.symptomCount} أعراض مسجلة`
                : `${focused.symptomCount} symptom(s) logged`}
            </span>
          </div>
        </div>
      )}
    </motion.section>
  );
}
