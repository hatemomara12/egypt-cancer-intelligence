"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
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
  Cloud,
  CloudOff,
  LogOut,
  UploadCloud,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { localizeAuthError, useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import {
  checkChemoEntry,
  type ChemoCheckResponse,
  type SeverityLevel,
} from "@/lib/api";
import {
  deleteMyChemoData,
  fetchCloudChemoLogs,
  insertCloudChemoLog,
  syncLocalLogsToCloud,
  type TrackerLogEntry,
} from "@/lib/supabase";
import { ChemoTrendChart } from "@/components/ChemoTrendChart";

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

function readLocalLogs(): TrackerLogEntry[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as TrackerLogEntry[];
    return Array.isArray(parsed)
      ? parsed.map((item) => ({ ...item, source: "local" as const }))
      : [];
  } catch {
    return [];
  }
}

function writeLocalLogs(next: TrackerLogEntry[]) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // ignore storage quota errors
  }
}

export default function ChemoTrackerPage() {
  const { lang } = useLanguage();
  const { showToast } = useToast();
  const {
    user,
    loading: authLoading,
    isSupabaseEnabled,
    signInWithOtp,
    signInWithPassword,
    signUpWithPassword,
    resetPasswordForEmail,
    signOut,
  } = useAuth();

  // Tracker form state
  const [cycleNumber, setCycleNumber] = useState(1);
  const [daysSince, setDaysSince] = useState(3);
  const [dateStr, setDateStr] = useState(() => new Date().toISOString().slice(0, 10));
  const [tempInput, setTempInput] = useState("37.0");
  const [selectedSymptoms, setSelectedSymptoms] = useState<Record<string, SeverityLevel>>({});
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [latestCheck, setLatestCheck] = useState<ChemoCheckResponse | null>(null);

  // Storage & Cloud Sync state
  const [localLogs, setLocalLogs] = useState<TrackerLogEntry[]>([]);
  const [cloudLogs, setCloudLogs] = useState<TrackerLogEntry[]>([]);
  const [cloudBusy, setCloudBusy] = useState(false);
  const [cloudNotice, setCloudNotice] = useState<string | null>(null);
  const [cloudError, setCloudError] = useState<string | null>(null);
  const [syncPanelOpen, setSyncPanelOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"otp" | "signin" | "signup" | "forgot">("otp");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [pdplConsent, setPdplConsent] = useState(false);

  // Summary modal state
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [copiedSummary, setCopiedSummary] = useState(false);

  useEffect(() => {
    setLocalLogs(readLocalLogs());
    if (typeof window !== "undefined") {
      const authParam = new URLSearchParams(window.location.search).get("auth");
      if (authParam === "forgot") {
        setSyncPanelOpen(true);
        setAuthMode("forgot");
      } else if (authParam === "signin") {
        setSyncPanelOpen(true);
        setAuthMode("signin");
      }
    }
  }, []);

  const refreshCloudLogs = useCallback(async () => {
    if (!user || !isSupabaseEnabled) {
      setCloudLogs([]);
      return;
    }
    setCloudBusy(true);
    setCloudError(null);
    try {
      const rows = await fetchCloudChemoLogs();
      setCloudLogs(rows);
    } catch {
      setCloudError(
        lang === "ar"
          ? "تعذّر تحميل السجل السحابي حالياً — يعمل التطبيق بالسجل المحلي بأمان."
          : "Could not load cloud logs right now — safely using local browser storage."
      );
    } finally {
      setCloudBusy(false);
    }
  }, [user, isSupabaseEnabled, lang]);

  useEffect(() => {
    if (user && isSupabaseEnabled) {
      void refreshCloudLogs();
    } else {
      setCloudLogs([]);
    }
  }, [user, isSupabaseEnabled, refreshCloudLogs]);

  const activeLogs: TrackerLogEntry[] =
    user && isSupabaseEnabled && !cloudError ? [...cloudLogs, ...localLogs] : localLogs;

  const persistLocal = (next: TrackerLogEntry[]) => {
    setLocalLogs(next);
    writeLocalLogs(next);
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

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCloudError(null);
    setCloudNotice(null);

    if (!authEmail.trim()) {
      setCloudError(lang === "ar" ? "يرجى إدخال بريد إلكتروني صحيح." : "Please enter a valid email address.");
      return;
    }

    if (authMode === "forgot") {
      setCloudBusy(true);
      try {
        const res = await resetPasswordForEmail(authEmail);
        if (res.error) {
          setCloudError(localizeAuthError(res.error, lang));
        } else {
          const msg =
            lang === "ar"
              ? "تم إرسال رابط إعادة تعيين كلمة المرور إلى بريدك الإلكتروني، يرجى مراجعة البريد الوارد أو الرسائل غير المرغوب فيها (Spam)."
              : "A password reset link has been sent to your email. Please check your inbox or spam folder.";
          setCloudNotice(msg);
          showToast(msg, "success");
        }
      } finally {
        setCloudBusy(false);
      }
      return;
    }

    if (!pdplConsent) {
      setCloudError(
        lang === "ar"
          ? "يرجى تأكيد موافقة الخصوصية أولاً قبل تفعيل الحفظ السحابي."
          : "Please check the privacy consent box before enabling cloud sync."
      );
      return;
    }

    setCloudBusy(true);
    try {
      if (authMode === "otp") {
        const res = await signInWithOtp(authEmail);
        if (res.error) {
          setCloudError(localizeAuthError(res.error, lang));
        } else {
          const msg =
            lang === "ar"
              ? "تم إرسال رابط الدخول الآمن إلى بريدك الإلكتروني."
              : "Secure magic link sent to your email.";
          setCloudNotice(msg);
          showToast(msg, "info");
        }
      } else if (authMode === "signin") {
        if (authPassword.length < 6) {
          setCloudError(
            lang === "ar" ? "كلمة المرور يجب أن تكون 6 أحرف على الأقل." : "Password must be at least 6 characters."
          );
          return;
        }
        const res = await signInWithPassword(authEmail, authPassword);
        if (res.error) {
          setCloudError(localizeAuthError(res.error, lang));
        } else {
          showToast(lang === "ar" ? "تم تسجيل الدخول وتفعيل المزامنة السحابية." : "Signed in — cloud sync active.");
        }
      } else {
        if (authPassword.length < 6) {
          setCloudError(
            lang === "ar" ? "كلمة المرور يجب أن تكون 6 أحرف على الأقل." : "Password must be at least 6 characters."
          );
          return;
        }
        const res = await signUpWithPassword(authEmail, authPassword);
        if (res.error) {
          setCloudError(localizeAuthError(res.error, lang));
        } else {
          const msg =
            lang === "ar"
              ? "تم إنشاء الحساب بنجاح. تحقق من بريدك الإلكتروني للتأكيد."
              : "Account created. Please check your email for confirmation.";
          setCloudNotice(msg);
          showToast(msg, "info");
        }
      }
    } finally {
      setCloudBusy(false);
    }
  };

  const handleMigrateLocalToCloud = async () => {
    if (!user || localLogs.length === 0) return;
    setCloudBusy(true);
    setCloudError(null);
    setCloudNotice(null);
    try {
      const count = await syncLocalLogsToCloud(user.id, localLogs);
      persistLocal([]);
      await refreshCloudLogs();
      const msg =
        lang === "ar"
          ? `تمت مزامنة ${count} إدخال محلي إلى حسابك السحابي بنجاح.`
          : `Synced ${count} local log entries to your private cloud account.`;
      setCloudNotice(msg);
      showToast(msg, "success");
    } catch (err) {
      setCloudError(err instanceof Error ? err.message : "Failed to sync local logs");
    } finally {
      setCloudBusy(false);
    }
  };

  const handleDeleteAllData = async () => {
    setCloudError(null);
    setCloudNotice(null);
    setCloudBusy(true);
    try {
      if (user && isSupabaseEnabled) {
        const deleted = await deleteMyChemoData();
        setCloudLogs([]);
        const msg =
          lang === "ar"
            ? `تم مسح ${deleted} سجل سحابي نهائياً بالإضافة إلى السجل المحلي.`
            : `Permanently erased ${deleted} cloud logs and cleared local storage.`;
        setCloudNotice(msg);
        showToast(msg, "info");
      } else {
        showToast(lang === "ar" ? "تم مسح السجل المحلي بالكامل." : "Local symptom log cleared.", "info");
      }
      persistLocal([]);
      setLatestCheck(null);
    } catch (err) {
      setCloudError(
        err instanceof Error
          ? err.message
          : lang === "ar"
            ? "تعذّر مسح السجل السحابي."
            : "Could not erase cloud logs."
      );
    } finally {
      setCloudBusy(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setCloudNotice(null);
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

      const baseEntry = {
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

      if (user && isSupabaseEnabled) {
        try {
          const savedCloud = await insertCloudChemoLog(user.id, baseEntry);
          setCloudLogs((prev) => [savedCloud, ...prev]);
          setCloudError(null);
          showToast(
            lang === "ar" ? "تم فحص الأمان وحفظ التسجيل في حسابك السحابي." : "Safety checked & saved to cloud.",
            res.triage_level === "EMERGENCY_RED_FLAG" ? "warning" : "success"
          );
        } catch {
          const fallbackEntry: TrackerLogEntry = {
            id: `${Date.now()}`,
            ...baseEntry,
            source: "local",
          };
          persistLocal([fallbackEntry, ...localLogs]);
          setCloudError(
            lang === "ar"
              ? "تم الحفظ محلياً على جهازك مؤقتاً لتعذّر الوصول للسحابة."
              : "Saved locally on your device as a fallback because cloud sync was unreachable."
          );
        }
      } else {
        const newEntry: TrackerLogEntry = {
          id: `${Date.now()}`,
          ...baseEntry,
          source: "local",
        };
        persistLocal([newEntry, ...localLogs]);
        showToast(
          lang === "ar" ? "تم فحص الأمان وحفظ التسجيل على جهازك." : "Safety checked & saved locally.",
          res.triage_level === "EMERGENCY_RED_FLAG" ? "warning" : "success"
        );
      }

      setNotes("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to evaluate entry");
    } finally {
      setLoading(false);
    }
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
        ? "*ملخص متابعة جلسات الكيماوي للطبيب — منصة وضوح*"
        : "*Chemotherapy Symptom Log Summary for Oncologist — Wodouh*";
    const feverCount = activeLogs.filter((e) => e.temperature_c !== null && e.temperature_c >= 38.0).length;
    const overview =
      lang === "ar"
        ? `إجمالي التسجيلات: ${activeLogs.length} | حالات ارتفاع حرارة (>= 38.0°C): ${feverCount}`
        : `Total entries: ${activeLogs.length} | Fever events (>= 38.0°C): ${feverCount}`;
    const lines = activeLogs.slice(0, 14).map((entry) => {
      const syms =
        entry.symptoms.length > 0
          ? entry.symptoms.map((s) => `${symLabel(s.name)} (${sevLabel(s.severity)})`).join("، ")
          : lang === "ar"
            ? "لا توجد أعراض مسجلة"
            : "No symptoms logged";
      const tempTxt = entry.temperature_c !== null ? `${entry.temperature_c.toFixed(1)}°C` : "—";
      const flag = entry.triage_level === "EMERGENCY_RED_FLAG" ? " [RED FLAG]" : "";
      const noteTxt = entry.notes ? ` | ${entry.notes}` : "";
      return `- ${entry.date} | ${lang === "ar" ? `الدورة ${entry.cycle_number}، يوم ${entry.days_since_session}` : `Cycle ${entry.cycle_number}, Day ${entry.days_since_session}`} | ${tempTxt} | ${syms}${flag}${noteTxt}`;
    });
    const footer =
      lang === "ar"
        ? "تنويه: ملخص تنظيمي شخصي لمساعدة طبيب الأورام في المتابعة."
        : "Note: Patient-logged tracking summary prepared for oncology clinic review.";
    return [header, overview, "", ...lines, "", footer].join("\n");
  };

  const handleCopySummary = async () => {
    try {
      await navigator.clipboard.writeText(buildClinicSummaryText());
      setCopiedSummary(true);
      showToast(
        lang === "ar"
          ? "تم نسخ ملخص الجلسات — جاهز للإرسال عبر واتساب أو عرضه لطبيب الأورام."
          : "Doctor summary copied — ready to share via WhatsApp or show your oncologist.",
        "success"
      );
      setTimeout(() => setCopiedSummary(false), 2000);
    } catch {
      showToast(lang === "ar" ? "تعذّر النسخ التلقائي." : "Could not copy summary.", "warning");
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 space-y-6">
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28 }}
        className="space-y-2 text-center"
      >
        <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-[#F0FDFA] px-3 py-1 text-[11px] font-bold text-[#0F766E]">
          <Thermometer className="h-3.5 w-3.5" />
          <span>{lang === "ar" ? "مراقبة حرارية وأعراض آمنة" : "Clinical Safety Symptom Monitor"}</span>
        </span>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-[#0F172A]">
          {lang === "ar" ? "متابعة أعراض الكيماوي اليومية" : "Daily Chemotherapy Symptom Tracker"}
        </h1>
        <p className="mx-auto max-w-2xl text-sm text-[#475569]">
          {lang === "ar"
            ? "سجّل حرارتك وأعراضك في 30 ثانية للحصول على فحص أمان فوري ومؤشر حرارة وملخص جاهز لطبيب الأورام."
            : "Log temperature and symptoms in 30 seconds for instant red-flag triage, trend chart, and a clinic-ready summary."}
        </p>
      </motion.div>

      {/* Glassmorphic Privacy & Optional Cloud Sync Card (Supabase Auth & RLS Untouched) */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, delay: 0.04 }}
        className="rounded-3xl border border-emerald-200/80 bg-emerald-50/75 p-4 sm:p-5 shadow-sm backdrop-blur-sm space-y-3"
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5 text-xs text-emerald-950 leading-relaxed">
            {user ? (
              <Cloud className="mt-0.5 h-4 w-4 shrink-0 text-[#0D9488]" />
            ) : (
              <Lock className="mt-0.5 h-4 w-4 shrink-0 text-[#059669]" />
            )}
            <div>
              <p className="font-bold text-[#059669]">
                {user
                  ? lang === "ar"
                    ? `المزامنة السحابية مفعّلة لحسابك (${user.email})`
                    : `Private Cloud Sync Active (${user.email})`
                  : lang === "ar"
                    ? "سجلك محفوظ على جهازك فقط"
                    : "Saved Privately on Your Device Only"}
              </p>
              <p className="text-emerald-900">
                {user
                  ? lang === "ar"
                    ? "سجلات الأعراض محفوظة بخصوصية تامة في حسابك الشخصي ويمكنك حذفها نهائياً بضغطة واحدة. التقارير الطبية لا تُحفظ أبداً."
                    : "Symptom logs are kept strictly private to your account and can be erased in 1 click. Medical reports are never stored."
                  : lang === "ar"
                    ? "يعمل المتابع مجاناً دون تسجيل دخول وتبقى بياناتك داخل جهازك فقط."
                    : "Works immediately with zero login — your entries stay on your device unless you opt into cloud sync below."}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {isSupabaseEnabled && !user && (
              <motion.button
                type="button"
                whileTap={{ scale: 0.96 }}
                onClick={() => setSyncPanelOpen((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 bg-white/95 px-3 py-1.5 text-xs font-semibold text-[#0D9488] shadow-sm hover:bg-teal-50"
              >
                <Cloud className="h-3.5 w-3.5" />
                <span>{lang === "ar" ? "حفظ سحابي اختياري" : "Optional Cloud Sync"}</span>
                {syncPanelOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
              </motion.button>
            )}

            {user && localLogs.length > 0 && (
              <motion.button
                type="button"
                whileTap={{ scale: 0.96 }}
                disabled={cloudBusy}
                onClick={handleMigrateLocalToCloud}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0D9488] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#0F766E] disabled:opacity-60"
              >
                <UploadCloud className="h-3.5 w-3.5" />
                <span>
                  {lang === "ar"
                    ? `مزامنة ${localLogs.length} إدخال محلي`
                    : `Sync ${localLogs.length} Local Logs`}
                </span>
              </motion.button>
            )}

            {activeLogs.length > 0 && (
              <motion.button
                type="button"
                whileTap={{ scale: 0.96 }}
                disabled={cloudBusy}
                onClick={handleDeleteAllData}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-red-200 bg-white/95 px-3 py-1.5 text-xs font-semibold text-[#DC2626] hover:bg-red-50 disabled:opacity-60"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>
                  {user
                    ? lang === "ar"
                      ? "مسح بياناتي السحابية والمحلية"
                      : "Erase Cloud & Local Data"
                    : lang === "ar"
                      ? "مسح سجلي بالكامل"
                      : "Clear My Log"}
                </span>
              </motion.button>
            )}

            {user && (
              <motion.button
                type="button"
                whileTap={{ scale: 0.96 }}
                onClick={() => void signOut()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white/95 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>{lang === "ar" ? "تسجيل الخروج" : "Sign Out"}</span>
              </motion.button>
            )}
          </div>
        </div>

        {/* Animated Collapsible Supabase Sign-In Panel (PDPL Consent Gated) */}
        <AnimatePresence initial={false}>
          {isSupabaseEnabled && !user && syncPanelOpen && (
            <motion.form
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.22 }}
              onSubmit={handleAuthSubmit}
              className="overflow-hidden rounded-2xl border border-teal-200/80 bg-white/95 p-4 shadow-sm space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-bold text-[#0F172A]">
                  {authMode === "forgot"
                    ? lang === "ar"
                      ? "إعادة تعيين كلمة المرور"
                      : "Reset Your Password"
                    : lang === "ar"
                      ? "تفعيل المزامنة السحابية الاختيارية (لسجل الأعراض فقط)"
                      : "Enable Optional Cloud Sync (Symptom Logs Only)"}
                </p>
                <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-[11px] font-semibold">
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode("otp");
                      setCloudError(null);
                      setCloudNotice(null);
                    }}
                    className={`rounded-md px-2.5 py-1 ${authMode === "otp" ? "bg-[#0F766E] text-white" : "text-slate-600"}`}
                  >
                    {lang === "ar" ? "رابط سريع بالبريد" : "Magic Link"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode("signin");
                      setCloudError(null);
                      setCloudNotice(null);
                    }}
                    className={`rounded-md px-2.5 py-1 ${authMode === "signin" || authMode === "forgot" ? "bg-[#0F766E] text-white" : "text-slate-600"}`}
                  >
                    {lang === "ar" ? "دخول بكلمة مرور" : "Sign In"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode("signup");
                      setCloudError(null);
                      setCloudNotice(null);
                    }}
                    className={`rounded-md px-2.5 py-1 ${authMode === "signup" ? "bg-[#0F766E] text-white" : "text-slate-600"}`}
                  >
                    {lang === "ar" ? "حساب جديد" : "Sign Up"}
                  </button>
                </div>
              </div>

              {authMode === "forgot" && (
                <p className="text-xs text-slate-600 leading-relaxed">
                  {lang === "ar"
                    ? "أدخل بريدك الإلكتروني المسجّل وسنرسل لك رابطاً آمناً لاختيار كلمة مرور جديدة."
                    : "Enter your registered email address and we will send you a secure link to choose a new password."}
                </p>
              )}

              <div className={`grid gap-2.5 ${authMode === "signin" || authMode === "signup" ? "sm:grid-cols-2" : ""}`}>
                <input
                  type="email"
                  required
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  placeholder={lang === "ar" ? "البريد الإلكتروني" : "Email address"}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-800 focus:border-[#0D9488] focus:outline-none"
                />
                {(authMode === "signin" || authMode === "signup") && (
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={authPassword}
                    onChange={(e) => setAuthPassword(e.target.value)}
                    placeholder={lang === "ar" ? "كلمة المرور (6+ أحرف)" : "Password (6+ chars)"}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-800 focus:border-[#0D9488] focus:outline-none"
                  />
                )}
              </div>

              {authMode !== "forgot" && (
                <label className="flex items-start gap-2 text-[11px] text-slate-700 leading-relaxed cursor-pointer">
                  <input
                    type="checkbox"
                    checked={pdplConsent}
                    onChange={(e) => setPdplConsent(e.target.checked)}
                    className="mt-0.5 h-3.5 w-3.5 rounded border-slate-300 text-[#0D9488] focus:ring-[#0D9488]"
                  />
                  <span>
                    {lang === "ar"
                      ? "أوافق طوعاً على حفظ سجل أعراض الكيماوي فقط في حسابي الخاص (دون حفظ أي تقارير طبية)، وأعلم أنني أستطيع حذفه نهائياً في أي وقت."
                      : "I voluntarily consent to storing only my chemotherapy symptom logs in my private account (medical reports are never stored), and I can permanently erase all data anytime."}
                  </span>
                </label>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  {authMode === "signin" && (
                    <button
                      type="button"
                      onClick={() => {
                        setAuthMode("forgot");
                        setCloudError(null);
                        setCloudNotice(null);
                      }}
                      className="text-xs font-semibold text-[#0F766E] hover:underline"
                    >
                      {lang === "ar" ? "نسيت كلمة المرور؟" : "Forgot password?"}
                    </button>
                  )}
                  {authMode === "forgot" && (
                    <button
                      type="button"
                      onClick={() => {
                        setAuthMode("signin");
                        setCloudError(null);
                        setCloudNotice(null);
                      }}
                      className="text-xs font-semibold text-slate-600 hover:text-[#0F766E] hover:underline"
                    >
                      {lang === "ar" ? "العودة لتسجيل الدخول" : "Back to Sign In"}
                    </button>
                  )}
                </div>

                <motion.button
                  type="submit"
                  whileTap={{ scale: 0.96 }}
                  disabled={cloudBusy || authLoading}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-4 py-2 text-xs font-bold text-white hover:bg-[#0D9488] disabled:opacity-60"
                >
                  {cloudBusy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  <span>
                    {authMode === "forgot"
                      ? lang === "ar"
                        ? "إرسال رابط إعادة التعيين"
                        : "Send Reset Link"
                      : authMode === "otp"
                        ? lang === "ar"
                          ? "إرسال رابط الدخول"
                          : "Send Magic Link"
                        : authMode === "signin"
                          ? lang === "ar"
                            ? "تسجيل الدخول"
                            : "Sign In"
                          : lang === "ar"
                            ? "إنشاء حساب سحابي"
                            : "Create Cloud Account"}
                  </span>
                </motion.button>
              </div>
            </motion.form>
          )}
        </AnimatePresence>

        {!isSupabaseEnabled && (
          <div className="flex items-center gap-1.5 text-[11px] text-emerald-800/80">
            <CloudOff className="h-3.5 w-3.5 shrink-0" />
            <span>
              {lang === "ar"
                ? "وضع الجهاز المحلي فقط مفعّل حالياً — بياناتك تبقى داخل متصفحك."
                : "Local-only mode active — your logs remain strictly inside this browser."}
            </span>
          </div>
        )}

        {cloudNotice && (
          <p className="rounded-xl border border-teal-200 bg-white px-3 py-2 text-xs font-medium text-[#0D9488]">
            {cloudNotice}
          </p>
        )}
        {cloudError && (
          <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900">
            {cloudError}
          </p>
        )}
      </motion.div>

      {/* 30-Second Quick-Log Card */}
      <motion.form
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, delay: 0.08 }}
        onSubmit={handleSubmit}
        className="rounded-3xl border border-slate-200/90 bg-white p-5 sm:p-7 shadow-sm space-y-5"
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
                <motion.button
                  key={sym.key}
                  type="button"
                  whileTap={{ scale: 0.95 }}
                  onClick={() => toggleSymptom(sym.key)}
                  className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                    active
                      ? "bg-[#0D9488] text-white shadow-sm"
                      : "border border-slate-200 bg-slate-50 text-slate-700 hover:border-[#0D9488]"
                  }`}
                >
                  {lang === "ar" ? sym.ar : sym.en}
                </motion.button>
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
            {lang === "ar"
              ? "ملاحظة قصيرة (اختياري — يتم إخفاء أي بيانات شخصية تلقائياً)"
              : "Short Note (Optional — PII auto-scrubbed)"}
          </label>
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder={
              lang === "ar"
                ? "مثال: قلة شهية صباحاً وتحسن مع السوائل..."
                : "e.g., Mild fatigue in morning, improved with rest..."
            }
            className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-800 focus:border-[#0D9488] focus:outline-none"
          />
        </div>

        {error && (
          <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-[#DC2626]">
            {error}
          </p>
        )}

        <motion.button
          type="submit"
          whileTap={{ scale: 0.98 }}
          disabled={loading}
          className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#0D9488] to-[#0F766E] py-3 text-sm font-bold text-white shadow-sm hover:opacity-95 disabled:opacity-60 transition-opacity"
        >
          {loading && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>
            {user && isSupabaseEnabled
              ? lang === "ar"
                ? "فحص الأمان وحفظ في حسابي السحابي"
                : "Run Safety Check & Save to Cloud"
              : lang === "ar"
                ? "فحص الأمان وحفظ في سجل جهازي"
                : "Run Safety Check & Save Locally"}
          </span>
        </motion.button>
      </motion.form>

      {/* Immediate Safety Triage Banner */}
      <AnimatePresence>
        {latestCheck && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className={`rounded-3xl border-2 p-5 shadow-sm space-y-3 ${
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
          </motion.div>
        )}
      </AnimatePresence>

      {/* Interactive Temperature Trend Visualization (Local + Cloud seamless) */}
      <ChemoTrendChart entries={activeLogs} lang={lang} />

      {/* Session Timeline + 1-Click Doctor Summary Actions */}
      <section className="space-y-4 pt-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-bold text-[#1E3A5F]">
            {lang === "ar"
              ? `سجل جلساتي (${activeLogs.length})`
              : `My Session Timeline (${activeLogs.length})`}
          </h2>
          {activeLogs.length > 0 && (
            <div className="flex flex-wrap gap-2">
              <motion.button
                type="button"
                whileTap={{ scale: 0.96 }}
                onClick={handleCopySummary}
                className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50/70 px-3.5 py-2 text-xs font-bold text-[#0D9488] hover:bg-teal-100/70 transition-colors"
              >
                {copiedSummary ? <Check className="h-3.5 w-3.5 text-[#059669]" /> : <Copy className="h-3.5 w-3.5" />}
                <span>{lang === "ar" ? "نسخ ملخص للطبيب" : "Copy Doctor Summary"}</span>
              </motion.button>
              <motion.button
                type="button"
                whileTap={{ scale: 0.96 }}
                onClick={() => setSummaryOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#1E3A5F] px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition-colors"
              >
                <Printer className="h-3.5 w-3.5" />
                <span>{lang === "ar" ? "نسخ / طباعة ملخص للطبيب" : "Print / View Doctor Summary"}</span>
              </motion.button>
            </div>
          )}
        </div>

        {activeLogs.length === 0 ? (
          <div className="rounded-3xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            {lang === "ar"
              ? "لا توجد إدخالات مسجلة بعد. ابدأ بتسجيل حرارتك وأعراضك اليوم لعرض مؤشر الحرارة الزمني."
              : "No entries yet. Log today's temperature and symptoms above to view your trend chart."}
          </div>
        ) : (
          <div className="space-y-3">
            {activeLogs.map((entry, idx) => {
              const hasFever = entry.temperature_c !== null && entry.temperature_c >= 38.0;
              const isRed = entry.triage_level === "EMERGENCY_RED_FLAG" || hasFever;
              const isAmber = entry.triage_level === "CONTACT_ONCOLOGIST_SOON";
              return (
                <motion.div
                  key={`${entry.source ?? "local"}-${entry.id}`}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.22, delay: Math.min(idx * 0.03, 0.18) }}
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
                      {entry.source === "cloud" && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-[#0D9488]">
                          <Cloud className="h-3 w-3" />
                          <span>{lang === "ar" ? "سحابي" : "Cloud"}</span>
                        </span>
                      )}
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
                </motion.div>
              );
            })}
          </div>
        )}
      </section>

      {/* Printable / WhatsApp Summary Modal */}
      <AnimatePresence>
        {summaryOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm"
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              transition={{ duration: 0.2 }}
              className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-slate-200 bg-white p-6 shadow-xl"
            >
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
              <pre className="mt-4 whitespace-pre-wrap rounded-2xl bg-slate-50 p-4 text-xs text-slate-800 leading-relaxed">
                {buildClinicSummaryText()}
              </pre>
              <div className="no-print mt-5 flex justify-end gap-2">
                <motion.button
                  type="button"
                  whileTap={{ scale: 0.96 }}
                  onClick={handleCopySummary}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-[#1E3A5F] hover:border-[#0D9488]"
                >
                  {copiedSummary ? <Check className="h-4 w-4 text-[#059669]" /> : <Copy className="h-4 w-4" />}
                  <span>
                    {copiedSummary
                      ? lang === "ar"
                        ? "تم النسخ"
                        : "Copied"
                      : lang === "ar"
                        ? "نسخ للواتساب"
                        : "Copy WhatsApp Text"}
                  </span>
                </motion.button>
                <motion.button
                  type="button"
                  whileTap={{ scale: 0.96 }}
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#0D9488] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0F766E]"
                >
                  <Printer className="h-4 w-4" />
                  <span>{lang === "ar" ? "طباعة" : "Print"}</span>
                </motion.button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
