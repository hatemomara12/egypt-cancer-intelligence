"use client";

import React, { useEffect, useState } from "react";
import { ShieldAlert, CheckCircle2 } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

const CONSENT_KEY = "wodouh_consent_v1";

export function ConsentBanner() {
  const { lang } = useLanguage();
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    try {
      const accepted = window.localStorage.getItem(CONSENT_KEY);
      if (accepted !== "accepted") {
        setVisible(true);
      }
    } catch {
      setVisible(true);
    }
  }, []);

  const handleAccept = () => {
    try {
      window.localStorage.setItem(CONSENT_KEY, "accepted");
    } catch {
      // ignore storage failure
    }
    setVisible(false);
  };

  if (!visible) return null;

  return (
    <div className="no-print mb-6 rounded-2xl border border-amber-200 bg-amber-50/90 p-4 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#D97706]" />
          <div className="text-sm text-slate-800 leading-relaxed">
            <p className="font-semibold text-[#1E3A5F]">
              {lang === "ar"
                ? "قبل البدء — للتوعية الصحية فقط"
                : "Before You Begin — Educational Clarity Only"}
            </p>
            <p className="mt-0.5 text-xs sm:text-sm text-slate-700">
              {lang === "ar"
                ? "أفهم أن منصة «وضوح» تساعدني على فهم مصطلحات التحاليل والأشعات وتجهيز أسئلة للطبيب فقط، وليست بديلاً عن التشخيص الطبي أو استشارة الطبيب المختص."
                : "I understand Wodouh explains lab, radiology, and oncology terms to help me prepare for my doctor visit, and is NOT a medical diagnosis or substitute for a physician."}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleAccept}
          className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl bg-[#0D9488] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0F766E] transition-colors"
        >
          <CheckCircle2 className="h-4 w-4" />
          <span>{lang === "ar" ? "فهمت، متابعة" : "I Understand, Continue"}</span>
        </button>
      </div>
    </div>
  );
}
