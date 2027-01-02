-- =============================================================================
-- Wodouh (وضوح) — Phase 3 Optional Cloud Sync Schema (Supabase PostgreSQL)
-- =============================================================================
-- PRIVACY & EGYPTIAN PDPL ARCHITECTURE:
--   1. Medical reports, uploaded PDFs/images, and lab explanations are NEVER
--      stored in Supabase (100% zero-retention in FastAPI RAM only).
--   2. This table stores ONLY opt-in Chemotherapy Symptom Tracker entries for
--      authenticated users who explicitly grant PDPL consent in the UI.
--   3. Strict Row-Level Security (RLS) isolates every row to `auth.uid() = user_id`.
--   4. Users can permanently erase all of their cloud logs in 1 click via the
--      `delete_my_chemo_data()` RPC.
-- =============================================================================

create extension if not exists pgcrypto;

create table if not exists public.chemo_symptom_logs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    log_date date not null,
    cycle_number smallint not null check (cycle_number between 1 and 99),
    days_since_session smallint not null check (days_since_session between 0 and 365),
    temperature_c numeric(4,1) check (temperature_c is null or (temperature_c >= 34.0 and temperature_c <= 43.5)),
    symptoms jsonb not null default '[]'::jsonb,
    notes text not null default '',
    triage_level text not null check (
        triage_level in ('EMERGENCY_RED_FLAG', 'CONTACT_ONCOLOGIST_SOON', 'ROUTINE_LOG')
    ),
    headline text not null default '',
    triggered_rules jsonb not null default '[]'::jsonb,
    pdpl_consent_at timestamptz not null default now(),
    created_at timestamptz not null default now()
);

create index if not exists idx_chemo_symptom_logs_user_date
    on public.chemo_symptom_logs (user_id, log_date desc, created_at desc);

-- -----------------------------------------------------------------------------
-- Strict Row-Level Security (RLS) — auth.uid() = user_id
-- -----------------------------------------------------------------------------
alter table public.chemo_symptom_logs enable row level security;

drop policy if exists "Users can view their own chemo logs" on public.chemo_symptom_logs;
create policy "Users can view their own chemo logs"
    on public.chemo_symptom_logs
    for select
    to authenticated
    using (auth.uid() = user_id);

drop policy if exists "Users can insert their own chemo logs" on public.chemo_symptom_logs;
create policy "Users can insert their own chemo logs"
    on public.chemo_symptom_logs
    for insert
    to authenticated
    with check (auth.uid() = user_id);

drop policy if exists "Users can update their own chemo logs" on public.chemo_symptom_logs;
create policy "Users can update their own chemo logs"
    on public.chemo_symptom_logs
    for update
    to authenticated
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

drop policy if exists "Users can delete their own chemo logs" on public.chemo_symptom_logs;
create policy "Users can delete their own chemo logs"
    on public.chemo_symptom_logs
    for delete
    to authenticated
    using (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- Right-to-Erasure RPC (Egyptian PDPL) — Permanently deletes caller's logs
-- -----------------------------------------------------------------------------
create or replace function public.delete_my_chemo_data()
returns integer
language plpgsql
security definer
set search_path = public
as $$
declare
    v_uid uuid := auth.uid();
    v_deleted integer := 0;
begin
    if v_uid is null then
        raise exception 'Not authenticated';
    end if;

    delete from public.chemo_symptom_logs
    where user_id = v_uid;

    get diagnostics v_deleted = row_count;
    return v_deleted;
end;
$$;

revoke all on function public.delete_my_chemo_data() from public;
grant execute on function public.delete_my_chemo_data() to authenticated;
