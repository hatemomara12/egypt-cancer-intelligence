"use client";

import React, { useEffect, useState } from "react";
import {
  Thermometer,
  Lock,
  Trash2,
  AlertTriangle,
  ShieldAlert,
  CheckCircle2,
  PhoneCall,
  Copy,
  Check,
  Printer,
  Calendar,
  Loader2,
  X,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import {
  checkChemoEntry,
  type ChemoCheckResponse,
  type SeverityLevel,
} from "@/lib/api";

const STORAGE_KEY = "wodouh_chemo_logs_v1";

interface SymptomOption {
  key: string;
  ar: string;
  en: string;
}

const SYMPTOMS_LIST: SymptomOption[] = [
  { key: "nausea", ar: "غثيان", en: "Nausea" },
  { key: "vomiting", ar: "قيء", en: "Vomiting" },
  { key: "fatigue", ar: "إرهاق وتعب", en: "Fatigue" },
  { key: "mouth_sores", ar: "قرح الفم", en: "Mouth Sores" },
  { key: "diarrhea", ar: "إسهال", en: "Diarrhea" },
  { key: "constipation", ar: "إمساك", en: "Constipation" },
  { key: "neuropathy", ar: "تنميل الأطراف", en: "Neuropathy" },
  { key: "appetite_loss", ar: "فقدان الشهية", en: "Appetite Loss" },
  { key: "pain", ar: "ألم", en: "Pain" },
  { key: "shortness_of_breath", ar: "ضيق تنفس", en: "Shortness of Breath" },
  { key: "chest_pain", ar: "ألم في الصدر", en: "Chest Pain" },
  { key: "bleeding", ar: "نزيف", en: "Bleeding" },
];

interface StoredLogEntry {
  id: string;
  date: string;
  cycle_number: number;
  days_since_session: number;
  temperature_c: number | null;
  symptoms: Array<{ name: string; severity: SeverityLevel }>;
  notes: string;
  triage_level: ChemoCheckResponse["triage_level"];
  headline: string;
  triggered_rules: string[];
}

export default function ChemoTrackerPage() {
  const { lang } = useLanguage();
  const [cycleNumber, setCycleNumber] = useState(1);
  const [daysSince, setDaysSince] = useState(3);
  const [dateStr, setDateStr] = useState(() => new Date().toISOString().slice(0, 10));
  const [tempInput, setTempInput] = useState("37.0");
  const [selectedSymptoms, setSelectedSymptoms] = useState<Record<string, SeverityLevel>>({});
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [latestCheck, setLatestCheck] = useState<ChemoCheckResponse | null>(null);
  const [logs, setLogs] = useState<StoredLogEntry[]>([]);
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [copiedSummary, setCopiedSummary] = useState(false);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as StoredLogEntry[];
        if (Array.isArray(parsed)) setLogs(parsed);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const persistLogs = (next: StoredLogEntry[]) => {
    setLogs(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const toggleSymptom = (key: string) => {
    setSelectedSymptoms((prev) => {
      const next = { ...prev };
      if (next[key]) {
        delete next[key];
      } else {
        next[key] = "mild";
      }
      return next;
    });
  };

  const setSymptomSeverity = (key: string, severity: SeverityLevel) => {
    setSelectedSymptoms((prev) => ({ ...prev, [key]: severity }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const parsedTemp = tempInput.trim() ? Number(tempInput) : null;
    if (parsedTemp !== null && (Number.isNaN(parsedTemp) || parsedTemp < 34 || parsedTemp > 43.5)) {
      setError(
        lang === "ar"
          ? "يرجى إدخال درجة حرارة صحيحة بين 34 و 43.5 درجة مئوية."
          : "Please enter a valid temperature between 34.0 and 43.5 °C."
      );
      return;
    }

    const symptomsArr = Object.entries(selectedSymptoms).map(([name, severity]) => ({
      name,
      severity,
    }));

    setLoading(true);
    try {
      const res = await checkChemoEntry({
        cycle_number: cycleNumber,
        days_since_session: daysSince,
        temperature_c: parsedTemp,
        symptoms: symptomsArr,
        notes: notes.trim() || null,
        language: lang,
      });
      setLatestCheck(res);

      const newEntry: StoredLogEntry = {
        id: `${Date.now()}`,
        date: dateStr,
        cycle_number: cycleNumber,
        days_since_session: daysSince,
        temperature_c: parsedTemp,
        symptoms: symptomsArr,
        notes: res.redacted_notes || "",
        triage_level: res.triage_level,
        headline: res.headline,
        triggered_rules: res.triggered_rules,
      };
      persistLogs([newEntry, ...logs]);
      setNotes("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to evaluate entry");
    } finally {
      setLoading(false);
    }
  };

  const handleClearLogs = () => {
    persistLogs([]);
    setLatestCheck(null);
  };

  const symLabel = (key: string) => {
    const found = SYMPTOMS_LIST.find((s) => s.key === key);
    if (!found) return key;
    return lang === "ar" ? found.ar : found.en;
  };

  const sevLabel = (sev: SeverityLevel) => {
    if (lang === "ar") {
      return sev === "mild" ? "خفيف" : sev === "moderate" ? "متوسط" : "شديد";
    }
    return sev.charAt(0).toUpperCase() + sev.slice(1);
  };

  const buildClinicSummaryText = () => {
    const header =
      lang === "ar"
        ? "*ملخص متابعة جلسات الكيماوي — منصة وضوح*"
        : "*Chemotherapy Symptom Log Summary — Wodouh*";
    const lines = logs.slice(0, 14).map((entry) => {
      const syms =
        entry.symptoms.length > 0
          ? entry.symptoms.map((s) => `${symLabel(s.name)} (${sevLabel(s.severity)})`).join("، ")
          : lang === "ar"
            ? "لا توجد أعراض مسجلة"
            : "No symptoms logged";
      const tempTxt = entry.temperature_c !== null ? `${entry.temperature_c.toFixed(1)}°C` : "—";
      const flag = entry.triage_level === "EMERGENCY_RED_FLAG" ? " [RED FLAG]" : "";
      return `- ${entry.date} | ${lang === "ar" ? `الدورة ${entry.cycle_number}، يوم ${entry.days_since_session}` : `Cycle ${entry.cycle_number}, Day ${entry.days_since_session}`} | ${tempTxt} | ${syms}${flag}`;
    });
    return [header, "", ...lines].join("\n");
  };

  const handleCopySummary = async () => {
    try {
      await navigator.clipboard.writeText(buildClinicSummaryText());
      setCopiedSummary(true);
      setTimeout(() => setCopiedSummary(false), 2000);
    } catch {
      // ignore
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 sm:py-10 space-y-6">
      <div className="space-y-2 text-center">
        <h1 className="text-2xl sm:text-3xl font-bold text-[#1E3A5F]">
          {lang === "ar" ? "متابعة أعراض الكيماوي اليومية" : "Daily Chemotherapy Symptom Tracker"}
        </h1>
        <p className="mx-auto max-w-2xl text-sm text-slate-600">
          {lang === "ar"
            ? "سجّل حرارتك وأعراضك في 30 ثانية للحصول على فحص أمان فوري وتجهيز ملخص واضح لطبيب الأورام."
            : "Log temperature and symptoms in 30 seconds for instant red-flag triage and a clinic-ready summary."}
        </p>
      </div>

      {/* Local-Only Privacy Banner */}
      <div className="flex flex-col gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-2.5 text-xs text-emerald-950 leading-relaxed">
          <Lock className="mt-0.5 h-4 w-4 shrink-0 text-[#059669]" />
          <div>
            <p className="font-bold text-[#059669]">
              {lang === "ar"
                ? "سجلك محفوظ على جهازك فقط (Local Storage)"
                : "Stored Locally on Your Device Only (Browser localStorage)"}
            </p>
            <p className="text-emerald-900">
              {lang === "ar"
                ? "لا يتم حفظ أي سجلات على خادم «وضوح». (المزامنة السحابية الاختيارية قادمة في المرحلة الثالثة)."
                : "Zero logs are stored on Wodouh servers. (Optional cloud account sync is planned for Phase 3)."}
            </p>
          </div>
        </div>

        {logs.length > 0 && (
          <button
            type="button"
            onClick={handleClearLogs}
            className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl border border-red-200 bg-white px-3 py-1.5 text-xs font-semibold text-[#DC2626] hover:bg-red-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>{lang === "ar" ? "مسح سجلي بالكامل" : "Clear My Log"}</span>
          </button>
        )}
      </div>

      {/* 30-Second Quick-Log Card */}
      <form
        onSubmit={handleSubmit}
        className="rounded-3xl border border-slate-200 bg-white p-5 sm:p-7 shadow-sm space-y-5"
      >
        <div className="grid gap-3 sm:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">
              {lang === "ar" ? "رقم الدورة (Cycle)" : "Cycle Number"}
            </label>
            <input
              type="number"
              min={1}
              max={99}
              value={cycleNumber}
              onChange={(e) => setCycleNumber(Math.max(1, Number(e.target.value) || 1))}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-800 focus:border-[#0D9488] focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">
              {lang === "ar" ? "أيام منذ الجلسة" : "Days Since Session"}
            </label>
            <input
              type="number"
              min={0}
              max={365}
              value={daysSince}
              onChange={(e) => setDaysSince(Math.max(0, Number(e.target.value) || 0))}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-800 focus:border-[#0D9488] focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">
              {lang === "ar" ? "التاريخ" : "Date"}
            </label>
            <input
              type="date"
              value={dateStr}
              onChange={(e) => setDateStr(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-800 focus:border-[#0D9488] focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 flex items-center gap-1 text-xs font-semibold text-slate-600">
              <Thermometer className="h-3.5 w-3.5 text-[#DC2626]" />
              <span>{lang === "ar" ? "درجة الحرارة (°C)" : "Temperature (°C)"}</span>
            </label>
            <input
              type="number"
              step="0.1"
              min={34}
              max={43.5}
              value={tempInput}
              onChange={(e) => setTempInput(e.target.value)}
              placeholder="37.0"
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-semibold text-[#1E3A5F] focus:border-[#0D9488] focus:outline-none"
            />
          </div>
        </div>

        {/* Tap-to-Select Symptom Chips */}
        <div className="space-y-2.5">
          <p className="text-xs font-bold text-[#1E3A5F]">
            {lang === "ar" ? "اختر الأعراض الحالية وحدد شدتها:" : "Tap any symptoms and select severity:"}
          </p>
          <div className="flex flex-wrap gap-2">
            {SYMPTOMS_LIST.map((sym) => {
              const active = Boolean(selectedSymptoms[sym.key]);
              return (
                <button
                  key={sym.key}
                  type="button"
                  onClick={() => toggleSymptom(sym.key)}
                  className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                    active
                      ? "bg-[#0D9488] text-white"
                      : "border border-slate-200 bg-slate-50 text-slate-700 hover:border-[#0D9488]"
                  }`}
                >
                  {lang === "ar" ? sym.ar : sym.en}
                </button>
              );
            })}
          </div>

          {Object.keys(selectedSymptoms).length > 0 && (
            <div className="mt-3 space-y-2 rounded-2xl border border-slate-200 bg-slate-50/70 p-3.5">
              {Object.entries(selectedSymptoms).map(([key, sev]) => (
                <div key={key} className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold text-[#1E3A5F]">{symLabel(key)}</span>
                  <div className="inline-flex rounded-xl border border-slate-200 bg-white p-0.5">
                    {(["mild", "moderate", "severe"] as const).map((lvl) => (
                      <button
                        key={lvl}
                        type="button"
                        onClick={() => setSymptomSeverity(key, lvl)}
                        className={`rounded-lg px-3 py-1 text-[11px] font-semibold transition-colors ${
                          sev === lvl
                            ? lvl === "severe"
                              ? "bg-[#DC2626] text-white"
                              : lvl === "moderate"
                                ? "bg-[#D97706] text-white"
                                : "bg-[#0D9488] text-white"
                            : "text-slate-600 hover:bg-slate-100"
                        }`}
                      >
                        {sevLabel(lvl)}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Optional Note */}
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600">
            {lang === "ar" ? "ملاحظة قصيرة (اختياري — يتم إخفاء أي بيانات شخصية تلقائياً)" : "Short Note (Optional — PII auto-scrubbed)"}
          </label>
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder={lang === "ar" ? "مثال: قلة شهية صباحاً وتحسن مع السوائل..." : "e.g., Mild fatigue in morning, improved with rest..."}
            className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-800 focus:border-[#0D9488] focus:outline-none"
          />
        </div>

        {error && (
          <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-[#DC2626]">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#0D9488] py-3 text-sm font-bold text-white hover:bg-[#0F766E] disabled:opacity-60 transition-colors"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{lang === "ar" ? "فحص الأمان وحفظ في سجل جهازي" : "Run Safety Check & Save Locally"}</span>
        </button>
      </form>

      {/* Immediate Safety Triage Banner */}
      {latestCheck && (
        <div
          className={`rounded-2xl border-2 p-5 shadow-sm space-y-3 ${
            latestCheck.triage_level === "EMERGENCY_RED_FLAG"
              ? "border-[#DC2626] bg-red-50"
              : latestCheck.triage_level === "CONTACT_ONCOLOGIST_SOON"
                ? "border-[#D97706] bg-amber-50"
                : "border-teal-300 bg-teal-50/70"
          }`}
        >
          <div className="flex items-start gap-3">
            {latestCheck.triage_level === "EMERGENCY_RED_FLAG" ? (
              <AlertTriangle className="mt-0.5 h-6 w-6 shrink-0 text-[#DC2626]" />
            ) : latestCheck.triage_level === "CONTACT_ONCOLOGIST_SOON" ? (
              <ShieldAlert className="mt-0.5 h-6 w-6 shrink-0 text-[#D97706]" />
            ) : (
              <CheckCircle2 className="mt-0.5 h-6 w-6 shrink-0 text-[#0D9488]" />
            )}
            <div className="space-y-2 flex-1">
              <h2 className="text-base font-bold text-[#1E3A5F]">{latestCheck.headline}</h2>
              <ul className="space-y-1.5 text-sm text-slate-800 leading-relaxed">
                {latestCheck.guidance.map((g, i) => (
                  <li key={i} className="ms-4 list-disc">
                    {g}
                  </li>
                ))}
              </ul>

              {latestCheck.emergency_contacts && (
                <div className="flex flex-wrap gap-2 pt-2">
                  <a
                    href={`tel:${latestCheck.emergency_contacts.egypt_ambulance}`}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#DC2626] px-4 py-2 text-xs font-bold text-white"
                  >
                    <PhoneCall className="h-3.5 w-3.5" />
                    <span>
                      {lang === "ar"
                        ? `الإسعاف: ${latestCheck.emergency_contacts.egypt_ambulance}`
                        : `Ambulance: ${latestCheck.emergency_contacts.egypt_ambulance}`}
                    </span>
                  </a>
                  <a
                    href={`tel:${latestCheck.emergency_contacts.egypt_moh_hotline}`}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-white px-4 py-2 text-xs font-bold text-[#DC2626]"
                  >
                    <PhoneCall className="h-3.5 w-3.5" />
                    <span>
                      {lang === "ar"
                        ? `وزارة الصحة: ${latestCheck.emergency_contacts.egypt_moh_hotline}`
                        : `MOH Hotline: ${latestCheck.emergency_contacts.egypt_moh_hotline}`}
                    </span>
                  </a>
                </div>
              )}

              <p className="pt-1 text-xs text-slate-500">{latestCheck.disclaimer}</p>
            </div>
          </div>
        </div>
      )}

      {/* Session Timeline + 1-Click Clinic Summary */}
      <section className="space-y-4 pt-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-bold text-[#1E3A5F]">
            {lang === "ar" ? `سجل جلساتي (${logs.length})` : `My Local Session Timeline (${logs.length})`}
          </h2>
          {logs.length > 0 && (
            <button
              type="button"
              onClick={() => setSummaryOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1E3A5F] px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Printer className="h-3.5 w-3.5" />
              <span>{lang === "ar" ? "جهّز ملخص للدكتور" : "Prepare Doctor Summary"}</span>
            </button>
          )}
        </div>

        {logs.length === 0 ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            {lang === "ar"
              ? "لا توجد إدخالات مسجلة بعد. ابدأ بتسجيل حرارتك وأعراضك اليوم."
              : "No local entries yet. Log today's temperature and symptoms above."}
          </div>
        ) : (
          <div className="space-y-3">
            {logs.map((entry) => {
              const hasFever = entry.temperature_c !== null && entry.temperature_c >= 38.0;
              const isRed = entry.triage_level === "EMERGENCY_RED_FLAG" || hasFever;
              const isAmber = entry.triage_level === "CONTACT_ONCOLOGIST_SOON";
              return (
                <div
                  key={entry.id}
                  className={`rounded-2xl border bg-white p-4 shadow-sm ${
                    isRed
                      ? "border-red-300 bg-red-50/30"
                      : isAmber
                        ? "border-amber-300 bg-amber-50/20"
                        : "border-slate-200"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-xs font-bold text-[#1E3A5F]">
                      <Calendar className="h-4 w-4 text-[#0D9488]" />
                      <span>{entry.date}</span>
                      <span className="text-slate-400">·</span>
                      <span>
                        {lang === "ar"
                          ? `الدورة ${entry.cycle_number} (يوم ${entry.days_since_session})`
                          : `Cycle ${entry.cycle_number} (Day ${entry.days_since_session})`}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      {entry.temperature_c !== null && (
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                            hasFever ? "bg-[#DC2626] text-white" : "bg-slate-100 text-slate-700"
                          }`}
                        >
                          {entry.temperature_c.toFixed(1)}°C
                        </span>
                      )}
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          isRed
                            ? "bg-red-100 text-[#DC2626]"
                            : isAmber
                              ? "bg-amber-100 text-[#D97706]"
                              : "bg-teal-50 text-[#0D9488]"
                        }`}
                      >
                        {entry.triage_level === "EMERGENCY_RED_FLAG"
                          ? lang === "ar"
                            ? "طوارئ"
                            : "Red Flag"
                          : entry.triage_level === "CONTACT_ONCOLOGIST_SOON"
                            ? lang === "ar"
                              ? "تواصل قريباً"
                              : "Contact Soon"
                            : lang === "ar"
                              ? "روتيني"
                              : "Routine"}
                      </span>
                    </div>
                  </div>
                  {entry.symptoms.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {entry.symptoms.map((s, i) => (
                        <span
                          key={i}
                          className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs text-slate-700"
                        >
                          {symLabel(s.name)} — <b>{sevLabel(s.severity)}</b>
                        </span>
                      ))}
                    </div>
                  )}
                  {entry.notes && <p className="mt-2 text-xs text-slate-600">{entry.notes}</p>}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Printable / WhatsApp Summary Modal */}
      {summaryOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-[#1E3A5F]">
                {lang === "ar" ? "ملخص متابعة الكيماوي للطبيب" : "Chemotherapy Log Summary for Doctor"}
              </h3>
              <button
                type="button"
                onClick={() => setSummaryOpen(false)}
                className="no-print rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <pre className="mt-4 whitespace-pre-wrap rounded-xl bg-slate-50 p-4 text-xs text-slate-800 leading-relaxed">
              {buildClinicSummaryText()}
            </pre>
            <div className="no-print mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={handleCopySummary}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-[#1E3A5F] hover:border-[#0D9488]"
              >
                {copiedSummary ? <Check className="h-4 w-4 text-[#059669]" /> : <Copy className="h-4 w-4" />}
                <span>{copiedSummary ? (lang === "ar" ? "تم النسخ" : "Copied") : lang === "ar" ? "نسخ للواتساب" : "Copy WhatsApp Text"}</span>
              </button>
              <button
                type="button"
                onClick={() => window.print()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0D9488] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0F766E]"
              >
                <Printer className="h-4 w-4" />
                <span>{lang === "ar" ? "طباعة" : "Print"}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
