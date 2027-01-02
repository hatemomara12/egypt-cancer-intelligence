"use client";

import React from "react";
import { Lock, ExternalLink } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

export function Footer() {
  const { lang } = useLanguage();

  return (
    <footer className="no-print mt-16 border-t border-slate-200 bg-white">
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="space-y-1.5 max-w-3xl">
            <p className="text-xs font-semibold text-[#1E3A5F]">
              {lang === "ar"
                ? "تنويه طبي هام: منصة «وضوح» أداة توعوية وتنظيمية فقط — لا تقدم تشخيصاً طبياً أو تأكيد مرحلة أو وصفات دوائية، ولا تغني أبداً عن الطبيب المختص."
                : "Medical Disclaimer: Wodouh is strictly an educational and visit-preparation aid — never a diagnosis, staging confirmation, or prescription, and never a substitute for a licensed physician."}
            </p>
            <p className="flex items-center gap-1.5 text-xs text-slate-500">
              <Lock className="h-3.5 w-3.5 shrink-0 text-[#059669]" />
              <span>
                {lang === "ar"
                  ? "خصوصية تامة: يتم إخفاء البيانات الشخصية تلقائياً قبل التحليل، ولا يتم حفظ أي ملفات أو نصوص طبية."
                  : "Complete Privacy: Personal identifiers are hidden automatically before analysis; zero medical files or texts are ever stored."}
              </span>
            </p>
          </div>

          <a
            href="https://github.com/hatemomara12/egypt-cancer-intelligence"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 self-start text-[11px] font-medium text-slate-400 hover:text-[#0F766E] transition-colors md:self-center"
          >
            <span>GitHub</span>
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </div>
    </footer>
  );
}
