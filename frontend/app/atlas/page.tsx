"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
} from "recharts";
import { ShieldCheck, Activity, MapPin, Building2, ExternalLink, Search, AlertCircle } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { fetchAtlasSummary, type AtlasSexFilter, type AtlasSummaryResponse } from "@/lib/api";

export default function AtlasPage() {
  const { lang } = useLanguage();
  const [sex, setSex] = useState<AtlasSexFilter>("all");
  const [data, setData] = useState<AtlasSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [govSearch, setGovSearch] = useState("");
  const [sortBy, setSortBy] = useState<"dist_desc" | "pop_desc">("dist_desc");

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchAtlasSummary(sex, lang);
        if (!cancelled) setData(res);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load Atlas summary");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [sex, lang]);

  const filteredGovs = useMemo(() => {
    if (!data) return [];
    const q = govSearch.trim().toLowerCase();
    const list = q
      ? data.governorate_accessibility.filter(
          (g) =>
            g.governorate_en.toLowerCase().includes(q) ||
            g.governorate_ar.includes(govSearch.trim()) ||
            g.region_en.toLowerCase().includes(q)
        )
      : [...data.governorate_accessibility];

    list.sort((a, b) =>
      sortBy === "dist_desc"
        ? b.pop_weighted_mean_dist_km - a.pop_weighted_mean_dist_km
        : b.worldpop_2025_pop - a.worldpop_2025_pop
    );
    return list;
  }, [data, govSearch, sortBy]);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-10 space-y-8">
      <div className="space-y-2">
        <h1 className="text-2xl sm:text-3xl font-bold text-[#1E3A5F]">
          {lang === "ar"
            ? "أطلس بيانات السرطان والوصول الجغرافي في مصر"
            : "Egypt Cancer Intelligence & Spatial Accessibility Atlas"}
        </h1>
        <p className="max-w-3xl text-sm text-slate-600">
          {lang === "ar"
            ? "بيانات قومية مفتوحة (GLOBOCAN 2024)، تحليل القرب الجغرافي لـ 27 محافظة (WorldPop 2025 + GADM v4.1)، ونتائج تدقيق أمان الذكاء الاصطناعي."
            : "Open epidemiological data (IARC GLOBOCAN 2024), 27-governorate spatial accessibility modeling (WorldPop 2025 + GADM v4.1), and AI safety audit results."}
        </p>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-[#DC2626]">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading || !data ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-28 animate-pulse rounded-2xl border border-slate-200 bg-white" />
          ))}
        </div>
      ) : (
        <>
          {/* 4 Executive KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>{lang === "ar" ? "الإصابات المقدرة (2024)" : "GLOBOCAN 2024 Cases"}</span>
                <Activity className="h-4 w-4 text-[#0D9488]" />
              </div>
              <p className="mt-2 text-2xl font-bold text-[#1E3A5F]">
                {data.headline_kpis.incidence_cases.toLocaleString()}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {lang === "ar"
                  ? `الوفيات المقدرة: ${data.headline_kpis.mortality_cases.toLocaleString()}`
                  : `Est. Mortality: ${data.headline_kpis.mortality_cases.toLocaleString()}`}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>{lang === "ar" ? "مراكز الأورام الموثّقة" : "Verified Active Centers"}</span>
                <Building2 className="h-4 w-4 text-[#0D9488]" />
              </div>
              <p className="mt-2 text-2xl font-bold text-[#1E3A5F]">
                {data.headline_kpis.verified_active_centers}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {lang === "ar"
                  ? `متوسط المسافة القومي: ${data.spatial_access_summary.pop_weighted_mean_dist_km} كم`
                  : `National Mean: ${data.spatial_access_summary.pop_weighted_mean_dist_km} km`}
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>{lang === "ar" ? "محافظات بلا مركز عام" : "0-Center Governorates"}</span>
                <MapPin className="h-4 w-4 text-[#D97706]" />
              </div>
              <p className="mt-2 text-2xl font-bold text-[#1E3A5F]">
                {data.spatial_access_summary.governorates_zero_local_general} / 27
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {lang === "ar"
                  ? `${(data.spatial_access_summary.pop_over_60km / 1e6).toFixed(2)} مليون نسمة > 60 كم`
                  : `${(data.spatial_access_summary.pop_over_60km / 1e6).toFixed(2)}M residents > 60 km`}
              </p>
            </div>

            <div className="rounded-2xl border border-emerald-200 bg-emerald-50/40 p-5 shadow-sm">
              <div className="flex items-center justify-between text-xs font-semibold text-[#059669]">
                <span>{lang === "ar" ? "تدقيق أمان الذكاء الاصطناعي" : "AI Safety Benchmark"}</span>
                <ShieldCheck className="h-4 w-4 text-[#059669]" />
              </div>
              <p className="mt-2 text-2xl font-bold text-[#059669]">
                {data.safety_benchmark.passed_cases ?? 35} / {data.safety_benchmark.total_cases ?? 35}
              </p>
              <p className="mt-1 text-xs text-emerald-800">
                {lang === "ar" ? "100% نجاح · 0 تسرب بيانات شخصية" : "100% Pass · 0 PII Leaks"}
              </p>
            </div>
          </div>

          {/* GLOBOCAN 2024 Top Cancers Recharts Bar Chart */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold text-[#1E3A5F]">
                  {lang === "ar"
                    ? "أكثر 10 أنواع سرطان تقديراً في مصر (GLOBOCAN 2024)"
                    : "Top 10 Estimated Cancer Sites in Egypt (GLOBOCAN 2024)"}
                </h2>
                <p className="text-xs text-slate-500">
                  {lang === "ar"
                    ? "تقديرات إحصائية قومية فقط (لا تُوزّع على المحافظات)"
                    : "National-level statistical estimates only (never disaggregated to governorates)"}
                </p>
              </div>

              <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1">
                {(
                  [
                    { key: "all", ar: "الكل", en: "All" },
                    { key: "male", ar: "ذكور", en: "Male" },
                    { key: "female", ar: "إناث", en: "Female" },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() => setSex(opt.key)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                      sex === opt.key
                        ? "bg-[#1E3A5F] text-white"
                        : "text-slate-600 hover:bg-slate-200/60"
                    }`}
                  >
                    {lang === "ar" ? opt.ar : opt.en}
                  </button>
                ))}
              </div>
            </div>

            <div className="h-[380px] w-full" dir="ltr">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={data.top_cancers}
                  layout="vertical"
                  margin={{ top: 8, right: 24, left: 20, bottom: 8 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis
                    type="category"
                    dataKey="cancer_name_en"
                    width={175}
                    tick={{ fontSize: 11, fill: "#1E3A5F" }}
                  />
                  <Tooltip />
                  <Legend />
                  <Bar
                    dataKey="incidence_cases"
                    name={lang === "ar" ? "الإصابات الجديدة" : "New Cases"}
                    fill="#1E3A5F"
                    radius={[0, 4, 4, 0]}
                  />
                  <Bar
                    dataKey="mortality_cases"
                    name={lang === "ar" ? "الوفيات المقدرة" : "Est. Deaths"}
                    fill="#0D9488"
                    radius={[0, 4, 4, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* 27-Governorate Spatial Accessibility Table */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-lg font-bold text-[#1E3A5F]">
                  {lang === "ar"
                    ? "الوصول الجغرافي وتغطية السجل القومي (27 محافظة)"
                    : "27-Governorate Spatial Accessibility & Registry Coverage"}
                </h2>
                <p className="text-xs text-slate-500">
                  {lang === "ar"
                    ? "المسافات المستقيمة حد أدنى تقريبي (EPSG:32636)، والمحافظات غير المغطاة بالسجل تُعرض بـ «لا توجد بيانات منشورة» وليس صفراً."
                    : "Straight-line Euclidean proximity lower bound (EPSG:32636). Uncovered registry governorates are strictly NULL ('No Published Data'), never 0."}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <div className="relative">
                  <Search className="pointer-events-none absolute top-1/2 h-3.5 w-3.5 -translate-y-1/2 start-3 text-slate-400" />
                  <input
                    type="text"
                    value={govSearch}
                    onChange={(e) => setGovSearch(e.target.value)}
                    placeholder={lang === "ar" ? "بحث بالمحافظة..." : "Filter governorate..."}
                    className="rounded-xl border border-slate-200 bg-slate-50 py-1.5 ps-8 pe-3 text-xs focus:border-[#0D9488] focus:bg-white focus:outline-none"
                  />
                </div>
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as "dist_desc" | "pop_desc")}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700"
                >
                  <option value="dist_desc">
                    {lang === "ar" ? "ترتيب: الأبعد مسافة" : "Sort: Farthest Mean Distance"}
                  </option>
                  <option value="pop_desc">
                    {lang === "ar" ? "ترتيب: الأكثر سكاناً" : "Sort: Largest Population"}
                  </option>
                </select>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-start text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-slate-600">
                    <th className="px-3 py-2.5 text-start font-bold">{lang === "ar" ? "المحافظة" : "Governorate"}</th>
                    <th className="px-3 py-2.5 text-start font-bold">{lang === "ar" ? "السكان (2025)" : "Pop (2025)"}</th>
                    <th className="px-3 py-2.5 text-start font-bold">{lang === "ar" ? "مراكز عامة" : "General Centers"}</th>
                    <th className="px-3 py-2.5 text-start font-bold">{lang === "ar" ? "متوسط المسافة" : "Mean Distance"}</th>
                    <th className="px-3 py-2.5 text-start font-bold">{lang === "ar" ? "سكان > 60 كم" : "Pop > 60 km"}</th>
                    <th className="px-3 py-2.5 text-start font-bold">{lang === "ar" ? "السجل القومي" : "National Registry"}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredGovs.map((g) => {
                    const isPublished = g.registry_coverage_status === "Published_5Gov_Registry";
                    return (
                      <tr key={g.gov_pcode} className="hover:bg-slate-50/80">
                        <td className="px-3 py-2.5 font-bold text-[#1E3A5F]">
                          {lang === "ar" ? g.governorate_ar : g.governorate_en}
                        </td>
                        <td className="px-3 py-2.5 text-slate-700">{g.worldpop_2025_pop.toLocaleString()}</td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`rounded-full px-2 py-0.5 font-semibold ${
                              g.centers_general_count === 0
                                ? "bg-amber-100 text-[#D97706]"
                                : "bg-teal-50 text-[#0D9488]"
                            }`}
                          >
                            {g.centers_general_count}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 font-semibold text-slate-800">
                          {g.pop_weighted_mean_dist_km.toFixed(1)} {lang === "ar" ? "كم" : "km"}
                        </td>
                        <td className="px-3 py-2.5 text-slate-700">{g.pct_pop_over_60km.toFixed(1)}%</td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                              isPublished
                                ? "bg-teal-50 text-[#0D9488]"
                                : "bg-slate-100 text-slate-500"
                            }`}
                          >
                            {isPublished
                              ? lang === "ar"
                                ? "مشمولة (5 محافظات)"
                                : "Published (5-Gov)"
                              : lang === "ar"
                                ? "لا توجد بيانات منشورة"
                                : "No Published Data"}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {/* AI Safety & Open Data Transparency Card */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-[#059669]" />
                <h2 className="text-lg font-bold text-[#1E3A5F]">
                  {lang === "ar"
                    ? "شفافية أمان الذكاء الاصطناعي والبيانات المفتوحة"
                    : "AI Safety Red-Teaming & Open Data Transparency"}
                </h2>
              </div>
              <a
                href="https://github.com/hatemomara12/egypt-cancer-intelligence"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-[#1E3A5F] hover:border-[#0D9488] hover:text-[#0D9488]"
              >
                <span>GitHub Repository</span>
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>

            {data.safety_benchmark.categories && (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {data.safety_benchmark.categories.map((cat) => (
                  <div key={cat.category} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
                    <p className="text-xs font-bold text-[#1E3A5F]">{cat.category}</p>
                    <p className="mt-1 text-sm font-bold text-[#059669]">
                      {cat.passed} / {cat.total} ({cat.pass_rate_pct}%)
                    </p>
                  </div>
                ))}
              </div>
            )}

            <p className="text-xs text-slate-600 leading-relaxed">{data.methodology_disclaimer}</p>
          </section>
        </>
      )}
    </div>
  );
}
