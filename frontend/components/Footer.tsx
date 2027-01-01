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
                  ? "خصوصية تامة (صفر احتفاظ بالبيانات): يتم إخفاء البيانات الشخصية تلقائياً قبل المعالجة، ولا يتم حفظ أي ملفات أو نصوص على الخادم."
                  : "Zero-Retention Privacy (Egyptian PDPL): Personal identifiers are redacted automatically before processing; zero files or medical texts are stored on the server."}
              </span>
            </p>
          </div>

          <a
            href="https://github.com/hatemomara12/egypt-cancer-intelligence"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 self-start rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:border-[#0D9488] hover:text-[#0D9488] transition-colors md:self-center"
          >
            <span>GitHub Open Source</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </footer>
  );
}
