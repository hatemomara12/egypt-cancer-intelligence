"use client";

import React, { useEffect, useState } from "react";
import { MapPin, Building2, ExternalLink, PhoneCall, Navigation, AlertCircle } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { fetchCenters, type CentersResponse } from "@/lib/api";
import { EGYPT_GOVERNORATES } from "@/lib/governorates";

const FACILITY_TYPES = [
  { key: "", ar: "جميع الجهات", en: "All Facility Types" },
  { key: "MOHP", ar: "حكومي (وزارة الصحة)", en: "Governmental (MOHP)" },
  { key: "University", ar: "مستشفى جامعي", en: "University Hospital" },
  { key: "NGO", ar: "مستشفى خيري / غير هادف للربح", en: "Charity / Non-Profit" },
  { key: "UHI", ar: "التأمين الصحي الشامل", en: "Universal Health Insurance" },
];

export default function CentersDirectoryPage() {
  const { lang } = useLanguage();
  const [governorate, setGovernorate] = useState("");
  const [facilityType, setFacilityType] = useState("");
  const [data, setData] = useState<CentersResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Honor `?gov=<Governorate>` deep links from Atlas "My Governorate" spotlight
  useEffect(() => {
    if (typeof window === "undefined") return;
    const govParam = new URLSearchParams(window.location.search).get("gov");
    if (govParam) {
      const matched = EGYPT_GOVERNORATES.find(
        (g) => g.en.toLowerCase() === govParam.trim().toLowerCase() || g.ar === govParam.trim()
      );
      if (matched) setGovernorate(matched.en);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchCenters({
          governorate: governorate || undefined,
          facility_type: facilityType || undefined,
          language: lang,
        });
        if (!cancelled) setData(res);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load centers");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [governorate, facilityType, lang]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <span className="mb-2 inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-[#F0FDFA] px-3 py-1 text-[11px] font-bold text-[#0F766E]">
            <MapPin className="h-3.5 w-3.5" />
            <span className="tabular-nums">
              {lang === "ar" ? "28 مركزاً موثّقاً مكانياً · 20 محافظة" : "28 Spatially Verified Hubs · 20 Governorates"}
            </span>
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-[#0F172A]">
            {lang === "ar" ? "دليل مراكز الأورام الموثّقة في مصر" : "Verified Egypt Oncology Centers Directory"}
          </h1>
          <p className="mt-1 text-sm text-[#475569]">
            {lang === "ar"
              ? "28 مركز أورام نشطاً موثّقاً مكانياً عبر 20 محافظة، مع تحديد تلقائي لأقرب مركز للمحافظات غير المغطاة."
              : "28 spatially verified active oncology centers across 20 governorates, with automatic nearest-hub guidance for underserved governorates."}
          </p>
        </div>

        {/* Compact Clinical Light Egypt Emergency Numbers Card */}
        <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-rose-200 bg-[#FFF1F2] px-4 py-2.5 text-xs shadow-sm">
          <PhoneCall className="h-4 w-4 text-[#E11D48]" />
          <span className="font-bold text-[#E11D48]">
            {lang === "ar" ? "طوارئ مصر:" : "Egypt Emergency:"}
          </span>
          <a href="tel:123" className="rounded-lg bg-[#E11D48] px-2.5 py-1 font-bold text-white tabular-nums hover:bg-rose-700">
            {lang === "ar" ? "الإسعاف 123" : "Ambulance 123"}
          </a>
          <a href="tel:105" className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-bold text-[#0F172A] tabular-nums hover:bg-slate-50">
            {lang === "ar" ? "وزارة الصحة 105" : "MOH 105"}
          </a>
        </div>
      </div>

      {/* Top Filter Bar */}
      <div className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600">
            {lang === "ar" ? "اختر المحافظة (27 محافظة)" : "Filter by Governorate (All 27)"}
          </label>
          <select
            value={governorate}
            onChange={(e) => setGovernorate(e.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-medium text-slate-800 focus:border-[#0D9488] focus:bg-white focus:outline-none"
          >
            <option value="">{lang === "ar" ? "جميع المحافظات" : "All Governorates"}</option>
            {EGYPT_GOVERNORATES.map((g) => (
              <option key={g.pcode} value={g.en}>
                {lang === "ar" ? g.ar : g.en}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600">
            {lang === "ar" ? "التبعية / نوع المركز" : "Facility Type / Affiliation"}
          </label>
          <select
            value={facilityType}
            onChange={(e) => setFacilityType(e.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-medium text-slate-800 focus:border-[#0D9488] focus:bg-white focus:outline-none"
          >
            {FACILITY_TYPES.map((ft) => (
              <option key={ft.key} value={ft.key}>
                {lang === "ar" ? ft.ar : ft.en}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-[#DC2626]">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Smart Nearest Fallback Card for 0-Center Governorates (e.g., Suez, South Sinai) */}
      {!loading && data?.nearest_fallback_center && (
        <div className="rounded-2xl border-2 border-teal-200 bg-teal-50/60 p-5 shadow-sm">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1.5">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-bold text-[#0D9488] border border-teal-200">
                <Navigation className="h-3.5 w-3.5" />
                <span>
                  {lang === "ar"
                    ? "أقرب مركز أورام موثّق لهذه المحافظة"
                    : "Nearest Verified Oncology Center (Cross-Governorate Hub)"}
                </span>
              </div>
              <h2 className="text-lg font-bold text-[#1E3A5F]">
                {lang === "ar"
                  ? data.nearest_fallback_center.name_ar
                  : data.nearest_fallback_center.name_en}
              </h2>
              <p className="text-xs sm:text-sm text-slate-700">
                {lang === "ar"
                  ? `لا يوجد مركز أورام عام موثّق داخل المحافظة المختارة؛ يُعد هذا المركز في محافظة ${data.nearest_fallback_center.governorate_ar} الأقرب جغرافياً لـ ${data.nearest_fallback_center.dominant_facility_pop_share_pct ?? ""}% من السكان (متوسط المسافة التقريبية ${data.nearest_fallback_center.pop_weighted_mean_dist_km ?? ""} كم).`
                  : `No verified local general center in this governorate; this hub in ${data.nearest_fallback_center.governorate_en} is the closest verified center for ${data.nearest_fallback_center.dominant_facility_pop_share_pct ?? ""}% of residents (approx. ${data.nearest_fallback_center.pop_weighted_mean_dist_km ?? ""} km straight-line mean).`}
              </p>
            </div>
            <a
              href={data.nearest_fallback_center.google_maps_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-[#0D9488] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#0F766E]"
            >
              <MapPin className="h-4 w-4" />
              <span>{lang === "ar" ? "افتح في خرائط جوجل" : "Open in Google Maps"}</span>
            </a>
          </div>
        </div>
      )}

      {/* Center Cards Grid */}
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div key={n} className="h-44 animate-pulse rounded-2xl border border-slate-200 bg-white" />
          ))}
        </div>
      ) : data && data.centers.length > 0 ? (
        <>
          <p className="text-xs font-medium text-slate-500">
            {lang === "ar"
              ? `يتم عرض ${data.matched_count} من أصل ${data.total_active_centers} مركزاً موثّقاً`
              : `Showing ${data.matched_count} of ${data.total_active_centers} verified active centers`}
          </p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.centers.map((c) => (
              <article
                key={c.facility_id}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm hover:border-teal-300 transition-colors"
              >
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#0D9488]">
                      <Building2 className="h-3 w-3" />
                      <span>{lang === "ar" ? c.affiliation_ar : c.affiliation_en}</span>
                    </span>
                    <span className="text-[11px] font-semibold text-slate-500">
                      {lang === "ar" ? c.governorate_ar : c.governorate_en}
                    </span>
                  </div>

                  <h3 className="text-base font-bold text-[#1E3A5F]">
                    {lang === "ar" ? c.name_ar : c.name_en}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {lang === "ar" ? c.name_en : c.name_ar}
                  </p>
                  <p className="text-xs font-medium text-slate-600">
                    {lang === "ar" ? c.patient_scope_ar : c.patient_scope_en}
                  </p>
                </div>

                <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
                  <a
                    href={c.google_maps_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#0D9488] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#0F766E]"
                  >
                    <MapPin className="h-3.5 w-3.5" />
                    <span>{lang === "ar" ? "افتح في خرائط جوجل" : "Open in Google Maps"}</span>
                  </a>
                  <a
                    href={c.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-[#1E3A5F]"
                  >
                    <span>{lang === "ar" ? "مصدر التوثيق" : "Source"}</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              </article>
            ))}
          </div>
        </>
      ) : !data?.nearest_fallback_center ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          {lang === "ar" ? "لا توجد مراكز مطابقة لمعايير البحث." : "No centers match the selected filters."}
        </div>
      ) : null}
    </div>
  );
}
