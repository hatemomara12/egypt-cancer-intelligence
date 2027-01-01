"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X, ShieldCheck, Globe } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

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

  return (
    <header className="no-print sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
        {/* Brand Mark */}
        <Link
          href="/"
          className="flex items-center gap-2.5 text-[#1E3A5F] hover:opacity-90 transition-opacity"
          onClick={() => setMobileOpen(false)}
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0D9488] text-white shadow-sm">
            <ShieldCheck className="h-5 w-5" />
          </span>
          <div className="leading-tight">
            <span className="block text-lg font-bold tracking-tight text-[#1E3A5F]">
              {lang === "ar" ? "وضوح" : "Wodouh"}
            </span>
            <span className="block text-[11px] font-medium text-slate-500">
              {lang === "ar" ? "الوضوح الطبي الموثّق" : "Medical Clarity"}
            </span>
          </div>
        </Link>

        {/* Desktop Nav — Strictly 4 links */}
        <nav className="hidden md:flex items-center gap-1" aria-label="Primary">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                  active
                    ? "bg-teal-50 text-[#0D9488]"
                    : "text-slate-600 hover:bg-slate-100 hover:text-[#1E3A5F]"
                }`}
              >
                {lang === "ar" ? item.ar : item.en}
              </Link>
            );
          })}
        </nav>

        {/* Language Toggle & Mobile Menu Button */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleLang}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-[#1E3A5F] hover:border-[#0D9488] hover:text-[#0D9488] transition-colors"
            aria-label="Switch Language"
          >
            <Globe className="h-3.5 w-3.5" />
            <span>{lang === "ar" ? "EN" : "عربي"}</span>
          </button>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="inline-flex md:hidden items-center justify-center rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100"
            aria-label="Toggle navigation menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Dropdown Nav */}
      {mobileOpen && (
        <nav className="md:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`block rounded-lg px-3.5 py-2.5 text-sm font-medium ${
                  active
                    ? "bg-teal-50 text-[#0D9488]"
                    : "text-slate-700 hover:bg-slate-50"
                }`}
              >
                {lang === "ar" ? item.ar : item.en}
              </Link>
            );
          })}
        </nav>
      )}
    </header>
  );
}
