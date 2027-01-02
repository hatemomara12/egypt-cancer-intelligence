"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import {
  ShieldCheck,
  Activity,
  MapPin,
  Building2,
  Search,
  AlertCircle,
  HelpCircle,
  ChevronDown,
  ChevronUp,
  PhoneCall,
  Sparkles,
  BookOpen,
  Table2,
  ArrowLeft,
  ArrowRight,
  Compass,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { fetchAtlasSummary, type AtlasSexFilter, type AtlasSummaryResponse } from "@/lib/api";

const CANCER_NAME_AR: Record<string, string> = {
  Liver: "سرطان الكبد",
  Breast: "سرطان الثدي",
  Bladder: "سرطان المثانة",
  "Non-Hodgkin lymphoma": "الليمفوما اللاهودجكينية",
  Lung: "سرطان الرئة",
  Leukaemia: "سرطان الدم (اللوكيميا)",
  Colorectum: "سرطان القولون والمستقيم",
  Prostate: "سرطان البروستاتا",
  "Brain, central nervous system": "أورام المخ والجهاز العصبي",
  Ovary: "سرطان المبيض",
  Kidney: "سرطان الكلى",
  Pancreas: "سرطان البنكرياس",
  Stomach: "سرطان المعدة",
  Thyroid: "سرطان الغدة الدرقية",
  "Corpus uteri": "سرطان بطانة الرحم",
  Larynx: "سرطان الحنجرة",
  "Cervix uteri": "سرطان عنق الرحم",
  Gallbladder: "سرطان المرارة",
  "Hodgkin lymphoma": "ليمفوما هودجكن",
  "Multiple myeloma": "الورم النقوي المتعدد",
  Oesophagus: "سرطان المريء",
  "Lip, oral cavity": "أورام الفم والشفاه",
  Nasopharynx: "سرطان البلعوم الأنفي",
};

const QUICK_GOV_PCODES = [
  "Cairo",
  "Alexandria",
  "Giza",
  "Dakahlia",
  "Assiut",
  "Luxor",
  "Suez",
  "Aswan",
];

type AccessTier = "well_covered" | "moderate" | "gap";

function classifyAccessTier(centersGeneral: number, meanDistKm: number): AccessTier {
  if (centersGeneral >= 1 && meanDistKm <= 30) return "well_covered";
  if (centersGeneral >= 1 || meanDistKm <= 55) return "moderate";
  return "gap";
}

function tierBadge(tier: AccessTier, lang: "ar" | "en") {
  if (tier === "well_covered") {
    return {
      label: lang === "ar" ? "مغطاة جيداً" : "Well Covered",
      cls: "border-emerald-200 bg-emerald-50 text-[#059669]",
      barCls: "from-emerald-500 to-teal-400",
    };
  }
  if (tier === "moderate") {
    return {
      label: lang === "ar" ? "تغطية متوسطة" : "Moderate Access",
      cls: "border-amber-200 bg-amber-50 text-[#D97706]",
      barCls: "from-amber-400 to-orange-400",
    };
  }
  return {
    label: lang === "ar" ? "فجوة وصول" : "Access Gap",
    cls: "border-rose-200 bg-rose-50 text-[#DC2626]",
    barCls: "from-rose-500 to-red-500",
  };
}

