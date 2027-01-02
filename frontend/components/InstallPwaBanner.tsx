"use client";

import React, { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Download, Share, X } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

const DISMISS_KEY = "wodouh_pwa_dismissed_v1";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed"; platform: string }>;
}

export function InstallPwaBanner() {
  const { lang } = useLanguage();
  const pathname = usePathname();
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [showIosHint, setShowIosHint] = useState(false);
  const [dismissed, setDismissed] = useState(true);

  useEffect(() => {
    try {
      const wasDismissed = window.localStorage.getItem(DISMISS_KEY) === "true";
      if (wasDismissed) return;
      setDismissed(false);

      const isStandalone =
        window.matchMedia("(display-mode: standalone)").matches ||
        Boolean((window.navigator as Navigator & { standalone?: boolean }).standalone);
      if (isStandalone) {
        setDismissed(true);
        return;
      }

      const ua = window.navigator.userAgent || "";
      const isIos = /iPad|iPhone|iPod/.test(ua);
      if (isIos) {
        setShowIosHint(true);
      }
    } catch {
      // ignore
    }

    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
      setDismissed(false);
    };
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    return () => window.removeEventListener("beforeinstallprompt", onBeforeInstall);
  }, []);

  const handleDismiss = () => {
    setDismissed(true);
    try {
      window.localStorage.setItem(DISMISS_KEY, "true");
    } catch {
      // ignore
    }
  };

  const handleInstall = async () => {
    if (!deferredPrompt) return;
    await deferredPrompt.prompt();
    try {
      const choice = await deferredPrompt.userChoice;
      if (choice.outcome === "accepted") {
        handleDismiss();
      }
    } finally {
      setDeferredPrompt(null);
    }
  };

  if (dismissed) return null;

  // Show native install prompt anywhere when available; show subtle iOS tip specifically on /tracker
  const showAndroidInstall = Boolean(deferredPrompt);
  const showIosOnTracker = !showAndroidInstall && showIosHint && pathname === "/tracker";
  if (!showAndroidInstall && !showIosOnTracker) return null;

  return (
    <div className="no-print border-b border-teal-200/80 bg-[#F0FDFA] text-[#0F172A]">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-2 text-xs sm:px-6">
        <div className="flex items-center gap-2 min-w-0">
          {showAndroidInstall ? (
            <Download className="h-3.5 w-3.5 shrink-0 text-[#0F766E]" />
          ) : (
            <Share className="h-3.5 w-3.5 shrink-0 text-[#0F766E]" />
          )}
          <span className="truncate font-medium text-slate-700">
            {showAndroidInstall
              ? lang === "ar"
                ? "ثبّت تطبيق «وضوح» على شاشة هاتفك لمتابعة التحاليل وأعراض الكيماوي يومياً."
                : "Install Wodouh on your home screen for quick daily symptom tracking & report clarity."
              : lang === "ar"
                ? "لإضافة «وضوح» لشاشة الآيفون: اضغط زر المشاركة ثم «إضافة إلى الشاشة الرئيسية»."
                : "Pin Wodouh on iPhone: tap Share then 'Add to Home Screen'."}
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {showAndroidInstall && (
            <button
              type="button"
              onClick={() => void handleInstall()}
              className="rounded-lg bg-[#0F766E] px-3 py-1 text-[11px] font-bold text-white hover:bg-[#0D9488]"
            >
              {lang === "ar" ? "تثبيت التطبيق" : "Install App"}
            </button>
          )}
          <button
            type="button"
            onClick={handleDismiss}
            className="rounded-md p-1 text-slate-400 hover:bg-teal-100/70 hover:text-slate-700"
            aria-label="Dismiss install banner"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
