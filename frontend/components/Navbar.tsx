"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { Menu, X, ShieldCheck, Globe } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

const SENIOR_MODE_KEY = "wodouh_senior_mode_v1";

const NAV_ITEMS = [
  { href: "/", ar: "افهم تقريرك", en: "Understand Report" },
  { href: "/tracker", ar: "متابعة الكيماوي", en: "Chemo Tracker" },
  { href: "/centers", ar: "دليل المراكز", en: "Oncology Centers" },
  { href: "/atlas", ar: "أطلس البيانات", en: "Data Atlas" },
];

export function Navbar() {
  const { lang, toggleLang } = useLanguage();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [seniorMode, setSeniorMode] = useState(false);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(SENIOR_MODE_KEY) === "true";
      setSeniorMode(saved);
      if (saved) {
        document.documentElement.setAttribute("data-senior-mode", "true");
      } else {
        document.documentElement.removeAttribute("data-senior-mode");
      }
    } catch {
      // ignore storage failure
    }
  }, []);

  const toggleSeniorMode = () => {
    setSeniorMode((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(SENIOR_MODE_KEY, String(next));
      } catch {
        // ignore
      }
      if (next) {
        document.documentElement.setAttribute("data-senior-mode", "true");
      } else {
        document.documentElement.removeAttribute("data-senior-mode");
      }
      return next;
    });
  };

  return (
    <header className="no-print sticky top-0 z-40 border-b border-slate-200/80 bg-white/85 text-[#0F172A] backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
        {/* Brand Mark */}
        <Link
          href="/"
          className="group flex items-center gap-2.5 transition-opacity hover:opacity-90"
          onClick={() => setMobileOpen(false)}
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F766E] text-white shadow-sm transition-transform duration-200 group-hover:scale-[1.03]">
            <ShieldCheck className="h-5 w-5" />
          </span>
          <div className="leading-tight">
            <span className="block text-lg font-bold tracking-tight text-[#0F172A]">
              {lang === "ar" ? "وضوح" : "Wodouh"}
            </span>
            <span className="block text-[11px] font-medium text-slate-500">
              {lang === "ar" ? "الوضوح الطبي الموثّق" : "Medical Lab & Scan Clarity"}
            </span>
          </div>
        </Link>

        {/* Desktop Nav — Strictly 4 links with soft clinical teal active pill */}
        <nav
          className="hidden md:flex items-center gap-1 rounded-2xl border border-slate-200/80 bg-slate-50/90 p-1"
          aria-label="Primary"
        >
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`relative rounded-xl px-3.5 py-1.5 text-sm font-semibold transition-colors ${
                  active ? "text-[#0F766E]" : "text-slate-600 hover:text-[#0F172A]"
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="wodouh-nav-active-pill"
                    transition={{ type: "spring", stiffness: 420, damping: 34 }}
                    className="absolute inset-0 z-0 rounded-xl bg-[#F0FDFA] ring-1 ring-teal-600/20 shadow-sm"
                  />
                )}
                <span className="relative z-10">{lang === "ar" ? item.ar : item.en}</span>
              </Link>
            );
          })}
        </nav>

        {/* Senior Mode Toggle, Language Toggle & Mobile Menu Button */}
        <div className="flex items-center gap-2">
          <motion.button
            type="button"
            whileTap={{ scale: 0.95 }}
            onClick={toggleSeniorMode}
            title={lang === "ar" ? "خط كبير ومريح لكبار السن" : "Senior Large Text & High Contrast Mode"}
            aria-label={lang === "ar" ? "تبديل خط كبير ومريح لكبار السن" : "Toggle Senior Large Text Mode"}
            aria-pressed={seniorMode}
            className={`inline-flex items-center justify-center rounded-xl border px-2.5 py-1.5 text-xs font-extrabold transition-colors ${
              seniorMode
                ? "border-[#0F766E] bg-[#0F766E] text-white shadow-sm"
                : "border-slate-200 bg-white text-[#0F172A] hover:border-teal-500 hover:text-[#0F766E]"
            }`}
          >
            <span>{lang === "ar" ? "أ+" : "A+"}</span>
          </motion.button>

          <motion.button
            type="button"
            whileTap={{ scale: 0.95 }}
            onClick={toggleLang}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-[#0F172A] hover:border-teal-500 hover:text-[#0F766E] transition-colors"
            aria-label="Switch Language"
          >
            <Globe className="h-3.5 w-3.5 text-[#0D9488]" />
            <span>{lang === "ar" ? "EN" : "عربي"}</span>
          </motion.button>

          <motion.button
            type="button"
            whileTap={{ scale: 0.94 }}
            onClick={() => setMobileOpen((prev) => !prev)}
            className="inline-flex md:hidden items-center justify-center rounded-xl border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50"
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </motion.button>
        </div>
      </div>

      {/* Animated Light Mobile Drawer */}
      <AnimatePresence initial={false}>
        {mobileOpen && (
          <motion.nav
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.22, ease: "easeOut" }}
            className="overflow-hidden md:hidden border-t border-slate-200 bg-white/95 backdrop-blur-md"
          >
            <div className="px-4 py-3 space-y-1">
              {NAV_ITEMS.map((item) => {
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-semibold transition-colors ${
                      active
                        ? "bg-[#F0FDFA] text-[#0F766E] ring-1 ring-teal-600/20"
                        : "text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    <span>{lang === "ar" ? item.ar : item.en}</span>
                    {active && <span className="h-2 w-2 rounded-full bg-[#0D9488]" />}
                  </Link>
                );
              })}
            </div>
          </motion.nav>
        )}
      </AnimatePresence>
    </header>
  );
}
