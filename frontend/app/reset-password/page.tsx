"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  KeyRound,
  CheckCircle2,
  AlertTriangle,
  Loader2,
  Eye,
  EyeOff,
  Mail,
  ArrowRight,
  ArrowLeft,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { localizeAuthError, useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import { getSupabaseClient } from "@/lib/supabase";

type RecoveryState = "checking" | "ready" | "invalid" | "success";

export default function ResetPasswordPage() {
  const { lang } = useLanguage();
  const router = useRouter();
  const { showToast } = useToast();
  const { isSupabaseEnabled, updatePassword, resetPasswordForEmail } = useAuth();

  const [state, setState] = useState<RecoveryState>("checking");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showNew, setShowNew] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Inline request-new-link state when link is expired/invalid
  const [resendEmail, setResendEmail] = useState("");
  const [resendBusy, setResendBusy] = useState(false);
  const [resendNotice, setResendNotice] = useState<string | null>(null);
  const [resendError, setResendError] = useState<string | null>(null);

  useEffect(() => {
    const client = getSupabaseClient();
    if (!client || !isSupabaseEnabled) {
      setState("invalid");
      return;
    }

    let resolved = false;
    const markReady = () => {
      if (!resolved) {
        resolved = true;
        setState("ready");
      }
    };
    const markInvalid = () => {
      if (!resolved) {
        resolved = true;
        setState("invalid");
      }
    };

    const searchParams = new URLSearchParams(window.location.search);
    const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ""));

    // Immediately catch Supabase expired/denied recovery URL errors
    if (
      searchParams.get("error") ||
      searchParams.get("error_code") ||
      hashParams.get("error") ||
      hashParams.get("error_code")
    ) {
      markInvalid();
      return;
    }

    const {
      data: { subscription },
    } = client.auth.onAuthStateChange((event, session) => {
      if (event === "PASSWORD_RECOVERY" || (event === "SIGNED_IN" && session)) {
        markReady();
      }
    });

    async function verifyRecoverySession() {
      if (!client) return;
      // Handle PKCE `?code=...` exchange if configured on the Supabase project
      const code = searchParams.get("code");
      if (code) {
        const { error: exchErr } = await client.auth.exchangeCodeForSession(code);
        if (!exchErr) {
          markReady();
          return;
        }
        markInvalid();
        return;
      }

      // Handle implicit `#access_token=...&type=recovery` or existing recovery session
      const { data } = await client.auth.getSession();
      if (data.session) {
        markReady();
      }
    }

    void verifyRecoverySession();

    // Give Supabase URL token parser a short grace window before flagging link as expired/invalid
    const timer = setTimeout(() => {
      client.auth.getSession().then(({ data }) => {
        if (data.session) {
          markReady();
        } else {
          markInvalid();
        }
      });
    }, 2200);

    return () => {
      clearTimeout(timer);
      subscription.unsubscribe();
    };
  }, [isSupabaseEnabled]);

  const handleUpdateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (newPassword.length < 6) {
      setError(
        lang === "ar"
          ? "يجب أن تتكون كلمة المرور الجديدة من 6 أحرف على الأقل."
          : "New password must be at least 6 characters long."
      );
      return;
    }
    if (newPassword !== confirmPassword) {
      setError(
        lang === "ar"
          ? "كلمتا المرور غير متطابقتين. يُرجى التأكد من إعادة كتابتها بشكل صحيح."
          : "Passwords do not match. Please re-enter them carefully."
      );
      return;
    }

    setSubmitting(true);
    try {
      const res = await updatePassword(newPassword);
      if (res.error) {
        setError(localizeAuthError(res.error, lang));
        return;
      }

      setState("success");
      showToast(
        lang === "ar"
          ? "تم تحديث كلمة المرور بنجاح — جارٍ تحويلك لصفحة المتابعة."
          : "Password updated successfully — redirecting to tracker.",
        "success"
      );
      setTimeout(() => {
        router.replace("/tracker");
      }, 1800);
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setResendError(null);
    setResendNotice(null);
    if (!resendEmail.trim()) return;

    setResendBusy(true);
    try {
      const res = await resetPasswordForEmail(resendEmail);
      if (res.error) {
        setResendError(localizeAuthError(res.error, lang));
      } else {
        const msg =
          lang === "ar"
            ? "تم إرسال رابط إعادة تعيين كلمة المرور إلى بريدك الإلكتروني، يرجى مراجعة البريد الوارد أو الرسائل غير المرغوب فيها (Spam)."
            : "A new password reset link has been sent to your email. Please check your inbox or spam folder.";
        setResendNotice(msg);
        showToast(msg, "success");
      }
    } finally {
      setResendBusy(false);
    }
  };

  const BackIcon = lang === "ar" ? ArrowRight : ArrowLeft;

  return (
    <div className="mx-auto max-w-md px-4 py-12 sm:px-6">
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28 }}
        className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-7 shadow-sm space-y-5"
      >
        <div className="text-center space-y-2">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F0FDFA] text-[#0F766E] ring-1 ring-teal-600/15">
            <KeyRound className="h-6 w-6" />
          </span>
          <h1 className="text-xl font-extrabold text-[#0F172A]">
            {lang === "ar" ? "تعيين كلمة مرور جديدة" : "Set a New Password"}
          </h1>
          <p className="text-xs text-[#475569]">
            {lang === "ar"
              ? "حسابك السحابي الاختياري لمتابعة جلسات الكيماوي في منصة «وضوح»."
              : "Your optional Wodouh cloud sync account for daily symptom tracking."}
          </p>
        </div>

        {/* 1. Checking Recovery Session */}
        {state === "checking" && (
          <div className="flex flex-col items-center justify-center gap-3 py-8 text-center">
            <Loader2 className="h-6 w-6 animate-spin text-[#0F766E]" />
            <p className="text-xs font-semibold text-slate-600">
              {lang === "ar" ? "جارٍ التحقق من رابط إعادة التعيين..." : "Verifying your reset link..."}
            </p>
          </div>
        )}

        {/* 2. Ready: New Password Form */}
        {state === "ready" && (
          <form onSubmit={handleUpdateSubmit} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-bold text-slate-700">
                {lang === "ar" ? "كلمة المرور الجديدة" : "New Password"}
              </label>
              <div className="relative">
                <input
                  type={showNew ? "text" : "password"}
                  required
                  minLength={6}
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder={lang === "ar" ? "6 أحرف على الأقل" : "At least 6 characters"}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-2.5 ps-3.5 pe-10 text-sm text-[#0F172A] focus:border-[#0D9488] focus:bg-white focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowNew((v) => !v)}
                  className="absolute top-1/2 -translate-y-1/2 end-3 text-slate-400 hover:text-slate-600"
                  aria-label={showNew ? "Hide password" : "Show password"}
                >
                  {showNew ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-bold text-slate-700">
                {lang === "ar" ? "تأكيد كلمة المرور الجديدة" : "Confirm New Password"}
              </label>
              <div className="relative">
                <input
                  type={showConfirm ? "text" : "password"}
                  required
                  minLength={6}
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder={lang === "ar" ? "أعد كتابة كلمة المرور الجديدة" : "Re-enter new password"}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-2.5 ps-3.5 pe-10 text-sm text-[#0F172A] focus:border-[#0D9488] focus:bg-white focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowConfirm((v) => !v)}
                  className="absolute top-1/2 -translate-y-1/2 end-3 text-slate-400 hover:text-slate-600"
                  aria-label={showConfirm ? "Hide password" : "Show password"}
                >
                  {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {error && (
              <p className="rounded-xl border border-rose-200 bg-[#FFF1F2] p-3 text-xs font-semibold text-[#E11D48]">
                {error}
              </p>
            )}

            <motion.button
              type="submit"
              whileTap={{ scale: 0.98 }}
              disabled={submitting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#0F766E] py-3 text-sm font-bold text-white shadow-sm hover:bg-[#0D9488] disabled:opacity-60 transition-colors"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{lang === "ar" ? "حفظ كلمة المرور الجديدة" : "Save New Password"}</span>
            </motion.button>
          </form>
        )}

        {/* 3. Success Confirmation & Auto-Redirect */}
        {state === "success" && (
          <div className="space-y-4 rounded-2xl border border-emerald-200 bg-[#ECFDF5] p-5 text-center">
            <CheckCircle2 className="mx-auto h-9 w-9 text-[#059669]" />
            <div className="space-y-1">
              <p className="text-sm font-extrabold text-emerald-950">
                {lang === "ar" ? "تم حفظ كلمة المرور الجديدة بنجاح" : "Password Updated Successfully"}
              </p>
              <p className="text-xs text-emerald-800">
                {lang === "ar"
                  ? "جارٍ تحويلك تلقائياً إلى صفحة متابعة الكيماوي..."
                  : "Redirecting you automatically to the Chemo Tracker..."}
              </p>
            </div>
            <Link
              href="/tracker"
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#0F766E] px-4 py-2 text-xs font-bold text-white hover:bg-[#0D9488]"
            >
              <span>{lang === "ar" ? "الانتقال الآن" : "Go to Tracker Now"}</span>
            </Link>
          </div>
        )}

        {/* 4. Invalid / Expired Link with Inline Request-New-Link Form */}
        {state === "invalid" && (
          <div className="space-y-4">
            <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-[#FFFBEB] p-4 text-xs text-amber-950 leading-relaxed">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" />
              <div>
                <p className="font-bold">
                  {lang === "ar"
                    ? "رابط إعادة التعيين غير صالح أو منتهي الصلاحية"
                    : "Reset Link Invalid or Expired"}
                </p>
                <p className="mt-0.5 text-amber-900">
                  {lang === "ar"
                    ? "روابط استعادة كلمة المرور صالحة لفترة محدودة وتُستخدم مرة واحدة فقط. يمكنك طلب رابط جديد أدناه."
                    : "Password recovery links expire quickly and are single-use. Request a fresh link below."}
                </p>
              </div>
            </div>

            {isSupabaseEnabled && (
              <form onSubmit={handleResendSubmit} className="space-y-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    {lang === "ar" ? "البريد الإلكتروني المسجّل" : "Registered Email"}
                  </label>
                  <div className="relative">
                    <Mail className="pointer-events-none absolute top-1/2 h-4 w-4 -translate-y-1/2 start-3 text-slate-400" />
                    <input
                      type="email"
                      required
                      value={resendEmail}
                      onChange={(e) => setResendEmail(e.target.value)}
                      placeholder={lang === "ar" ? "name@example.com" : "name@example.com"}
                      className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-2.5 ps-9 pe-3 text-xs text-[#0F172A] focus:border-[#0D9488] focus:bg-white focus:outline-none"
                    />
                  </div>
                </div>

                {resendNotice && (
                  <p className="rounded-xl border border-emerald-200 bg-[#ECFDF5] p-3 text-xs font-medium text-emerald-900 leading-relaxed">
                    {resendNotice}
                  </p>
                )}
                {resendError && (
                  <p className="rounded-xl border border-rose-200 bg-[#FFF1F2] p-3 text-xs font-medium text-[#E11D48]">
                    {resendError}
                  </p>
                )}

                <motion.button
                  type="submit"
                  whileTap={{ scale: 0.98 }}
                  disabled={resendBusy}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#0F766E] py-2.5 text-xs font-bold text-white hover:bg-[#0D9488] disabled:opacity-60"
                >
                  {resendBusy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  <span>{lang === "ar" ? "إرسال رابط إعادة تعيين جديد" : "Send New Reset Link"}</span>
                </motion.button>
              </form>
            )}

            <div className="pt-1 text-center">
              <Link
                href="/tracker?auth=forgot"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-[#0F766E]"
              >
                <BackIcon className="h-3.5 w-3.5" />
                <span>{lang === "ar" ? "العودة إلى صفحة متابعة الكيماوي" : "Back to Chemo Tracker"}</span>
              </Link>
            </div>
          </div>
        )}
      </motion.div>
    </div>
  );
}
