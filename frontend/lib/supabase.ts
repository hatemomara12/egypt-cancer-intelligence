import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import type { ChemoCheckResponse, SeverityLevel } from "@/lib/api";

const SUPABASE_URL = (process.env.NEXT_PUBLIC_SUPABASE_URL ?? "").trim();
const SUPABASE_ANON_KEY = (process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ?? "").trim();

export const isSupabaseConfigured = Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);

let cachedClient: SupabaseClient | null = null;

export function getSupabaseClient(): SupabaseClient | null {
  if (!isSupabaseConfigured) return null;
  if (!cachedClient) {
    cachedClient = createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
      },
    });
  }
  return cachedClient;
}

export interface TrackerLogEntry {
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
  source?: "local" | "cloud";
}

interface CloudChemoRow {
  id: string;
  log_date: string;
  cycle_number: number;
  days_since_session: number;
  temperature_c: number | null;
  symptoms: Array<{ name: string; severity: SeverityLevel }> | null;
  notes: string | null;
  triage_level: ChemoCheckResponse["triage_level"];
  headline: string | null;
  triggered_rules: string[] | null;
}

export async function fetchCloudChemoLogs(): Promise<TrackerLogEntry[]> {
  const client = getSupabaseClient();
  if (!client) return [];

  const { data, error } = await client
    .from("chemo_symptom_logs")
    .select(
      "id, log_date, cycle_number, days_since_session, temperature_c, symptoms, notes, triage_level, headline, triggered_rules"
    )
    .order("log_date", { ascending: false })
    .order("created_at", { ascending: false })
    .limit(100);

  if (error) {
    throw new Error(error.message);
  }

  return ((data ?? []) as CloudChemoRow[]).map((row) => ({
    id: row.id,
    date: row.log_date,
    cycle_number: row.cycle_number,
    days_since_session: row.days_since_session,
    temperature_c: row.temperature_c !== null ? Number(row.temperature_c) : null,
    symptoms: Array.isArray(row.symptoms) ? row.symptoms : [],
    notes: row.notes ?? "",
    triage_level: row.triage_level,
    headline: row.headline ?? "",
    triggered_rules: Array.isArray(row.triggered_rules) ? row.triggered_rules : [],
    source: "cloud",
  }));
}

export async function insertCloudChemoLog(
  userId: string,
  entry: Omit<TrackerLogEntry, "id" | "source">
): Promise<TrackerLogEntry> {
  const client = getSupabaseClient();
  if (!client) {
    throw new Error("Supabase is not configured");
  }

  const { data, error } = await client
    .from("chemo_symptom_logs")
    .insert({
      user_id: userId,
      log_date: entry.date,
      cycle_number: entry.cycle_number,
      days_since_session: entry.days_since_session,
      temperature_c: entry.temperature_c,
      symptoms: entry.symptoms,
      notes: entry.notes,
      triage_level: entry.triage_level,
      headline: entry.headline,
      triggered_rules: entry.triggered_rules,
    })
    .select(
      "id, log_date, cycle_number, days_since_session, temperature_c, symptoms, notes, triage_level, headline, triggered_rules"
    )
    .single();

  if (error || !data) {
    throw new Error(error?.message || "Failed to save log to cloud");
  }

  const row = data as CloudChemoRow;
  return {
    id: row.id,
    date: row.log_date,
    cycle_number: row.cycle_number,
    days_since_session: row.days_since_session,
    temperature_c: row.temperature_c !== null ? Number(row.temperature_c) : null,
    symptoms: Array.isArray(row.symptoms) ? row.symptoms : [],
    notes: row.notes ?? "",
    triage_level: row.triage_level,
    headline: row.headline ?? "",
    triggered_rules: Array.isArray(row.triggered_rules) ? row.triggered_rules : [],
    source: "cloud",
  };
}

export async function syncLocalLogsToCloud(
  userId: string,
  localEntries: TrackerLogEntry[]
): Promise<number> {
  const client = getSupabaseClient();
  if (!client || localEntries.length === 0) return 0;

  const payload = localEntries.map((entry) => ({
    user_id: userId,
    log_date: entry.date,
    cycle_number: entry.cycle_number,
    days_since_session: entry.days_since_session,
    temperature_c: entry.temperature_c,
    symptoms: entry.symptoms,
    notes: entry.notes,
    triage_level: entry.triage_level,
    headline: entry.headline,
    triggered_rules: entry.triggered_rules,
  }));

  const { error } = await client.from("chemo_symptom_logs").insert(payload);
  if (error) {
    throw new Error(error.message);
  }
  return payload.length;
}

export async function deleteMyChemoData(): Promise<number> {
  const client = getSupabaseClient();
  if (!client) return 0;

  const { data, error } = await client.rpc("delete_my_chemo_data");
  if (error) {
    throw new Error(error.message);
  }
  return typeof data === "number" ? data : 0;
}
