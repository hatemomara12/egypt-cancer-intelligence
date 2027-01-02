"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import type { Session, User } from "@supabase/supabase-js";
import { getSupabaseClient, isSupabaseConfigured } from "@/lib/supabase";

interface AuthResult {
  error: string | null;
}

interface AuthContextValue {
  user: User | null;
  session: Session | null;
  loading: boolean;
  isSupabaseEnabled: boolean;
  signInWithOtp: (email: string) => Promise<AuthResult>;
  signInWithPassword: (email: string, password: string) => Promise<AuthResult>;
  signUpWithPassword: (email: string, password: string) => Promise<AuthResult>;
  resetPasswordForEmail: (email: string) => Promise<AuthResult>;
  updatePassword: (newPassword: string) => Promise<AuthResult>;
  signOut: () => Promise<void>;
}

export function localizeAuthError(rawError: string | null, lang: "ar" | "en"): string {
  if (!rawError) return "";
  const lower = rawError.toLowerCase();

  if (
    lower.includes("rate limit") ||
    lower.includes("too many requests") ||
    lower.includes("only request this after") ||
    lower.includes("over_email_send_rate_limit") ||
    lower.includes("429")
  ) {
    return lang === "ar"
      ? "تم إرسال عدة طلبات خلال وقت قصير؛ يُرجى الانتظار دقيقة واحدة ثم المحاولة مرة أخرى."
      : "Too many requests in a short period. Please wait a minute and try again.";
  }

  if (lower.includes("invalid login credentials")) {
    return lang === "ar"
      ? "البريد الإلكتروني أو كلمة المرور غير صحيحة."
      : "Incorrect email address or password.";
  }

  if (lower.includes("email not confirmed")) {
    return lang === "ar"
      ? "يرجى تأكيد بريدك الإلكتروني أولاً عبر الرابط المرسل إليك."
      : "Please verify your email address first using the confirmation link sent to you.";
  }

  if (lower.includes("same password") || lower.includes("should be different")) {
    return lang === "ar"
      ? "يجب أن تكون كلمة المرور الجديدة مختلفة عن كلمة المرور الحالية."
      : "New password must be different from your previous password.";
  }

  if (lower.includes("expired") || lower.includes("invalid") && lower.includes("token")) {
    return lang === "ar"
      ? "انتهت صلاحية رابط إعادة التعيين أو أنه غير صالح. يُرجى طلب رابط جديد."
      : "This reset link has expired or is invalid. Please request a new link.";
  }

  if (lower.includes("at least 6") || lower.includes("password should be")) {
    return lang === "ar"
      ? "يجب أن تتكون كلمة المرور من 6 أحرف على الأقل."
      : "Password must be at least 6 characters long.";
  }

  if (lower.includes("not configured")) {
    return lang === "ar"
      ? "خدمة الحسابات السحابية غير مفعّلة حالياً."
      : "Cloud account service is currently unavailable.";
  }

  return lang === "ar"
    ? "تعذّر إتمام الطلب حالياً. يرجى التحقق من البريد الإلكتروني والمحاولة مرة أخرى."
    : rawError;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  session: null,
  loading: false,
  isSupabaseEnabled: false,
  signInWithOtp: async () => ({ error: "Cloud sync not configured" }),
  signInWithPassword: async () => ({ error: "Cloud sync not configured" }),
  signUpWithPassword: async () => ({ error: "Cloud sync not configured" }),
  resetPasswordForEmail: async () => ({ error: "Cloud sync not configured" }),
  updatePassword: async () => ({ error: "Cloud sync not configured" }),
  signOut: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(isSupabaseConfigured);

  useEffect(() => {
    const client = getSupabaseClient();
    if (!client) {
      setLoading(false);
      return;
    }

    let mounted = true;
    client.auth
      .getSession()
      .then(({ data }) => {
        if (!mounted) return;
        setSession(data.session ?? null);
        setUser(data.session?.user ?? null);
      })
      .catch(() => {
        if (!mounted) return;
        setSession(null);
        setUser(null);
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    const {
      data: { subscription },
    } = client.auth.onAuthStateChange((_event, nextSession) => {
      if (!mounted) return;
      setSession(nextSession);
      setUser(nextSession?.user ?? null);
      setLoading(false);
    });

    return () => {
      mounted = false;
      subscription.unsubscribe();
    };
  }, []);

  const signInWithOtp = async (email: string): Promise<AuthResult> => {
    const client = getSupabaseClient();
    if (!client) return { error: "Cloud sync is not configured." };
    const redirectTo =
      typeof window !== "undefined" ? `${window.location.origin}/tracker` : undefined;
    const { error } = await client.auth.signInWithOtp({
      email: email.trim(),
      options: { emailRedirectTo: redirectTo },
    });
    return { error: error ? error.message : null };
  };

  const signInWithPassword = async (email: string, password: string): Promise<AuthResult> => {
    const client = getSupabaseClient();
    if (!client) return { error: "Cloud sync is not configured." };
    const { error } = await client.auth.signInWithPassword({
      email: email.trim(),
      password,
    });
    return { error: error ? error.message : null };
  };

  const signUpWithPassword = async (email: string, password: string): Promise<AuthResult> => {
    const client = getSupabaseClient();
    if (!client) return { error: "Cloud sync is not configured." };
    const redirectTo =
      typeof window !== "undefined" ? `${window.location.origin}/tracker` : undefined;
    const { error } = await client.auth.signUp({
      email: email.trim(),
      password,
      options: { emailRedirectTo: redirectTo },
    });
    return { error: error ? error.message : null };
  };

  const resetPasswordForEmail = async (email: string): Promise<AuthResult> => {
    const client = getSupabaseClient();
    if (!client) return { error: "Cloud sync is not configured." };
    const redirectTo =
      typeof window !== "undefined" ? `${window.location.origin}/reset-password` : undefined;
    const { error } = await client.auth.resetPasswordForEmail(email.trim(), {
      redirectTo,
    });
    return { error: error ? error.message : null };
  };

  const updatePassword = async (newPassword: string): Promise<AuthResult> => {
    const client = getSupabaseClient();
    if (!client) return { error: "Cloud sync is not configured." };
    const { error } = await client.auth.updateUser({ password: newPassword });
    return { error: error ? error.message : null };
  };

  const signOut = async (): Promise<void> => {
    const client = getSupabaseClient();
    if (!client) return;
    await client.auth.signOut();
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        session,
        loading,
        isSupabaseEnabled: isSupabaseConfigured,
        signInWithOtp,
        signInWithPassword,
        signUpWithPassword,
        resetPasswordForEmail,
        updatePassword,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
