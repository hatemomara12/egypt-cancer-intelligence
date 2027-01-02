# Wodouh (وضوح) — Free-Tier Production Deployment & Local Dev Guide

This guide covers deploying **Wodouh (وضوح)** on free tiers with zero server storage for medical reports:
- **Frontend (Next.js App Router):** Vercel (Free Hobby Tier)
- **Backend (FastAPI + PyMuPDF + RapidOCR):** Hugging Face Spaces Docker (16 GB RAM Free — recommended for OCR) **or** Render Free Tier
- **Optional Cloud Sync (`/tracker` chemo logs only):** Supabase (Free Tier, strict RLS `auth.uid() = user_id`)

---

## 1. Local Development (One Command)

From the repository root in Windows PowerShell:

```powershell
.\scripts\dev.ps1
```

This starts:
- FastAPI Backend on `http://127.0.0.1:8000` (Swagger UI at `/docs`, health at `/api/v1/health`)
- Next.js Frontend on `http://localhost:3000` (same-origin proxy forwards `/api/v1/*` to `127.0.0.1:8000`)

Press `Ctrl+C` to stop both servers cleanly. To launch in two separate console windows instead, run:

```powershell
.\scripts\dev.ps1 -SeparateWindows
```

Create `frontend/.env.local` (gitignored) from `frontend/.env.example` if you want to enable optional Supabase sync locally.

---

## 2. Optional Step: Initialize Supabase Schema (Phase 3 Chemo Tracker Sync)

> Skip this step if you want `/tracker` to run in 100% browser `localStorage`-only mode.

1. Open your Supabase project -> **SQL Editor** -> paste and run `supabase/schema.sql`.
   - Creates `public.chemo_symptom_logs` with strict Row-Level Security (`auth.uid() = user_id`).
   - Creates the `public.delete_my_chemo_data()` RPC for 1-click Egyptian PDPL erasure.
   - **Zero medical reports or PDFs are ever stored in Supabase.**
2. Under **Authentication -> URL Configuration**, add your allowed redirect URLs:
   - `http://localhost:3000/tracker`
   - `https://<your-vercel-domain>.vercel.app/tracker`

---

## 3. Deploy Backend (Choose Option A or Option B)

### Option A: Hugging Face Spaces — Docker (Recommended Free Tier: 16 GB RAM)
RapidOCR + PyMuPDF run comfortably with plenty of RAM headroom on HF Spaces free CPU Basic tier.

1. Create a new **Space** on Hugging Face -> SDK: **Docker (Blank)** -> Visibility: Public.
2. Push this repository (or sync branch) to the Space remote. The root `Dockerfile` automatically listens on port `7860` as UID `1000`.
3. In Space **Settings -> Variables and secrets**:
   - **Secret:** `GEMINI_API_KEY` (optional; if omitted, Wodouh runs cleanly in deterministic `offline_grounded` mode)
   - **Variable:** `ALLOWED_ORIGINS` = `https://<your-vercel-domain>.vercel.app,http://localhost:3000`
4. Verify your live backend URL:
   - `https://<your-hf-username>-<your-space-name>.hf.space/api/v1/health`

### Option B: Render — Docker Blueprint (Free Tier: 512 MB RAM)
1. In Render Dashboard -> **New + -> Blueprint** -> connect your GitHub repository (branch `v2-wodouh-backend` or `main`).
2. Render automatically detects `render.yaml` and `Dockerfile` (health check `/api/v1/health`).
3. Set environment variables in Render:
   - `ALLOWED_ORIGINS` = `https://<your-vercel-domain>.vercel.app,http://localhost:3000`
   - `GEMINI_API_KEY` (optional secret)
4. Note: Render's 512 MB free tier runs digital PDFs and text explanations cleanly; for heavy image OCR traffic, Option A (HF Spaces 16 GB RAM) is recommended.

---

## 4. Deploy Frontend on Vercel (Free Hobby Tier)

1. Import your GitHub repository in **Vercel** -> **Add New Project**.
2. Set **Root Directory** to `frontend` (Framework Preset: **Next.js**).
3. Add **Environment Variables** in Vercel Project Settings:
   - `BACKEND_INTERNAL_URL` = `https://<your-backend-url>` (e.g., your `.hf.space` or `.onrender.com` URL — no trailing slash).
     *Because `frontend/next.config.ts` rewrites `/api/v1/:path*` to `BACKEND_INTERNAL_URL`, browser requests stay same-origin with zero CORS issues.*
   - `NEXT_PUBLIC_SUPABASE_URL` = `https://<your-project-ref>.supabase.co` *(optional)*
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY` = `<your-supabase-publishable-key>` *(optional)*
   - Leave `NEXT_PUBLIC_API_BASE_URL` unset (or blank) to use the built-in same-origin proxy.
4. Click **Deploy** and test:
   - `/` — Report explainer (text + PDF/image upload)
   - `/tracker` — Local-only + optional Supabase cloud sync
   - `/centers` — 28 verified Egyptian oncology centers
   - `/atlas` — GLOBOCAN 2024 + Spatial Accessibility + 35/35 AI Safety benchmark
