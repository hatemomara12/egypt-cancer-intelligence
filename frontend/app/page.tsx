"use client";

import React, { useRef, useState } from "react";
import {
  Upload,
  FileText,
  Lock,
  Sparkles,
  Loader2,
  X,
  AlertCircle,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import {
  explainFile,
  explainText,
  type DetailLevel,
  type ExplainDomain,
  type ExplainResponse,
} from "@/lib/api";
import { EGYPT_GOVERNORATES } from "@/lib/governorates";
import { ConsentBanner } from "@/components/ConsentBanner";
import { ExplainResultCards } from "@/components/ExplainResultCards";
import { QuickGlossary } from "@/components/QuickGlossary";

const MAX_CLIENT_BYTES = 5 * 1024 * 1024;

export default function UnderstandReportPage() {
  const { lang } = useLanguage();
  const [domain, setDomain] = useState<ExplainDomain>("auto");
  const [inputMode, setInputMode] = useState<"file" | "text">("file");
  const [detailLevel, setDetailLevel] = useState<DetailLevel>("simple");
  const [governorate, setGovernorate] = useState<string>("");
  const [textInput, setTextInput] = useState<string>("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ExplainResponse | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleFileSelect = (file: File | null) => {
    setError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    if (file.size > MAX_CLIENT_BYTES) {
      setError(
        lang === "ar"
          ? "حجم الملف يتجاوز 5 ميجابايت. يُرجى اختيار ملف أصغر أو لصق النص مباشرةً."
          : "File size exceeds 5 MB. Please choose a smaller file or paste text directly."
      );
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const f = e.dataTransfer.files?.[0] ?? null;
    handleFileSelect(f);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResult(null);

    if (inputMode === "file") {
      if (!selectedFile) {
        setError(
          lang === "ar"
            ? "يُرجى اختيار صورة أو ملف PDF أولاً."
            : "Please select an image or PDF file first."
        );
        return;
      }
      setLoading(true);
      try {
        const res = await explainFile({
          file: selectedFile,
          domain,
          language: lang,
          detail_level: detailLevel,
          governorate: governorate || null,
          use_llm: true,
        });
        setResult(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to analyze file");
      } finally {
        setLoading(false);
      }
      return;
    }

    if (!textInput.trim()) {
      setError(
        lang === "ar"
          ? "يُرجى كتابة سؤالك أو لصق نص التقرير أولاً."
          : "Please enter a question or paste report text first."
      );
      return;
    }
    setLoading(true);
    try {
      const res = await explainText({
        text: textInput,
        domain,
        language: lang,
        detail_level: detailLevel,
        governorate: governorate || null,
        use_llm: true,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyze text");
    } finally {
      setLoading(false);
    }
  };

  const runQuickExample = async (sampleText: string, sampleDomain: ExplainDomain) => {
    setInputMode("text");
    setDomain(sampleDomain);
    setTextInput(sampleText);
    setError(null);
    setResult(null);
    setLoading(true);
    try {
      const res = await explainText({
        text: sampleText,
        domain: sampleDomain,
        language: lang,
        detail_level: detailLevel,
        governorate: governorate || null,
        use_llm: true,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setLoading(false);
    }
  };

  const quickExamples = [
    {
      id: "cardio",
      labelAr: "تحاليل دهون وسكر وكبد (LDL + HbA1c + AST)",
      labelEn: "Lipid, Sugar & Liver Labs (LDL + HbA1c + AST)",
      domain: "general" as ExplainDomain,
      textAr:
        "نتائج تحاليل تجريبية: الكوليسترول الضار LDL 185 mg/dL، السكر التراكمي HbA1c 7.4%، وإنزيم الكبد AST 85 U/L.",
      textEn:
        "Demo lab summary: LDL Cholesterol 185 mg/dL, HbA1c 7.4%, and AST 85 U/L.",
    },
    {
      id: "onco",
      labelAr: "تقرير أشعة ثدي تجريبي (BI-RADS 4B)",
      labelEn: "Synthetic Breast Mammogram (BI-RADS 4B)",
      domain: "oncology" as ExplainDomain,
      textAr:
        "SYNTHETIC_DEMO_ONLY | تقرير ماموجرام وسونار ثدي: كتلة يمنى مصنفة BI-RADS 4B مع توصية بأخذ عينة بإبرة (Core Needle Biopsy).",
      textEn:
        "SYNTHETIC_DEMO_ONLY | Bilateral digital mammogram & ultrasound: right breast lesion classified as BI-RADS 4B; ultrasound-guided core needle biopsy recommended.",
    },
    {
      id: "redflag",
      labelAr: "طوارئ كيماوي (سخونية 38.5)",
      labelEn: "Chemo Red Flag (Fever 38.5°C)",
      domain: "oncology" as ExplainDomain,
      textAr: "سخونية 38.5 بعد جلسة الكيماوي بـ 4 أيام مع رعشة",
      textEn: "Fever of 38.5 C and chills 4 days after chemotherapy session",
    },
  ];

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 sm:py-10">
      <ConsentBanner />

      {/* Calm 2-line Hero */}
      <div className="mb-7 text-center space-y-2">
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#1E3A5F]">
          {lang === "ar"
            ? "افهم تقريرك الطبي بوضوح وهدوء"
            : "Understand Your Medical Report with Calm Clarity"}
        </h1>
        <p className="mx-auto max-w-2xl text-sm sm:text-base text-slate-600">
          {lang === "ar"
            ? "شرح مبسّط وموثّق للتحاليل الروتينية والأشعات وتقارير الأورام، مع أسئلة جاهزة لزيارة طبيبك — بخصوصية تامة."
            : "Plain-language, source-grounded explanations for routine labs, radiology scans, and oncology reports — with zero data retention."}
        </p>
      </div>

      {/* Centered Single-Column Main Input Card */}
      <form
        onSubmit={handleSubmit}
        className="rounded-3xl border border-slate-200 bg-white p-5 sm:p-7 shadow-sm space-y-5"
      >
        {/* Domain Pills */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            {(
              [
                { key: "auto", ar: "تلقائي", en: "Auto Detect" },
                { key: "general", ar: "تحاليل وأشعات عامة", en: "General Labs & Scans" },
                { key: "oncology", ar: "الأورام", en: "Oncology" },
              ] as const
            ).map((pill) => (
              <button
                key={pill.key}
                type="button"
                onClick={() => setDomain(pill.key)}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                  domain === pill.key
                    ? "bg-[#1E3A5F] text-white"
                    : "border border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300"
                }`}
              >
                {lang === "ar" ? pill.ar : pill.en}
              </button>
            ))}
          </div>

          {/* Input Mode Tabs */}
          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1">
            <button
              type="button"
              onClick={() => {
                setInputMode("file");
                setError(null);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                inputMode === "file"
                  ? "bg-white text-[#0D9488] shadow-sm"
                  : "text-slate-600 hover:text-[#1E3A5F]"
              }`}
            >
              <Upload className="h-3.5 w-3.5" />
              <span>{lang === "ar" ? "رفع صورة أو PDF" : "Upload Image / PDF"}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setInputMode("text");
                setError(null);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                inputMode === "text"
                  ? "bg-white text-[#0D9488] shadow-sm"
                  : "text-slate-600 hover:text-[#1E3A5F]"
              }`}
            >
              <FileText className="h-3.5 w-3.5" />
              <span>{lang === "ar" ? "كتابة أو لصق نص" : "Type or Paste Text"}</span>
            </button>
          </div>
        </div>

        {/* File Upload OR Textarea */}
        {inputMode === "file" ? (
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className="cursor-pointer rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-6 text-center hover:border-[#0D9488] hover:bg-teal-50/30 transition-colors"
          >
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*,application/pdf"
              className="hidden"
              onChange={(e) => handleFileSelect(e.target.files?.[0] ?? null)}
            />
            {selectedFile ? (
              <div
                className="mx-auto flex max-w-md items-center justify-between gap-3 rounded-xl border border-teal-200 bg-white px-4 py-3 text-start shadow-sm"
                onClick={(e) => e.stopPropagation()}
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-[#1E3A5F]">{selectedFile.name}</p>
                  <p className="text-xs text-slate-500">
                    {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleFileSelect(null)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                  aria-label="Remove selected file"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <div className="space-y-2">
                <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-[#0D9488]">
                  <Upload className="h-6 w-6" />
                </span>
                <p className="text-sm font-semibold text-[#1E3A5F]">
                  {lang === "ar"
                    ? "اسحب ملف التقرير هنا أو اضغط لاختيار صورة / PDF من جهازك"
                    : "Drag & drop your report here, or tap to choose an image / PDF"}
                </p>
                <p className="text-xs text-slate-500">
                  {lang === "ar"
                    ? "PDF أو PNG / JPEG / WEBP (حد أقصى 5 ميجابايت · يُقرأ محلياً في الذاكرة فقط دون حفظ)"
                    : "PDF, PNG, JPEG, or WEBP (Max 5 MB · Extracted locally in RAM only, never saved)"}
                </p>
              </div>
            )}
          </div>
        ) : (
          <textarea
            rows={5}
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            placeholder={
              lang === "ar"
                ? "الصق نص التحليل أو تقرير الأشعة أو اكتب سؤالك الطبي هنا (مثال: LDL 185، HbA1c 7.4%، BI-RADS 4B)..."
                : "Paste your lab, radiology, or oncology excerpt, or ask a terminology question (e.g., LDL 185, HbA1c 7.4%, BI-RADS 4B)..."
            }
            className="w-full rounded-2xl border border-slate-200 bg-slate-50/50 p-4 text-sm text-slate-800 focus:border-[#0D9488] focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-500/20"
          />
        )}

        {/* Controls Row: Governorate + Detail Level + CTA */}
        <div className="grid gap-3 sm:grid-cols-3 sm:items-end">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">
              {lang === "ar" ? "المحافظة (اختياري — لأقرب مركز)" : "Governorate (Optional)"}
            </label>
            <select
              value={governorate}
              onChange={(e) => setGovernorate(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-medium text-slate-700 focus:border-[#0D9488] focus:outline-none"
            >
              <option value="">{lang === "ar" ? "بدون تحديد" : "None (Optional)"}</option>
              {EGYPT_GOVERNORATES.map((g) => (
                <option key={g.pcode} value={g.en}>
                  {lang === "ar" ? g.ar : g.en}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">
              {lang === "ar" ? "مستوى الشرح" : "Explanation Detail"}
            </label>
            <div className="grid grid-cols-2 rounded-xl border border-slate-200 bg-slate-50 p-1">
              <button
                type="button"
                onClick={() => setDetailLevel("simple")}
                className={`rounded-lg py-1.5 text-xs font-semibold transition-colors ${
                  detailLevel === "simple"
                    ? "bg-white text-[#1E3A5F] shadow-sm"
                    : "text-slate-500"
                }`}
              >
                {lang === "ar" ? "شرح مبسّط" : "Simple"}
              </button>
              <button
                type="button"
                onClick={() => setDetailLevel("detailed")}
                className={`rounded-lg py-1.5 text-xs font-semibold transition-colors ${
                  detailLevel === "detailed"
                    ? "bg-white text-[#1E3A5F] shadow-sm"
                    : "text-slate-500"
                }`}
              >
                {lang === "ar" ? "شرح علمي مفصل" : "Detailed"}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="inline-flex h-[42px] w-full items-center justify-center gap-2 rounded-xl bg-[#0D9488] px-5 text-sm font-bold text-white shadow-sm hover:bg-[#0F766E] disabled:opacity-60 transition-colors"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            <span>
              {loading
                ? lang === "ar"
                  ? "جارٍ التحليل الآمن..."
                  : "Analyzing Safely..."
                : lang === "ar"
                  ? "اشرح التقرير"
                  : "Explain Report"}
            </span>
          </button>
        </div>

        {/* Privacy Strip */}
        <div className="flex items-center gap-2 rounded-xl bg-emerald-50/70 px-3.5 py-2.5 text-xs text-emerald-900">
          <Lock className="h-4 w-4 shrink-0 text-[#059669]" />
          <span>
            {lang === "ar"
              ? "يتم إخفاء الاسم والرقم القومي ورقم الهاتف تلقائياً قبل التحليل، ولا يتم حفظ أي ملفات أو نصوص."
              : "Names, Egyptian National IDs, and phone numbers are automatically redacted before analysis; zero files or texts are stored."}
          </span>
        </div>

        {/* 3 Quick Example Chips */}
        <div className="space-y-2 border-t border-slate-100 pt-4">
          <p className="text-xs font-semibold text-slate-500">
            {lang === "ar" ? "جرّب مثالاً سريعاً فورياً:" : "Try an instant example:"}
          </p>
          <div className="flex flex-wrap gap-2">
            {quickExamples.map((ex) => (
              <button
                key={ex.id}
                type="button"
                disabled={loading}
                onClick={() => runQuickExample(lang === "ar" ? ex.textAr : ex.textEn, ex.domain)}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-[#1E3A5F] hover:border-[#0D9488] hover:bg-teal-50/50 hover:text-[#0D9488] transition-colors"
              >
                {lang === "ar" ? ex.labelAr : ex.labelEn}
              </button>
            ))}
          </div>
        </div>
      </form>

      {/* Error Alert */}
      {error && (
        <div className="mt-5 flex items-start gap-2.5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-[#DC2626]">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* 4-Card Structured Result Area */}
      {result && <ExplainResultCards result={result} lang={lang} />}

      {/* Quick Medical Glossary (Below the Fold) */}
      <QuickGlossary />
    </div>
  );
}
