"use client";

import React, { createContext, useCallback, useContext, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { CheckCircle2, Info, AlertTriangle, X } from "lucide-react";

export type ToastVariant = "success" | "info" | "warning";

interface ToastItem {
  id: string;
  message: string;
  variant: ToastVariant;
}

interface ToastContextValue {
  showToast: (message: string, variant?: ToastVariant) => void;
}

const ToastContext = createContext<ToastContextValue>({
  showToast: () => {},
});

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (message: string, variant: ToastVariant = "success") => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-2), { id, message, variant }]);
      setTimeout(() => {
        dismiss(id);
      }, 3400);
    },
    [dismiss]
  );

  return (
    <MotionConfig reducedMotion="user">
      <ToastContext.Provider value={{ showToast }}>
        {children}
        <div
          aria-live="polite"
          className="no-print pointer-events-none fixed bottom-5 inset-x-4 z-50 flex flex-col items-center gap-2 sm:items-end sm:inset-x-auto sm:end-5"
        >
          <AnimatePresence initial={false}>
            {toasts.map((t) => (
              <motion.div
                key={t.id}
                initial={{ opacity: 0, y: 16, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 10, scale: 0.96 }}
                transition={{ duration: 0.22, ease: "easeOut" }}
                className={`pointer-events-auto flex max-w-sm items-center gap-2.5 rounded-2xl border px-4 py-3 text-xs font-semibold shadow-lg backdrop-blur-md ${
                  t.variant === "warning"
                    ? "border-amber-200/90 bg-amber-50/95 text-amber-950"
                    : t.variant === "info"
                      ? "border-teal-200/90 bg-white/95 text-[#1E3A5F]"
                      : "border-emerald-200/90 bg-white/95 text-emerald-950"
                }`}
              >
                {t.variant === "warning" ? (
                  <AlertTriangle className="h-4 w-4 shrink-0 text-[#D97706]" />
                ) : t.variant === "info" ? (
                  <Info className="h-4 w-4 shrink-0 text-[#0D9488]" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-[#059669]" />
                )}
                <span className="leading-snug">{t.message}</span>
                <button
                  type="button"
                  onClick={() => dismiss(t.id)}
                  className="ms-1 rounded-md p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                  aria-label="Dismiss notification"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </ToastContext.Provider>
    </MotionConfig>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
