"use client";

import React, { useEffect, useState } from "react";
import { Search, BookMarked } from "lucide-react";
import { fetchGlossary, type GlossaryDomainFilter, type GlossaryEntry } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

export function QuickGlossary() {
  const { lang } = useLanguage();
  const [query, setQuery] = useState("");
  const [domain, setDomain] = useState<GlossaryDomainFilter>("all");
  const [items, setItems] = useState<GlossaryEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchGlossary({ q: query, domain, language: lang });
        setItems(res.items.slice(0, 12));
        setTotal(res.total_count);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load glossary");
      } finally {
        setLoading(false);
      }
    }, 220);
    return () => clearTimeout(timer);
  }, [query, domain, lang]);

  return (
    <section className="mt-14 border-t border-slate-200 pt-10">
      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex items-center gap-2 text-[#0D9488]">
            <BookMarked className="h-5 w-5" />
            <span className="text-xs font-bold uppercase tracking-wide">
              {lang === "ar" ? "قاموس طبي فوري (بدون ذكاء اصطناعي)" : "Instant Medical Glossary (Zero-LLM)"}
            </span>
          </div>
          <h2 className="mt-1 text-xl font-bold text-[#1E3A5F]">
            {lang === "ar"
              ? `ابحث في أكثر من ${total || 96} مصطلحاً للتحاليل والأشعات والأورام`
              : `Search ${total || 96}+ Verified Lab, Radiology & Oncology Terms`}
          </h2>
        </div>

        <div className="flex gap-1.5 rounded-xl border border-slate-200 bg-white p-1">
          {(
            [
              { key: "all", ar: "الكل", en: "All" },
              { key: "general", ar: "تحاليل وأشعات", en: "General Labs" },
              { key: "oncology", ar: "الأورام", en: "Oncology" },
            ] as const
          ).map((opt) => (
            <button
              key={opt.key}
              type="button"
              onClick={() => setDomain(opt.key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                domain === opt.key
                  ? "bg-[#0D9488] text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {lang === "ar" ? opt.ar : opt.en}
            </button>
          ))}
        </div>
      </div>

      <div className="relative mb-5">
        <Search className="pointer-events-none absolute top-1/2 h-4 w-4 -translate-y-1/2 start-3.5 text-slate-400" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={
            lang === "ar"
              ? "ابحث عن مصطلح مثل: LDL، HbA1c، AST، BI-RADS، MRI، AFP..."
              : "Search a term: LDL, HbA1c, AST, BI-RADS, MRI, AFP..."
          }
          className="w-full rounded-xl border border-slate-200 bg-white py-2.5 ps-10 pe-4 text-sm text-slate-800 shadow-sm focus:border-[#0D9488] focus:outline-none focus:ring-2 focus:ring-teal-500/20"
        />
      </div>

      {error && (
        <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          {error}
        </p>
      )}

      {loading ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div key={n} className="h-32 animate-pulse rounded-2xl border border-slate-200 bg-white" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <p className="rounded-2xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
          {lang === "ar" ? "لم يتم العثور على مصطلحات مطابقة." : "No matching terms found."}
        </p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((item) => (
            <div
              key={item.term}
              className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm hover:border-teal-300 transition-colors"
            >
              <div className="mb-1.5 flex items-start justify-between gap-2">
                <h3 className="text-sm font-bold text-[#1E3A5F]">{item.term}</h3>
                <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                  {item.category}
                </span>
              </div>
              <p className="text-xs text-slate-600 leading-relaxed line-clamp-4">
                {lang === "ar" ? item.plain_ar : item.plain_en}
              </p>
              <p className="mt-2.5 text-[10px] font-medium text-slate-400">{item.source_reference}</p>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