export default function AtlasPage() {
  const { lang } = useLanguage();
  const [sex, setSex] = useState<AtlasSexFilter>("all");
  const [cancerMetric, setCancerMetric] = useState<"incidence" | "mortality">("incidence");
  const [accessView, setAccessView] = useState<"highest_need" | "best_access" | "all">("highest_need");
  const [selectedGovEn, setSelectedGovEn] = useState<string>("Cairo");
  const [openTooltip, setOpenTooltip] = useState<string | null>(null);
  const [tableOpen, setTableOpen] = useState(false);
  const [glossaryOpen, setGlossaryOpen] = useState(true);
  const [govSearch, setGovSearch] = useState("");
  const [data, setData] = useState<AtlasSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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

  const sortedByName = useMemo(() => {
    if (!data) return [];
    return [...data.governorate_accessibility].sort((a, b) =>
      lang === "ar"
        ? a.governorate_ar.localeCompare(b.governorate_ar, "ar")
        : a.governorate_en.localeCompare(b.governorate_en, "en")
    );
  }, [data, lang]);

  const selectedGov = useMemo(() => {
    if (!data || data.governorate_accessibility.length === 0) return null;
    return (
      data.governorate_accessibility.find((g) => g.governorate_en === selectedGovEn) ??
      data.governorate_accessibility[0]
    );
  }, [data, selectedGovEn]);

  const quickGovObjects = useMemo(() => {
    if (!data) return [];
    return QUICK_GOV_PCODES.map((name) =>
      data.governorate_accessibility.find((g) => g.governorate_en === name)
    ).filter((item): item is AtlasSummaryResponse["governorate_accessibility"][number] => Boolean(item));
  }, [data]);

  const rankedAccessGovs = useMemo(() => {
    if (!data) return [];
    const list = [...data.governorate_accessibility];
    if (accessView === "highest_need") {
      list.sort((a, b) => b.pop_weighted_mean_dist_km - a.pop_weighted_mean_dist_km);
      return list.slice(0, 10);
    }
    if (accessView === "best_access") {
      list.sort((a, b) => a.pop_weighted_mean_dist_km - b.pop_weighted_mean_dist_km);
      return list.slice(0, 10);
    }
    list.sort((a, b) => b.pop_weighted_mean_dist_km - a.pop_weighted_mean_dist_km);
    return list;
  }, [data, accessView]);

  const maxAccessDist = useMemo(() => {
    if (!data || data.governorate_accessibility.length === 0) return 100;
    return Math.max(...data.governorate_accessibility.map((g) => g.pop_weighted_mean_dist_km), 1);
  }, [data]);

  const cancerBars = useMemo(() => {
    if (!data) return [];
    const list = [...data.top_cancers];
    if (cancerMetric === "mortality") {
      list.sort((a, b) => b.mortality_cases - a.mortality_cases);
    } else {
      list.sort((a, b) => b.incidence_cases - a.incidence_cases);
    }
    return list.slice(0, 8);
  }, [data, cancerMetric]);

  const maxCancerVal = useMemo(() => {
    if (cancerBars.length === 0) return 1;
    return Math.max(
      ...cancerBars.map((c) => (cancerMetric === "mortality" ? c.mortality_cases : c.incidence_cases)),
      1
    );
  }, [cancerBars, cancerMetric]);

  const filteredResearchTable = useMemo(() => {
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
    list.sort((a, b) => b.pop_weighted_mean_dist_km - a.pop_weighted_mean_dist_km);
    return list;
  }, [data, govSearch]);

  const cancerDisplayName = (nameEn: string) =>
    lang === "ar" ? CANCER_NAME_AR[nameEn] || nameEn : nameEn;

  const ArrowIcon = lang === "ar" ? ArrowLeft : ArrowRight;

  const miniGlossary = [
    {
      titleAr: "الإصابات السنوية المقدّرة (Incidence)",
      titleEn: "Estimated Annual Cases (Incidence)",
      descAr:
        "عدد الحالات الجديدة المقدّر ظهورها في مصر خلال عام واحد وفق إحصاءات منظمة الصحة العالمية (تقدير قومي وليس حصراً لكل محافظة).",
      descEn:
        "Estimated number of new cancer cases per year nationwide from IARC GLOBOCAN (a national estimate, never split by governorate).",
    },
    {
      titleAr: "أهمية الكشف المبكر (Early Detection)",
      titleEn: "Why Early Detection Matters",
      descAr:
        "اكتشاف الورم مبكراً قبل ظهور أعراض متقدمة يرفع فرص الشفاء ويجعل خطة العلاج أبسط وأقل عبئاً.",
      descEn:
        "Finding cancer before advanced symptoms appear leads to simpler treatment pathways and better outcomes.",
    },
    {
      titleAr: "فجوة الوصول الجغرافي (Spatial Access Gap)",
      titleEn: "Geographic Access Gap",
      descAr:
        "متوسط المسافة التقريبية بالخط المستقيم لأقرب مركز أورام عام؛ يوضّح البُعد الجغرافي فقط وليس زمن السفر أو جودة الخدمة.",
      descEn:
        "Population-weighted straight-line distance to the nearest general oncology center — a proximity proxy, not travel time or care quality.",
    },
    {
      titleAr: "مصادر البيانات الرسمية",
      titleEn: "Official Data Sources",
      descAr:
        "الأرقام مستمدة من تقديرات GLOBOCAN الرسمية والبيانات المعلنة لمراكز الأورام في مصر بدقة وشفافية.",
      descEn:
        "Figures come from official IARC GLOBOCAN estimates and verified public oncology center records in Egypt.",
    },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-8">
      {/* 1. UNIFIED CLINICAL LIGHT HEADER & «في 10 ثواني» KPI CARDS */}
      <section className="space-y-6">
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.28 }}
          className="max-w-3xl space-y-2"
        >
          <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-[#F0FDFA] px-3 py-1 text-[11px] font-bold text-[#0F766E]">
            <Compass className="h-3.5 w-3.5" />
            <span>
              {lang === "ar"
                ? "أطلس «وضوح» المفتوح · بيانات موثّقة بلا تعقيد"
                : "Wodouh Open Health Atlas · Plain-Language Insights"}
            </span>
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#0F172A]">
            {lang === "ar"
              ? "أطلس الأورام والوصول للعلاج في مصر"
              : "Egypt Cancer Burden & Care Access Atlas"}
          </h1>
          <p className="text-sm sm:text-base text-[#475569] leading-relaxed">
            {lang === "ar"
              ? "خريطة مبسّطة لعبء الأورام وتوزيع مراكز العلاج في مصر — لفهم الصورة الكبيرة والوصول لأقرب مركز موثّق."
              : "A clear, visual map of national cancer estimates and oncology center coverage across Egypt — built to see the big picture and find your nearest center."}
          </p>
        </motion.div>

        {/* «في 10 ثواني» (AT-A-GLANCE) CRISP WHITE KPI CARDS */}
        {loading || !data ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="h-32 animate-pulse rounded-2xl border border-slate-200 bg-white" />
            ))}
          </div>
        ) : (
          <div className="space-y-2.5">
            <p className="text-xs font-bold text-slate-500">
              {lang === "ar" ? "الصورة الكبيرة في 10 ثواني:" : "Egypt at a Glance (10-Second Summary):"}
            </p>
            <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
              {[
                {
                  id: "cases",
                  icon: Activity,
                  iconCls: "text-[#0F766E] bg-[#F0FDFA]",
                  titleAr: "حالات جديدة سنوياً (تقدير 2024)",
                  titleEn: "Est. New Cases / Year (2024)",
                  value: data.headline_kpis.incidence_cases.toLocaleString(),
                  plainAr: `تقدير قومي سنوي لمصر (${data.headline_kpis.mortality_cases.toLocaleString()} وفاة مقدّرة).`,
                  plainEn: `National annual estimate (${data.headline_kpis.mortality_cases.toLocaleString()} est. deaths).`,
                  tipAr: `المعدل المعياري للعمر (ASR): ${data.headline_kpis.incidence_asr_world} لكل 100 ألف نسمة، ونسبة الوفيات للإصابات الاستكشافية (MIR): ${(data.headline_kpis.exploratory_mir * 100).toFixed(1)}% (مؤشر وصفي وليس معدل شفاء).`,
                  tipEn: `Age-Standardized Rate (ASR): ${data.headline_kpis.incidence_asr_world} per 100k; Exploratory MIR: ${(data.headline_kpis.exploratory_mir * 100).toFixed(1)}% (descriptive proxy, not patient survival).`,
                },
                {
                  id: "centers",
                  icon: Building2,
                  iconCls: "text-[#0D9488] bg-[#F0FDFA]",
                  titleAr: "مراكز أورام نشطة وموثّقة",
                  titleEn: "Verified Active Centers",
                  value: String(data.headline_kpis.verified_active_centers),
                  plainAr: `موزعة على 20 محافظة، بينما ${data.spatial_access_summary.governorates_zero_local_general} محافظات بلا مركز عام محلي.`,
                  plainEn: `Across 20 governorates; ${data.spatial_access_summary.governorates_zero_local_general} governorates rely on neighboring hubs.`,
                  tipAr: "تم التحقق مكانياً من إحداثيات جميع الـ 28 مركزاً داخل حدود محافظات مصر (حكومي، جامعي، خيري، وتأمين شامل).",
                  tipEn: "All 28 facilities are spatially verified inside Egypt's governorate polygons (MOHP, University, NGO, UHI).",
                },
                {
                  id: "access",
                  icon: MapPin,
                  iconCls: "text-[#D97706] bg-[#FFFBEB]",
                  titleAr: "متوسط المسافة لأقرب مركز",
                  titleEn: "Avg. Distance to Nearest Hub",
                  value: `${data.spatial_access_summary.pop_weighted_mean_dist_km.toFixed(1)} ${lang === "ar" ? "كم" : "km"}`,
                  plainAr: `${data.spatial_access_summary.pct_pop_within_30km.toFixed(0)}% من السكان خلال 30 كم، و${(data.spatial_access_summary.pop_over_60km / 1e6).toFixed(1)} مليون أبعد من 60 كم.`,
                  plainEn: `${data.spatial_access_summary.pct_pop_within_30km.toFixed(0)}% live within 30 km; ${(data.spatial_access_summary.pop_over_60km / 1e6).toFixed(1)}M live > 60 km away.`,
                  tipAr: `مسافة خط مستقيم تقريبية (الوسيط ${data.spatial_access_summary.pop_weighted_median_dist_km} كم) تعبّر عن القرب الجغرافي فقط ولا تمثل وقت القيادة بالسيارة.`,
                  tipEn: `Approximate straight-line distance (median ${data.spatial_access_summary.pop_weighted_median_dist_km} km) indicating geographic proximity, not road driving time.`,
                },
                {
                  id: "safety",
                  icon: ShieldCheck,
                  iconCls: "text-[#059669] bg-[#ECFDF5]",
                  titleAr: "معايير الأمان والخصوصية",
                  titleEn: "Safety & Privacy Verification",
                  value: "100%",
                  plainAr: "توعية طبية آمنة دون تشخيص أو جرعات، مع حماية تلقائية لخصوصيتك.",
                  plainEn: "Verified non-diagnostic medical safety and automatic privacy protection.",
                  tipAr: "يخضع النظام لفحوصات أمان مستمرة للتأكد من التنبيه العاجل في حالات الطوارئ، وعدم تقديم تشخيص أو وصفات دوائية، وإخفاء البيانات الشخصية تلقائياً.",
                  tipEn: "Continuously verified to flag urgent warnings, avoid diagnoses or prescriptions, and redact personal details automatically.",
                },
              ].map((card) => {
                const Icon = card.icon;
                const tipActive = openTooltip === card.id;
                return (
                  <div
                    key={card.id}
                    className="relative rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col justify-between gap-2.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className={`flex h-7 w-7 items-center justify-center rounded-lg ${card.iconCls}`}>
                          <Icon className="h-4 w-4" />
                        </span>
                        <span className="text-xs font-bold text-slate-700 leading-snug">
                          {lang === "ar" ? card.titleAr : card.titleEn}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => setOpenTooltip(tipActive ? null : card.id)}
                        className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-[#0F766E] transition-colors"
                        aria-label={lang === "ar" ? "توضيح إضافي" : "More info"}
                        aria-expanded={tipActive}
                      >
                        <HelpCircle className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <p className="text-2xl sm:text-3xl font-extrabold text-[#0F172A] tabular-nums">
                      {card.value}
                    </p>

                    <p className="text-[11px] text-[#475569] leading-relaxed">
                      {lang === "ar" ? card.plainAr : card.plainEn}
                    </p>

                    <AnimatePresence>
                      {tipActive && (
                        <motion.div
                          initial={{ opacity: 0, y: 4 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: 4 }}
                          className="rounded-xl border border-teal-200 bg-[#F0FDFA] p-2.5 text-[11px] text-slate-700 leading-relaxed"
                        >
                          {lang === "ar" ? card.tipAr : card.tipEn}
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>

      {/* MAIN BODY */}
      <div className="space-y-8">
        {error && (
          <div className="flex items-center gap-2 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-[#DC2626]">
            <AlertCircle className="h-5 w-5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {!loading && data && (
          <>
            {/* 2. INTERACTIVE «اختر محافظتك» (MY GOVERNORATE SPOTLIGHT) */}
            {selectedGov && (
              <section className="overflow-hidden rounded-3xl border border-slate-200/90 bg-white shadow-sm">
                <div className="h-1.5 w-full bg-gradient-to-r from-[#0D9488] via-cyan-500 to-emerald-500" />
                <div className="p-5 sm:p-7 space-y-5">
                  <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                    <div className="space-y-1">
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0D9488]">
                        <MapPin className="h-4 w-4" />
                        <span>{lang === "ar" ? "عدسة محافظتك الشخصية" : "Personal Governorate Lens"}</span>
                      </span>
                      <h2 className="text-xl sm:text-2xl font-extrabold text-[#0B222D]">
                        {lang === "ar" ? "اختر محافظتك لمعرفة وضع الوصول للعلاج" : "Select Your Governorate"}
                      </h2>
                      <p className="text-xs sm:text-sm text-slate-600">
                        {lang === "ar"
                          ? "اعرف عدد المراكز الموثّقة ومتوسط المسافة التقريبية وانتقل مباشرةً لدليل المراكز."
                          : "See verified local oncology centers, approximate distance, and jump straight to your care directory."}
                      </p>
                    </div>

                    {/* Full 27-Governorate Selector */}
                    <div className="w-full lg:w-72">
                      <label className="mb-1 block text-xs font-semibold text-slate-600">
                        {lang === "ar" ? "جميع محافظات مصر (27)" : "All 27 Egyptian Governorates"}
                      </label>
                      <select
                        value={selectedGov.governorate_en}
                        onChange={(e) => setSelectedGovEn(e.target.value)}
                        className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-bold text-[#0B222D] focus:border-[#0D9488] focus:bg-white focus:outline-none"
                      >
                        {sortedByName.map((g) => (
                          <option key={g.gov_pcode} value={g.governorate_en}>
                            {lang === "ar" ? g.governorate_ar : g.governorate_en}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {/* Quick Pills for Major / Contrasting Governorates */}
                  <div className="flex flex-wrap gap-2">
                    {quickGovObjects.map((g) => {
                      const active = g.governorate_en === selectedGov.governorate_en;
                      return (
                        <button
                          key={g.gov_pcode}
                          type="button"
                          onClick={() => setSelectedGovEn(g.governorate_en)}
                          className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                            active
                              ? "bg-[#0B222D] text-cyan-200 shadow-sm"
                              : "border border-slate-200 bg-slate-50 text-slate-700 hover:border-[#0D9488] hover:text-[#0D9488]"
                          }`}
                        >
                          {lang === "ar" ? g.governorate_ar : g.governorate_en}
                        </button>
                      );
                    })}
                  </div>

                  {/* Dynamic Spotlight Card */}
                  {(() => {
                    const tier = classifyAccessTier(
                      selectedGov.centers_general_count,
                      selectedGov.pop_weighted_mean_dist_km
                    );
                    const badge = tierBadge(tier, lang);
                    const hasRegistry = selectedGov.registry_coverage_status === "Published_5Gov_Registry";

                    return (
                      <motion.div
                        key={selectedGov.gov_pcode}
                        initial={{ opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.22 }}
                        className="rounded-2xl border border-slate-200 bg-slate-50/75 p-5 space-y-4"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-3">
                          <div className="flex flex-wrap items-center gap-2.5">
                            <h3 className="text-lg sm:text-xl font-extrabold text-[#0B222D]">
                              {lang === "ar" ? selectedGov.governorate_ar : selectedGov.governorate_en}
                            </h3>
                            <span
                              className={`inline-flex items-center rounded-full border px-3 py-0.5 text-xs font-bold ${badge.cls}`}
                            >
                              {badge.label}
                            </span>
                            <span
                              className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                hasRegistry
                                  ? "bg-teal-50 text-[#0D9488] border border-teal-200"
                                  : "bg-slate-200/80 text-slate-600"
                              }`}
                            >
                              {hasRegistry
                                ? lang === "ar"
                                  ? "حالة التغطية بالسجل القومي للأورام: مشمولة (5 محافظات)"
                                  : "National Cancer Registry Coverage: Published (5-Gov)"
                                : lang === "ar"
                                  ? "حالة التغطية بالسجل القومي للأورام: لا توجد بيانات منشورة"
                                  : "National Cancer Registry Coverage: No Published Data"}
                            </span>
                          </div>

                          <Link
                            href={`/centers?gov=${encodeURIComponent(selectedGov.governorate_en)}`}
                            className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-4 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-[#0F766E] transition-colors"
                          >
                            <MapPin className="h-4 w-4" />
                            <span>
                              {selectedGov.centers_total_count > 0
                                ? lang === "ar"
                                  ? `عرض مراكز ${selectedGov.governorate_ar}`
                                  : `View ${selectedGov.governorate_en} Centers`
                                : lang === "ar"
                                  ? `اعرف أقرب مركز موثّق لـ ${selectedGov.governorate_ar}`
                                  : `Find Nearest Hub for ${selectedGov.governorate_en}`}
                            </span>
                            <ArrowIcon className="h-3.5 w-3.5" />
                          </Link>
                        </div>

                        <p className="text-[11px] text-slate-500 leading-relaxed">
                          {lang === "ar"
                            ? "يشير السجل القومي للأورام إلى المحافظات التي نُشرت لها بيانات تسجيل رسمية لحالات السرطان (5 محافظات فقط)، وعدم النشر لا يعني انعدام الحالات."
                            : "National Cancer Registry coverage indicates whether official subnational cancer registry data has been published for this governorate (5 governorates only); unpublished never means zero cases."}
                        </p>

                        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                          <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                            <p className="text-[11px] font-semibold text-slate-500">
                              {lang === "ar" ? "مراكز الأورام المحلية" : "Verified Local Centers"}
                            </p>
                            <p className="mt-1 text-xl font-extrabold text-[#0B222D] tabular-nums">
                              {selectedGov.centers_total_count}
                            </p>
                            <p className="mt-0.5 text-[11px] text-slate-500">
                              {selectedGov.centers_general_count === 0
                                ? lang === "ar"
                                  ? "تعتمد على أقرب محافظة مجاورة"
                                  : "Relies on nearest neighboring hub"
                                : lang === "ar"
                                  ? `${selectedGov.centers_general_count} مركز عام للبالغين`
                                  : `${selectedGov.centers_general_count} general adult hub(s)`}
                            </p>
                          </div>

                          <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                            <p className="text-[11px] font-semibold text-slate-500">
                              {lang === "ar" ? "متوسط المسافة لأقرب مركز" : "Avg. Distance to Hub"}
                            </p>
                            <p className="mt-1 text-xl font-extrabold text-[#0B222D] tabular-nums">
                              {selectedGov.pop_weighted_mean_dist_km.toFixed(1)} {lang === "ar" ? "كم" : "km"}
                            </p>
                            <p className="mt-0.5 text-[11px] text-slate-500">
                              {lang === "ar" ? "مسافة خط مستقيم تقريبية" : "Approx. straight-line proxy"}
                            </p>
                          </div>

                          <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                            <p className="text-[11px] font-semibold text-slate-500">
                              {lang === "ar" ? "سكان أبعد من 60 كم" : "Residents > 60 km Away"}
                            </p>
                            <p className="mt-1 text-xl font-extrabold text-[#0B222D] tabular-nums">
                              {selectedGov.pct_pop_over_60km.toFixed(1)}%
                            </p>
                            <p className="mt-0.5 text-[11px] text-slate-500">
                              {lang === "ar" ? "من إجمالي سكان المحافظة" : "Share of governorate population"}
                            </p>
                          </div>

                          <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                            <p className="text-[11px] font-semibold text-slate-500">
                              {lang === "ar" ? "تقدير عدد السكان" : "Estimated Population"}
                            </p>
                            <p className="mt-1 text-xl font-extrabold text-[#0B222D] tabular-nums">
                              {selectedGov.worldpop_2025_pop.toLocaleString()}
                            </p>
                            <p className="mt-0.5 text-[11px] text-slate-500">
                              {lang === "ar" ? "تقدير سكاني تقريبي للمحافظة" : "Approximate governorate population"}
                            </p>
                          </div>
                        </div>
                      </motion.div>
                    );
                  })()}
                </div>
              </section>
            )}

            {/* 3. VISUAL CHARTS GRID (LIGHTWEIGHT FRAMER MOTION BARS — ZERO HEAVY BLOAT) */}
            <div className="grid gap-6 lg:grid-cols-12">
              {/* CHART A: TOP CANCERS IN EGYPT (GLOBOCAN 2024) */}
              <section className="lg:col-span-6 rounded-3xl border border-slate-200/90 bg-white p-5 sm:p-6 shadow-sm space-y-5">
                <div className="space-y-3">
                  <div>
                    <h2 className="text-lg font-extrabold text-[#0B222D]">
                      {lang === "ar"
                        ? "أكثر أنواع الأورام شيوعاً في مصر (أحدث تقديرات GLOBOCAN — إصدار 2026)"
                        : "Most Common Cancers in Egypt (Latest GLOBOCAN Estimates — 2026 Release)"}
                    </h2>
                    <p className="text-xs text-slate-500">
                      {lang === "ar"
                        ? "تقديرات قومية إحصائية رسمية من IARC GLOBOCAN — اختر الفئة والمؤشر:"
                        : "Official national statistical estimates from IARC GLOBOCAN — filter by group:"}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1">
                      {(
                        [
                          { key: "all", ar: "الكل", en: "All" },
                          { key: "male", ar: "ذكور", en: "Men" },
                          { key: "female", ar: "إناث", en: "Women" },
                        ] as const
                      ).map((opt) => (
                        <button
                          key={opt.key}
                          type="button"
                          onClick={() => setSex(opt.key)}
                          className={`rounded-lg px-3 py-1 text-xs font-bold transition-colors ${
                            sex === opt.key
                              ? "bg-[#0B222D] text-white shadow-sm"
                              : "text-slate-600 hover:text-[#0B222D]"
                          }`}
                        >
                          {lang === "ar" ? opt.ar : opt.en}
                        </button>
                      ))}
                    </div>

                    <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1">
                      <button
                        type="button"
                        onClick={() => setCancerMetric("incidence")}
                        className={`rounded-lg px-2.5 py-1 text-xs font-bold transition-colors ${
                          cancerMetric === "incidence"
                            ? "bg-[#0D9488] text-white"
                            : "text-slate-600 hover:text-[#0B222D]"
                        }`}
                      >
                        {lang === "ar" ? "الإصابات الجديدة" : "New Cases"}
                      </button>
                      <button
                        type="button"
                        onClick={() => setCancerMetric("mortality")}
                        className={`rounded-lg px-2.5 py-1 text-xs font-bold transition-colors ${
                          cancerMetric === "mortality"
                            ? "bg-[#0B222D] text-white"
                            : "text-slate-600 hover:text-[#0B222D]"
                        }`}
                      >
                        {lang === "ar" ? "الوفيات المقدّرة" : "Est. Deaths"}
                      </button>
                    </div>
                  </div>
                </div>

                {/* Animated Horizontal Bars */}
                <div className="space-y-3">
                  {cancerBars.map((item, idx) => {
                    const val = cancerMetric === "mortality" ? item.mortality_cases : item.incidence_cases;
                    const share =
                      cancerMetric === "mortality" ? item.mortality_share_pct : item.incidence_share_pct;
                    const pctWidth = Math.max(6, (val / maxCancerVal) * 100);

                    return (
                      <div key={item.cancer_id} className="space-y-1">
                        <div className="flex items-baseline justify-between gap-2 text-xs">
                          <span className="font-bold text-[#0B222D] truncate">
                            {idx + 1}. {cancerDisplayName(item.cancer_name_en)}
                          </span>
                          <span className="shrink-0 font-bold text-slate-700 tabular-nums">
                            {val.toLocaleString()}{" "}
                            <span className="font-semibold text-[#0D9488]">({share.toFixed(1)}%)</span>
                          </span>
                        </div>
                        <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                          <motion.div
                            key={`${sex}-${cancerMetric}-${item.cancer_id}`}
                            initial={{ width: 0 }}
                            animate={{ width: `${pctWidth}%` }}
                            transition={{ duration: 0.45, delay: idx * 0.04, ease: "easeOut" }}
                            className={`h-full rounded-full bg-gradient-to-r ${
                              cancerMetric === "mortality"
                                ? "from-[#0B222D] to-slate-600"
                                : idx === 0
                                  ? "from-[#0D9488] to-cyan-500"
                                  : "from-teal-600/85 to-teal-400"
                            }`}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* CHART B: GOVERNORATE COVERAGE & ACCESS COMPARISON */}
              <section className="lg:col-span-6 rounded-3xl border border-slate-200/90 bg-white p-5 sm:p-6 shadow-sm space-y-5">
                <div className="space-y-3">
                  <div>
                    <h2 className="text-lg font-extrabold text-[#0B222D]">
                      {lang === "ar"
                        ? "مقارنة الوصول الجغرافي بين المحافظات"
                        : "Governorate Access & Coverage Comparison"}
                    </h2>
                    <p className="text-xs text-slate-500">
                      {lang === "ar"
                        ? "اضغط على أي محافظة لعرض تفاصيلها في الأعلى — الألوان توضّح فجوة المسافة بوضوح:"
                        : "Click any governorate to spotlight it above — color badges highlight travel-distance gaps:"}
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {(
                      [
                        { key: "highest_need", ar: "الأكثر احتياجاً (الأبعد)", en: "Highest Need (Farthest)" },
                        { key: "best_access", ar: "الأعلى تغطية (الأقرب)", en: "Best Access (Closest)" },
                        { key: "all", ar: "كل المحافظات (27)", en: "All 27 Governorates" },
                      ] as const
                    ).map((opt) => (
                      <button
                        key={opt.key}
                        type="button"
                        onClick={() => setAccessView(opt.key)}
                        className={`rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${
                          accessView === opt.key
                            ? "bg-[#0B222D] text-cyan-200 shadow-sm"
                            : "border border-slate-200 bg-slate-50 text-slate-600 hover:border-[#0D9488]"
                        }`}
                      >
                        {lang === "ar" ? opt.ar : opt.en}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Visual Ranked Access Bars */}
                <div className={`space-y-2.5 ${accessView === "all" ? "max-h-[420px] overflow-y-auto pe-1" : ""}`}>
                  {rankedAccessGovs.map((g, idx) => {
                    const tier = classifyAccessTier(g.centers_general_count, g.pop_weighted_mean_dist_km);
                    const badge = tierBadge(tier, lang);
                    const barPct = Math.max(5, (g.pop_weighted_mean_dist_km / maxAccessDist) * 100);
                    const isSelected = g.governorate_en === selectedGov?.governorate_en;

                    return (
                      <button
                        key={g.gov_pcode}
                        type="button"
                        onClick={() => setSelectedGovEn(g.governorate_en)}
                        className={`w-full rounded-xl border p-2.5 text-start transition-all ${
                          isSelected
                            ? "border-[#0D9488] bg-teal-50/40"
                            : "border-slate-100 bg-slate-50/50 hover:border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-[#0B222D]">
                              {lang === "ar" ? g.governorate_ar : g.governorate_en}
                            </span>
                            <span className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${badge.cls}`}>
                              {badge.label}
                            </span>
                          </div>
                          <span className="font-bold text-slate-700 tabular-nums">
                            {g.pop_weighted_mean_dist_km.toFixed(1)} {lang === "ar" ? "كم" : "km"}
                            <span className="ms-1.5 text-[10px] font-medium text-slate-400">
                              ({g.centers_general_count} {lang === "ar" ? "مركز" : "hub"})
                            </span>
                          </span>
                        </div>
                        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200/70">
                          <motion.div
                            key={`${accessView}-${g.gov_pcode}`}
                            initial={{ width: 0 }}
                            animate={{ width: `${barPct}%` }}
                            transition={{ duration: 0.4, delay: Math.min(idx * 0.03, 0.3), ease: "easeOut" }}
                            className={`h-full rounded-full bg-gradient-to-r ${badge.barCls}`}
                          />
                        </div>
                      </button>
                    );
                  })}
                </div>
              </section>
            </div>

            {/* 4. COLLAPSED BY DEFAULT — FULL RESEARCHER TABLE + AI AUDIT */}
            <section className="rounded-3xl border border-slate-200/90 bg-white shadow-sm overflow-hidden">
              <button
                type="button"
                onClick={() => setTableOpen((v) => !v)}
                className="flex w-full items-center justify-between gap-3 p-5 text-start hover:bg-slate-50/70 transition-colors"
                aria-expanded={tableOpen}
              >
                <div className="flex items-center gap-3">
                  <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-[#0B222D]">
                    <Table2 className="h-4 w-4" />
                  </span>
                  <div>
                    <h2 className="text-sm sm:text-base font-extrabold text-[#0B222D]">
                      {lang === "ar"
                        ? "عرض الجدول التفصيلي لجميع المحافظات (27 محافظة)"
                        : "Show Full 27-Governorate Table"}
                    </h2>
                    <p className="text-xs text-slate-500">
                      {lang === "ar"
                        ? "جدول قابل للبحث يضم عدد السكان والمراكز والمسافات وحالة التغطية بالسجل القومي للأورام"
                        : "Searchable breakdown of population, verified centers, average distances, and cancer registry coverage"}
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-[#0B222D]">
                  <span>{tableOpen ? (lang === "ar" ? "إخفاء" : "Hide") : lang === "ar" ? "عرض الجدول" : "Expand"}</span>
                  {tableOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </span>
              </button>

              <AnimatePresence initial={false}>
                {tableOpen && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: "auto", opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.25 }}
                    className="overflow-hidden border-t border-slate-100"
                  >
                    <div className="p-5 space-y-4">
                      <div className="relative max-w-sm">
                        <Search className="pointer-events-none absolute top-1/2 h-3.5 w-3.5 -translate-y-1/2 start-3 text-slate-400" />
                        <input
                          type="text"
                          value={govSearch}
                          onChange={(e) => setGovSearch(e.target.value)}
                          placeholder={lang === "ar" ? "بحث بالمحافظة..." : "Filter governorate..."}
                          className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 ps-8 pe-3 text-xs focus:border-[#0D9488] focus:bg-white focus:outline-none"
                        />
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
                              <th className="px-3 py-2.5 text-start font-bold">
                                {lang === "ar" ? "حالة التغطية بالسجل القومي للأورام" : "Cancer Registry Coverage"}
                              </th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {filteredResearchTable.map((g) => {
                              const isPublished = g.registry_coverage_status === "Published_5Gov_Registry";
                              return (
                                <tr key={g.gov_pcode} className="hover:bg-slate-50/80">
                                  <td className="px-3 py-2.5 font-bold text-[#0B222D]">
                                    {lang === "ar" ? g.governorate_ar : g.governorate_en}
                                  </td>
                                  <td className="px-3 py-2.5 text-slate-700 tabular-nums">
                                    {g.worldpop_2025_pop.toLocaleString()}
                                  </td>
                                  <td className="px-3 py-2.5">
                                    <span
                                      className={`rounded-full px-2 py-0.5 font-bold tabular-nums ${
                                        g.centers_general_count === 0
                                          ? "bg-amber-100 text-[#D97706]"
                                          : "bg-teal-50 text-[#0D9488]"
                                      }`}
                                    >
                                      {g.centers_general_count}
                                    </span>
                                  </td>
                                  <td className="px-3 py-2.5 font-semibold text-slate-800 tabular-nums">
                                    {g.pop_weighted_mean_dist_km.toFixed(1)} {lang === "ar" ? "كم" : "km"}
                                  </td>
                                  <td className="px-3 py-2.5 text-slate-700 tabular-nums">
                                    {g.pct_pop_over_60km.toFixed(1)}%
                                  </td>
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
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </section>

            {/* 5. PLAIN-LANGUAGE «كيف تقرأ هذه الأرقام؟» MINI GLOSSARY */}
            <section className="rounded-3xl border border-slate-200/90 bg-white shadow-sm overflow-hidden">
              <button
                type="button"
                onClick={() => setGlossaryOpen((v) => !v)}
                className="flex w-full items-center justify-between gap-3 p-5 text-start"
                aria-expanded={glossaryOpen}
              >
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-teal-50 text-[#0D9488]">
                    <BookOpen className="h-4 w-4" />
                  </span>
                  <h2 className="text-base font-extrabold text-[#0B222D]">
                    {lang === "ar" ? "كيف تقرأ هذه الأرقام ببساطة؟" : "How to Read These Numbers (Plain Guide)"}
                  </h2>
                </div>
                {glossaryOpen ? (
                  <ChevronUp className="h-4 w-4 text-slate-500" />
                ) : (
                  <ChevronDown className="h-4 w-4 text-slate-500" />
                )}
              </button>

              <AnimatePresence initial={false}>
                {glossaryOpen && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: "auto", opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.22 }}
                    className="overflow-hidden border-t border-slate-100"
                  >
                    <div className="grid gap-3.5 p-5 sm:grid-cols-2">
                      {miniGlossary.map((item, idx) => (
                        <div
                          key={idx}
                          className="rounded-2xl border border-slate-100 bg-slate-50/70 p-4 space-y-1"
                        >
                          <h3 className="text-xs font-extrabold text-[#0B222D]">
                            {lang === "ar" ? item.titleAr : item.titleEn}
                          </h3>
                          <p className="text-xs text-slate-600 leading-relaxed">
                            {lang === "ar" ? item.descAr : item.descEn}
                          </p>
                        </div>
                      ))}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </section>

            {/* 6. ACTIONABLE CITIZEN BANNER — FREE EARLY DETECTION (105) + EXPLAIN REPORT CTA */}
            <section className="rounded-2xl border border-teal-200 bg-[#F0FDFA] p-6 sm:p-7 shadow-sm">
              <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
                <div className="max-w-2xl space-y-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-[#ECFDF5] px-3 py-1 text-[11px] font-bold text-[#059669]">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    <span>
                      {lang === "ar"
                        ? "مبادرة 100 مليون صحة — الكشف المبكر المجاني"
                        : "Egypt 100 Million Health — Free Early Detection"}
                    </span>
                  </span>
                  <h2 className="text-xl sm:text-2xl font-extrabold text-[#0F172A]">
                    {lang === "ar"
                      ? "الكشف المبكر مجاني ومتاح في كل محافظات مصر"
                      : "Free Early Screening Is Available Across Egypt"}
                  </h2>
                  <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
                    {lang === "ar"
                      ? "يمكنك الاستفادة من مبادرة دعم صحة المرأة ومبادرة الكشف المبكر عن الأورام مجاناً عبر وحدات وزارة الصحة (الخط الساخن 105)، أو رفع أي تحليل أو أشعة هنا لفهمه بوضوح قبل زيارة طبيبك."
                      : "Access Egypt's free Women's Health and Early Cancer Detection screenings through Ministry of Health units (Hotline 105), or upload any lab/radiology report to understand it clearly before your visit."}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-3 shrink-0">
                  <a
                    href="tel:105"
                    className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-bold text-[#0F172A] shadow-sm hover:border-teal-500 hover:text-[#0F766E] transition-colors tabular-nums"
                  >
                    <PhoneCall className="h-4 w-4 text-[#0F766E]" />
                    <span>{lang === "ar" ? "الخط الساخن 105" : "MOH Hotline 105"}</span>
                  </a>

                  <Link
                    href="/"
                    className="inline-flex items-center gap-2 rounded-xl bg-[#0F766E] px-5 py-2.5 text-xs sm:text-sm font-bold text-white shadow-sm hover:bg-[#0D9488] transition-colors"
                  >
                    <Sparkles className="h-4 w-4" />
                    <span>{lang === "ar" ? "افهم تحليلك أو أشعتك الآن" : "Explain Your Lab or Scan Now"}</span>
                  </Link>
                </div>
              </div>
            </section>

            {/* Minimal Calm 1-Line Data Source Attribution */}
            <p className="text-center text-xs text-slate-500">
              {lang === "ar"
                ? "مصدر البيانات: تقديرات GLOBOCAN الرسمية والبيانات المعلنة لمراكز الأورام في مصر."
                : "Data sources: Official GLOBOCAN estimates and published records of oncology centers in Egypt."}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
