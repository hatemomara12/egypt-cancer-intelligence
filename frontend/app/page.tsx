"use client";

import React, { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Upload,
  FileText,
  Image as ImageIcon,
  Lock,
  Sparkles,
  X,
  AlertCircle,
  ShieldCheck,
  ScanLine,
  TestTube2,
  FileHeart,
  AlertTriangle,
  Camera,
  GitCompareArrows,
  Plus,
  Sun,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import {
  compareReports,
  explainFile,
  explainFiles,
  explainText,
  type CompareResponse,
  type DetailLevel,
  type ExplainDomain,
  type ExplainResponse,
} from "@/lib/api";
import { checkImageClarity } from "@/lib/imageCompress";
import { EGYPT_GOVERNORATES } from "@/lib/governorates";
import { ConsentBanner } from "@/components/ConsentBanner";
import { AnalysisStepper } from "@/components/AnalysisStepper";
import { ExplainResultCards } from "@/components/ExplainResultCards";
import { CompareResultCard } from "@/components/CompareResultCard";
import { QuickGlossary } from "@/components/QuickGlossary";

const MAX_CLIENT_BYTES = 5 * 1024 * 1024;
const MAX_MULTI_FILES = 3;

function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

interface PageFileItem {
  id: string;
  file: File;
  previewUrl: string | null;
  lowClarity: boolean;
}

export default function UnderstandReportPage() {
  const { lang } = useLanguage();

  // Primary Mode: Explain Report OR Compare 2 Reports
  const [deckMode, setDeckMode] = useState<"explain" | "compare">("explain");

  // Explain mode state
  const [domain, setDomain] = useState<ExplainDomain>("auto");
  const [inputMode, setInputMode] = useState<"file" | "text">("file");
  const [detailLevel, setDetailLevel] = useState<DetailLevel>("simple");
  const [governorate, setGovernorate] = useState<string>("");
  const [textInput, setTextInput] = useState<string>("");
  const [selectedPages, setSelectedPages] = useState<PageFileItem[]>([]);
  const [isDragging, setIsDragging] = useState(false);

  // Compare mode state
  const [compareInputKind, setCompareInputKind] = useState<"file" | "text">("file");
  const [olderFile, setOlderFile] = useState<File | null>(null);
  const [newerFile, setNewerFile] = useState<File | null>(null);
  const [olderText, setOlderText] = useState("");
  const [newerText, setNewerText] = useState("");
  const [compareResult, setCompareResult] = useState<CompareResponse | null>(null);

  // Shared execution state
  const [loading, setLoading] = useState(false);
  const [activeRequestIsFile, setActiveRequestIsFile] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ExplainResponse | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const olderInputRef = useRef<HTMLInputElement | null>(null);
  const newerInputRef = useRef<HTMLInputElement | null>(null);
  const pagesRef = useRef<PageFileItem[]>([]);
  pagesRef.current = selectedPages;

  useEffect(() => {
    return () => {
      for (const item of pagesRef.current) {
        if (item.previewUrl) URL.revokeObjectURL(item.previewUrl);
      }
    };
  }, []);

  const addPageFiles = async (incoming: FileList | File[]) => {
    setError(null);
    const arr = Array.from(incoming);
    if (arr.length === 0) return;

    const remainingSlots = MAX_MULTI_FILES - selectedPages.length;
    if (remainingSlots <= 0) {
      setError(
        lang === "ar"
          ? "الحد الأقصى هو 3 صفحات/ملفات للتقرير الواحد. احذف صفحة لإضافة أخرى."
          : "Maximum 3 pages/files per report. Remove one page to add another."
      );
      return;
    }

    const toProcess = arr.slice(0, remainingSlots);
    const nextItems: PageFileItem[] = [];

    for (const file of toProcess) {
      if (file.size > MAX_CLIENT_BYTES) {
        setError(
          lang === "ar"
            ? `الملف "${file.name}" يتجاوز 5 ميجابايت. يُرجى اختيار ملف أصغر.`
            : `"${file.name}" exceeds 5 MB. Please select a smaller file.`
        );
        continue;
      }
      const isImg = file.type.startsWith("image/");
      const previewUrl = isImg ? URL.createObjectURL(file) : null;
      const clarity = isImg ? await checkImageClarity(file) : { isLowClarity: false };
      nextItems.push({
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        file,
        previewUrl,
        lowClarity: clarity.isLowClarity,
      });
    }

    if (nextItems.length > 0) {
      setSelectedPages((prev) => [...prev, ...nextItems].slice(0, MAX_MULTI_FILES));
    }
  };

  const removePage = (id: string) => {
    setSelectedPages((prev) => {
      const target = prev.find((p) => p.id === id);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((p) => p.id !== id);
    });
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files?.length) {
      void addPageFiles(e.dataTransfer.files);
    }
  };

  const handleExplainSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResult(null);
    setCompareResult(null);

    if (inputMode === "file") {
      if (selectedPages.length === 0) {
        setError(
          lang === "ar"
            ? "يُرجى اختيار صورة أو ملف PDF واحد على الأقل (حتى 3 صفحات)."
            : "Please select at least 1 image or PDF file (up to 3 pages)."
        );
        return;
      }
      setActiveRequestIsFile(true);
      setLoading(true);
      try {
        const rawFiles = selectedPages.map((p) => p.file);
        const res =
          rawFiles.length === 1
            ? await explainFile({
                file: rawFiles[0],
                domain,
                language: lang,
                detail_level: detailLevel,
                governorate: governorate || null,
                use_llm: true,
              })
            : await explainFiles({
                files: rawFiles,
                domain,
                language: lang,
                detail_level: detailLevel,
                governorate: governorate || null,
                use_llm: true,
              });
        setResult(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to analyze report");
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
    setActiveRequestIsFile(false);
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

  const handleCompareSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResult(null);
    setCompareResult(null);

    if (compareInputKind === "file") {
      if (!olderFile || !newerFile) {
        setError(
          lang === "ar"
            ? "يُرجى رفع كلا التقريرين (التحليل الأقدم والتحليل الأحدث) للمقارنة."
            : "Please upload both an older report and a newer report to compare."
        );
        return;
      }
      setActiveRequestIsFile(true);
      setLoading(true);
      try {
        const res = await compareReports({
          olderFile,
          newerFile,
          language: lang,
          use_llm: true,
        });
        setCompareResult(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Comparison failed");
      } finally {
        setLoading(false);
      }
      return;
    }

    if (!olderText.trim() || !newerText.trim()) {
      setError(
        lang === "ar"
          ? "يُرجى لصق نص التحليل الأقدم والتحليل الأحدث للمقارنة."
          : "Please paste both the older and newer report texts."
      );
      return;
    }
    setActiveRequestIsFile(false);
    setLoading(true);
    try {
      const res = await compareReports({
        olderText,
        newerText,
        language: lang,
        use_llm: true,
      });
      setCompareResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed");
    } finally {
      setLoading(false);
    }
  };

  const runDemoComparison = async () => {
    const demoOld =
      lang === "ar"
        ? "تحليل قديم (منذ 3 أشهر): السكر التراكمي HbA1c 7.8%، الهيموجلوبين 10.2 g/dL، الكوليسترول الضار LDL 172 mg/dL، وإنزيم الكبد ALT 64 U/L."
        : "Older Lab (3 months ago): HbA1c 7.8%, Hemoglobin 10.2 g/dL, LDL 172 mg/dL, ALT 64 U/L.";
    const demoNew =
      lang === "ar"
        ? "تحليل حديث (اليوم): السكر التراكمي HbA1c 6.5%، الهيموجلوبين 12.1 g/dL، الكوليسترول الضار LDL 128 mg/dL، وإنزيم الكبد ALT 34 U/L."
        : "Newer Lab (Today): HbA1c 6.5%, Hemoglobin 12.1 g/dL, LDL 128 mg/dL, ALT 34 U/L.";

    setDeckMode("compare");
    setCompareInputKind("text");
    setOlderText(demoOld);
    setNewerText(demoNew);
    setError(null);
    setResult(null);
    setCompareResult(null);
    setActiveRequestIsFile(false);
    setLoading(true);
    try {
      const res = await compareReports({
        olderText: demoOld,
        newerText: demoNew,
        language: lang,
        use_llm: true,
      });
      setCompareResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo comparison failed");
    } finally {
      setLoading(false);
    }
  };

  const runQuickExample = async (sampleText: string, sampleDomain: ExplainDomain) => {
    setDeckMode("explain");
    setInputMode("text");
    setDomain(sampleDomain);
    setTextInput(sampleText);
    setError(null);
    setResult(null);
    setCompareResult(null);
    setActiveRequestIsFile(false);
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
      id: "general_lab",
      icon: TestTube2,
      labelAr: "صورة دم CBC + سكر تراكمي",
      labelEn: "CBC + HbA1c + Lipids",
      domain: "general" as ExplainDomain,
      textAr:
        "نتائج تحاليل تجريبية: الهيموجلوبين 10.8 g/dL، كرات الدم البيضاء WBC 6.8، الكوليسترول الضار LDL 185 mg/dL، السكر التراكمي HbA1c 7.4%، وإنزيم الكبد AST 85 U/L.",
      textEn:
        "Demo lab summary: Hemoglobin 10.8 g/dL, WBC 6.8, LDL Cholesterol 185 mg/dL, HbA1c 7.4%, and AST 85 U/L.",
    },
    {
      id: "general_rad",
      icon: ScanLine,
      labelAr: "رنين ركبة / سونار بطن",
      labelEn: "Knee MRI / Ultrasound",
      domain: "general" as ExplainDomain,
      textAr:
        "تقرير أشعة رنين مغناطيسي على الركبة: قطع جزئي بالقرن الخلفي للغضروف الهلالي الداخلي (Medial meniscus tear) مع ارتشاح مفصلي بسيط (Mild joint effusion)، والرباط الصليبي الأمامي سليم.",
      textEn:
        "Knee MRI Impression: Grade II/III tear of the posterior horn of the medial meniscus with mild joint effusion. Intact ACL and PCL ligaments.",
    },
    {
      id: "onco",
      icon: FileHeart,
      labelAr: "أشعة ثدي (BI-RADS 4B)",
      labelEn: "Mammogram (BI-RADS 4B)",
      domain: "oncology" as ExplainDomain,
      textAr:
        "تقرير ماموجرام وسونار ثدي (مثال تجريبي): كتلة يمنى مصنفة BI-RADS 4B مع توصية بأخذ عينة بإبرة (Core Needle Biopsy).",
      textEn:
        "Sample digital mammogram & ultrasound: right breast lesion classified as BI-RADS 4B; ultrasound-guided core needle biopsy recommended.",
    },
    {
      id: "redflag",
      icon: AlertTriangle,
      labelAr: "تنبيه طوارئ (سخونية 38.5)",
      labelEn: "Red Flag (Fever 38.5°C)",
      domain: "oncology" as ExplainDomain,
      textAr: "سخونية 38.5 بعد جلسة الكيماوي بـ 4 أيام مع رعشة",
      textEn: "Fever of 38.5 C and chills 4 days after chemotherapy session",
    },
  ];

  const hasLowClarityWarning = selectedPages.some((p) => p.lowClarity);
  const firstImagePreview = selectedPages.find((p) => p.previewUrl)?.previewUrl ?? null;
  const firstFileName = selectedPages[0]?.file.name ?? null;

  return (
    <div className="mx-auto max-w-3xl px-4 pb-12 pt-7 sm:px-6 sm:pt-9">
      <ConsentBanner />

      {/* 1. COMPACT CLINICAL HEADER (~115px — tool starts immediately above the fold) */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28 }}
        className="mb-6 text-center space-y-2.5"
      >
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#0F172A]">
          {lang === "ar"
            ? "افهم تحاليلك وأشعتك ببساطة"
            : "Understand Your Labs & Scans Simply"}
        </h1>
        <p className="mx-auto max-w-xl text-sm text-[#475569]">
          {lang === "ar"
            ? "ارفع صورة أو PDF لأي تحليل أو أشعة للحصول على شرح طبي مبسّط وأسئلة جاهزة لطبيبك."
            : "Upload any lab panel or radiology report for a calm plain-language explanation and questions for your doctor."}
        </p>

        {/* Minimal Inline Trust Row */}
        <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5 pt-0.5 text-xs font-medium text-slate-600">
          <span className="inline-flex items-center gap-1.5">
            <Lock className="h-3.5 w-3.5 text-[#059669]" />
            <span>{lang === "ar" ? "صفر تخزين" : "Zero storage"}</span>
          </span>
          <span className="text-slate-300" aria-hidden="true">•</span>
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-[#0F766E]" />
            <span>{lang === "ar" ? "إخفاء الهوية تلقائياً" : "Auto PII scrubbing"}</span>
          </span>
          <span className="text-slate-300" aria-hidden="true">•</span>
          <span className="inline-flex items-center gap-1.5">
            <TestTube2 className="h-3.5 w-3.5 text-[#0D9488]" />
            <span>{lang === "ar" ? "جميع التحاليل والأشعات" : "All labs & radiology"}</span>
          </span>
        </div>
      </motion.div>

      {/* 2. PRIMARY WHITE ELEVATED TOOL CARD */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, delay: 0.04 }}
        className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-5"
      >
        {/* Top Row: Segmented Mode Toggle («شرح تقرير» | «مقارنة تحليلين») + Text Toggle */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1">
            <button
              type="button"
              onClick={() => {
                setDeckMode("explain");
                setError(null);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs sm:text-sm font-bold transition-all ${
                deckMode === "explain"
                  ? "bg-white text-[#0F766E] shadow-sm ring-1 ring-teal-600/15"
                  : "text-slate-600 hover:text-[#0F172A]"
              }`}
            >
              <ScanLine className="h-4 w-4" />
              <span>{lang === "ar" ? "شرح تقرير" : "Explain Report"}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setDeckMode("compare");
                setError(null);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs sm:text-sm font-bold transition-all ${
                deckMode === "compare"
                  ? "bg-white text-[#0F766E] shadow-sm ring-1 ring-teal-600/15"
                  : "text-slate-600 hover:text-[#0F172A]"
              }`}
            >
              <GitCompareArrows className="h-4 w-4" />
              <span>{lang === "ar" ? "مقارنة تحليلين" : "Compare 2 Reports"}</span>
            </button>
          </div>

          {deckMode === "explain" ? (
            <button
              type="button"
              onClick={() => {
                setInputMode((m) => (m === "file" ? "text" : "file"));
                setError(null);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-[#0F766E] hover:bg-[#F0FDFA] transition-colors"
            >
              {inputMode === "file" ? (
                <>
                  <FileText className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "أو الصق نص التقرير" : "Or paste report text"}</span>
                </>
              ) : (
                <>
                  <Upload className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "العودة لرفع صورة / PDF" : "Switch to file upload"}</span>
                </>
              )}
            </button>
          ) : (
            <button
              type="button"
              onClick={() => {
                setCompareInputKind((k) => (k === "file" ? "text" : "file"));
                setError(null);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-[#0F766E] hover:bg-[#F0FDFA] transition-colors"
            >
              {compareInputKind === "file" ? (
                <>
                  <FileText className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "أو الصق نص التحليلين" : "Or paste both texts"}</span>
                </>
              ) : (
                <>
                  <Upload className="h-3.5 w-3.5" />
                  <span>{lang === "ar" ? "رفع ملفين (صور / PDF)" : "Upload 2 files"}</span>
                </>
              )}
            </button>
          )}
        </div>

        {/* =================== MODE 1: EXPLAIN SINGLE / MULTI-PAGE REPORT =================== */}
        {deckMode === "explain" ? (
          <form onSubmit={handleExplainSubmit} className="space-y-4">
            {inputMode === "file" ? (
              <div className="space-y-3">
                {/* Crisp Light Dashed Drop Zone */}
                <motion.div
                  animate={{ scale: isDragging ? 1.008 : 1 }}
                  transition={{ duration: 0.16 }}
                  onDragEnter={(e) => {
                    e.preventDefault();
                    setIsDragging(true);
                  }}
                  onDragOver={(e) => {
                    e.preventDefault();
                    if (!isDragging) setIsDragging(true);
                  }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={handleDrop}
                  onClick={() => {
                    if (selectedPages.length < MAX_MULTI_FILES) fileInputRef.current?.click();
                  }}
                  className={`cursor-pointer rounded-2xl border-2 border-dashed p-5 sm:p-7 text-center transition-all ${
                    isDragging
                      ? "border-teal-500 bg-[#F0FDFA] ring-4 ring-teal-500/10"
                      : selectedPages.length > 0
                        ? "border-teal-300 bg-[#F0FDFA]/40"
                        : "border-slate-300 bg-slate-50/70 hover:border-teal-500 hover:bg-teal-50/40"
                  }`}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept="image/*,application/pdf"
                    className="hidden"
                    onChange={(e) => {
                      if (e.target.files?.length) void addPageFiles(e.target.files);
                      e.target.value = "";
                    }}
                  />
                  <input
                    ref={cameraInputRef}
                    type="file"
                    accept="image/*"
                    capture="environment"
                    className="hidden"
                    onChange={(e) => {
                      if (e.target.files?.length) void addPageFiles(e.target.files);
                      e.target.value = "";
                    }}
                  />

                  {selectedPages.length > 0 ? (
                    <div className="space-y-3" onClick={(e) => e.stopPropagation()}>
                      <div className="grid gap-2.5 sm:grid-cols-3">
                        {selectedPages.map((item, idx) => (
                          <motion.div
                            key={item.id}
                            initial={{ opacity: 0, scale: 0.96 }}
                            animate={{ opacity: 1, scale: 1 }}
                            className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-2.5 text-start shadow-sm"
                          >
                            <div className="flex items-center gap-2.5 min-w-0">
                              {item.previewUrl ? (
                                // eslint-disable-next-line @next/next/no-img-element
                                <img
                                  src={item.previewUrl}
                                  alt={item.file.name}
                                  className="h-10 w-10 shrink-0 rounded-lg border border-slate-200 object-cover"
                                />
                              ) : (
                                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#F0FDFA] text-[#0F766E]">
                                  {item.file.type.startsWith("image/") ? (
                                    <ImageIcon className="h-4 w-4" />
                                  ) : (
                                    <FileText className="h-4 w-4" />
                                  )}
                                </span>
                              )}
                              <div className="min-w-0">
                                <span className="block text-[10px] font-bold text-[#0F766E]">
                                  {lang === "ar" ? `صفحة ${idx + 1}` : `Page ${idx + 1}`}
                                </span>
                                <p className="truncate text-xs font-bold text-[#0F172A]">{item.file.name}</p>
                                <p className="text-[10px] text-slate-500 tabular-nums">
                                  {formatFileSize(item.file.size)}
                                </p>
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={() => removePage(item.id)}
                              className="rounded-lg p-1 text-slate-400 hover:bg-rose-50 hover:text-[#E11D48]"
                              aria-label={`Remove page ${idx + 1}`}
                            >
                              <X className="h-4 w-4" />
                            </button>
                          </motion.div>
                        ))}

                        {selectedPages.length < MAX_MULTI_FILES && (
                          <button
                            type="button"
                            onClick={() => fileInputRef.current?.click()}
                            className="flex items-center justify-center gap-1.5 rounded-xl border border-dashed border-teal-400 bg-white p-3 text-xs font-bold text-[#0F766E] hover:bg-[#F0FDFA] transition-colors"
                          >
                            <Plus className="h-4 w-4" />
                            <span>
                              {lang === "ar"
                                ? `إضافة صفحة (${selectedPages.length}/${MAX_MULTI_FILES})`
                                : `Add Page (${selectedPages.length}/${MAX_MULTI_FILES})`}
                            </span>
                          </button>
                        )}
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F0FDFA] text-[#0F766E] ring-1 ring-teal-600/15">
                        <Upload className="h-6 w-6" />
                      </span>
                      <div className="space-y-1">
                        <p className="text-sm sm:text-base font-bold text-[#0F172A]">
                          {lang === "ar"
                            ? "اسحب صورة التحليل أو ملف PDF هنا"
                            : "Drag & drop your lab image or PDF here"}
                        </p>
                        <p className="text-xs text-[#475569]">
                          {lang === "ar"
                            ? "يدعم حتى 3 صفحات للتقرير الواحد · PDF / JPG / PNG / WEBP (حد أقصى 5 ميجابايت)"
                            : "Up to 3 pages per report · PDF, JPG, PNG, or WEBP (Max 5 MB per file)"}
                        </p>
                      </div>
                      <div
                        className="flex flex-wrap items-center justify-center gap-2.5 pt-1"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          type="button"
                          onClick={() => fileInputRef.current?.click()}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-[#0D9488] transition-colors"
                        >
                          <Upload className="h-3.5 w-3.5" />
                          <span>{lang === "ar" ? "اختر ملفاً من جهازك" : "Choose File"}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => cameraInputRef.current?.click()}
                          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-bold text-[#0F172A] hover:border-teal-500 hover:text-[#0F766E] transition-colors"
                        >
                          <Camera className="h-3.5 w-3.5 text-[#0F766E]" />
                          <span>{lang === "ar" ? "تصوير بالكاميرا" : "Take Photo"}</span>
                        </button>
                      </div>
                    </div>
                  )}
                </motion.div>

                {/* Camera shortcut when pages are already selected */}
                {selectedPages.length > 0 && (
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <button
                      type="button"
                      disabled={selectedPages.length >= MAX_MULTI_FILES}
                      onClick={() => cameraInputRef.current?.click()}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-bold text-[#0F172A] hover:border-teal-500 hover:text-[#0F766E] disabled:opacity-50 transition-colors"
                    >
                      <Camera className="h-3.5 w-3.5 text-[#0F766E]" />
                      <span>{lang === "ar" ? "تصوير صفحة إضافية بالكاميرا" : "Capture Another Page"}</span>
                    </button>
                    <span className="text-[11px] text-slate-500 tabular-nums">
                      {lang === "ar"
                        ? `${selectedPages.length} من ${MAX_MULTI_FILES} صفحات`
                        : `${selectedPages.length} / ${MAX_MULTI_FILES} pages`}
                    </span>
                  </div>
                )}

                {/* Non-Blocking Image Clarity Tip */}
                <AnimatePresence>
                  {hasLowClarityWarning && (
                    <motion.div
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-[#FFFBEB] p-3 text-xs text-amber-900"
                    >
                      <Sun className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" />
                      <span>
                        {lang === "ar"
                          ? "الصورة تبدو مهزوزة أو مظلمة قليلاً — يفضّل إعادة تصويرها في إضاءة أوضح لدقة أفضل (يمكنك المتابعة رغم ذلك)."
                          : "This photo looks slightly blurry or dark — retaking it in brighter light improves OCR accuracy (you can still submit)."}
                      </span>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            ) : (
              <textarea
                rows={4}
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                placeholder={
                  lang === "ar"
                    ? "الصق نص أي تحليل طبي أو تقرير أشعة هنا (مثال: CBC، HbA1c، TSH، سونار بطن، رنين ركبة، BI-RADS)..."
                    : "Paste any lab panel, radiology report, or oncology excerpt here (e.g., CBC, HbA1c, TSH, Ultrasound, Knee MRI, BI-RADS)..."
                }
                className="w-full rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-sm text-[#0F172A] placeholder:text-slate-400 focus:border-[#0D9488] focus:bg-white focus:outline-none focus:ring-2 focus:ring-teal-500/15"
              />
            )}

            {/* Compact Options + Primary Submit Row */}
            <div className="grid gap-3 sm:grid-cols-12 sm:items-end pt-1">
              <div className="sm:col-span-4">
                <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                  {lang === "ar" ? "المحافظة (اختياري)" : "Governorate (Optional)"}
                </label>
                <select
                  value={governorate}
                  onChange={(e) => setGovernorate(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-[#0F172A] focus:border-[#0D9488] focus:outline-none"
                >
                  <option value="">{lang === "ar" ? "بدون تحديد" : "None"}</option>
                  {EGYPT_GOVERNORATES.map((g) => (
                    <option key={g.pcode} value={g.en}>
                      {lang === "ar" ? g.ar : g.en}
                    </option>
                  ))}
                </select>
              </div>

              <div className="sm:col-span-4">
                <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                  {lang === "ar" ? "مستوى الشرح" : "Detail Level"}
                </label>
                <div className="grid grid-cols-2 rounded-xl border border-slate-200 bg-slate-50 p-1">
                  <button
                    type="button"
                    onClick={() => setDetailLevel("simple")}
                    className={`rounded-lg py-1.5 text-xs font-semibold transition-colors ${
                      detailLevel === "simple"
                        ? "bg-white text-[#0F766E] shadow-sm"
                        : "text-slate-500 hover:text-[#0F172A]"
                    }`}
                  >
                    {lang === "ar" ? "مبسّط" : "Simple"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setDetailLevel("detailed")}
                    className={`rounded-lg py-1.5 text-xs font-semibold transition-colors ${
                      detailLevel === "detailed"
                        ? "bg-white text-[#0F766E] shadow-sm"
                        : "text-slate-500 hover:text-[#0F172A]"
                    }`}
                  >
                    {lang === "ar" ? "مفصل" : "Detailed"}
                  </button>
                </div>
              </div>

              <div className="sm:col-span-4">
                <motion.button
                  type="submit"
                  whileTap={{ scale: 0.98 }}
                  disabled={loading}
                  className="inline-flex h-[40px] w-full items-center justify-center gap-2 rounded-xl bg-[#0F766E] px-5 text-sm font-bold text-white shadow-sm hover:bg-[#0D9488] disabled:opacity-60 transition-colors"
                >
                  <Sparkles className="h-4 w-4" />
                  <span>
                    {loading
                      ? lang === "ar"
                        ? "جارٍ التحليل..."
                        : "Analyzing..."
                      : lang === "ar"
                        ? "اشرح التقرير"
                        : "Explain Report"}
                  </span>
                </motion.button>
              </div>
            </div>
          </form>
        ) : (
          /* =================== MODE 2: COMPARE 2 REPORTS (OLD VS NEW) =================== */
          <form onSubmit={handleCompareSubmit} className="space-y-4">
            {compareInputKind === "file" ? (
              <div className="grid gap-3.5 sm:grid-cols-2">
                {/* Older Report Slot */}
                <div
                  onClick={() => olderInputRef.current?.click()}
                  className="cursor-pointer rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-5 text-center hover:border-teal-500 hover:bg-teal-50/30 transition-all"
                >
                  <input
                    ref={olderInputRef}
                    type="file"
                    accept="image/*,application/pdf"
                    className="hidden"
                    onChange={(e) => setOlderFile(e.target.files?.[0] ?? null)}
                  />
                  <span className="inline-flex rounded-full bg-slate-200/80 px-2.5 py-0.5 text-[10px] font-bold text-slate-700">
                    {lang === "ar" ? "1. التحليل الأقدم" : "1. Older Report"}
                  </span>
                  {olderFile ? (
                    <div
                      className="mt-3 flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-start shadow-sm"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <span className="truncate text-xs font-bold text-[#0F172A]">{olderFile.name}</span>
                      <button
                        type="button"
                        onClick={() => setOlderFile(null)}
                        className="text-slate-400 hover:text-[#E11D48]"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  ) : (
                    <div className="mt-3 space-y-1">
                      <Upload className="mx-auto h-6 w-6 text-slate-400" />
                      <p className="text-xs font-bold text-[#0F172A]">
                        {lang === "ar" ? "ارفع التحليل الأقدم" : "Upload older report"}
                      </p>
                      <p className="text-[11px] text-slate-500">PDF / PNG / JPG</p>
                    </div>
                  )}
                </div>

                {/* Newer Report Slot */}
                <div
                  onClick={() => newerInputRef.current?.click()}
                  className="cursor-pointer rounded-2xl border-2 border-dashed border-teal-300 bg-[#F0FDFA]/50 p-5 text-center hover:border-teal-500 hover:bg-[#F0FDFA] transition-all"
                >
                  <input
                    ref={newerInputRef}
                    type="file"
                    accept="image/*,application/pdf"
                    className="hidden"
                    onChange={(e) => setNewerFile(e.target.files?.[0] ?? null)}
                  />
                  <span className="inline-flex rounded-full bg-teal-100 px-2.5 py-0.5 text-[10px] font-bold text-[#0F766E]">
                    {lang === "ar" ? "2. التحليل الأحدث" : "2. Newer Report"}
                  </span>
                  {newerFile ? (
                    <div
                      className="mt-3 flex items-center justify-between gap-2 rounded-xl border border-teal-200 bg-white px-3 py-2 text-start shadow-sm"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <span className="truncate text-xs font-bold text-[#0F172A]">{newerFile.name}</span>
                      <button
                        type="button"
                        onClick={() => setNewerFile(null)}
                        className="text-slate-400 hover:text-[#E11D48]"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  ) : (
                    <div className="mt-3 space-y-1">
                      <Upload className="mx-auto h-6 w-6 text-[#0F766E]" />
                      <p className="text-xs font-bold text-[#0F172A]">
                        {lang === "ar" ? "ارفع التحليل الأحدث" : "Upload newer report"}
                      </p>
                      <p className="text-[11px] text-slate-500">PDF / PNG / JPG</p>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="grid gap-3.5 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-bold text-slate-700">
                    {lang === "ar" ? "1. نص التحليل الأقدم" : "1. Older Report Text"}
                  </label>
                  <textarea
                    rows={4}
                    value={olderText}
                    onChange={(e) => setOlderText(e.target.value)}
                    placeholder={lang === "ar" ? "مثال: HbA1c 7.8%، الهيموجلوبين 10.2..." : "e.g., HbA1c 7.8%, Hemoglobin 10.2..."}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs text-[#0F172A] focus:border-[#0D9488] focus:bg-white focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1.5 block text-xs font-bold text-[#0F766E]">
                    {lang === "ar" ? "2. نص التحليل الأحدث" : "2. Newer Report Text"}
                  </label>
                  <textarea
                    rows={4}
                    value={newerText}
                    onChange={(e) => setNewerText(e.target.value)}
                    placeholder={lang === "ar" ? "مثال: HbA1c 6.5%، الهيموجلوبين 12.1..." : "e.g., HbA1c 6.5%, Hemoglobin 12.1..."}
                    className="w-full rounded-xl border border-teal-200 bg-[#F0FDFA]/40 p-3 text-xs text-[#0F172A] focus:border-[#0D9488] focus:bg-white focus:outline-none"
                  />
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <button
                type="button"
                disabled={loading}
                onClick={() => void runDemoComparison()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 bg-[#F0FDFA] px-3.5 py-2 text-xs font-bold text-[#0F766E] hover:bg-teal-100/70 transition-colors"
              >
                <GitCompareArrows className="h-3.5 w-3.5" />
                <span>
                  {lang === "ar"
                    ? "مثال مقارنة: HbA1c 7.8% ← 6.5% و Hb 10.2 ← 12.1"
                    : "Demo Compare: HbA1c 7.8% -> 6.5% & Hb 10.2 -> 12.1"}
                </span>
              </button>

              <motion.button
                type="submit"
                whileTap={{ scale: 0.98 }}
                disabled={loading}
                className="inline-flex h-[40px] items-center justify-center gap-2 rounded-xl bg-[#0F766E] px-6 text-sm font-bold text-white shadow-sm hover:bg-[#0D9488] disabled:opacity-60 transition-colors"
              >
                <GitCompareArrows className="h-4 w-4" />
                <span>
                  {loading
                    ? lang === "ar"
                      ? "جارٍ المقارنة..."
                      : "Comparing..."
                    : lang === "ar"
                      ? "قارن التحليلين"
                      : "Compare Reports"}
                </span>
              </motion.button>
            </div>
          </form>
        )}
      </motion.div>

      {/* 3. COMPACT 1-CLICK DEMO PILLS STRIP (Directly Below Tool Card) */}
      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
        <span className="text-xs font-semibold text-slate-500">
          {lang === "ar" ? "أمثلة سريعة:" : "Try instantly:"}
        </span>
        {quickExamples.map((ex) => {
          const Icon = ex.icon;
          return (
            <button
              key={ex.id}
              type="button"
              disabled={loading}
              onClick={() => runQuickExample(lang === "ar" ? ex.textAr : ex.textEn, ex.domain)}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:border-teal-500 hover:bg-[#F0FDFA] hover:text-[#0F766E] disabled:opacity-50 transition-colors"
            >
              <Icon className="h-3.5 w-3.5 text-[#0D9488]" />
              <span>{lang === "ar" ? ex.labelAr : ex.labelEn}</span>
            </button>
          );
        })}
      </div>

      {/* Error Alert */}
      <AnimatePresence>
        {error && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            className="mt-5 flex items-start gap-2.5 rounded-2xl border border-rose-200 bg-[#FFF1F2] p-4 text-sm text-[#E11D48]"
          >
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
            <span>{error}</span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Active Multi-Step Stepper OR Results */}
      <AnimatePresence mode="wait">
        {loading ? (
          <AnalysisStepper
            key="stepper"
            lang={lang}
            isFileUpload={activeRequestIsFile}
            previewUrl={deckMode === "explain" && activeRequestIsFile ? firstImagePreview : null}
            fileName={deckMode === "explain" && activeRequestIsFile ? firstFileName : null}
          />
        ) : compareResult ? (
          <CompareResultCard key="compare-results" result={compareResult} lang={lang} />
        ) : result ? (
          <ExplainResultCards key="results" result={result} lang={lang} />
        ) : null}
      </AnimatePresence>

      {/* Quick Medical Glossary (Below the Fold) */}
      <QuickGlossary />
    </div>
  );
}
