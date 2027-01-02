# وضوح | Wodouh — Medical Report Clarity & Oncology Support Platform

[![Live Demo](https://img.shields.io/badge/Live_Demo-wodouh--puce.vercel.app-0F766E?style=for-the-badge&logo=vercel&logoColor=white)](https://wodouh-puce.vercel.app)
[![Backend API](https://img.shields.io/badge/API_Health-Hugging_Face_Spaces-0D9488?style=for-the-badge&logo=fastapi&logoColor=white)](https://hatemomara-wodouh-api.hf.space/api/v1/health)
[![Next.js](https://img.shields.io/badge/Next.js-15_App_Router-0F172A?style=for-the-badge&logo=nextdotjs&logoColor=white)](frontend/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.12-009688?style=for-the-badge&logo=fastapi&logoColor=white)](backend/)
[![Supabase](https://img.shields.io/badge/Supabase-Auth_%26_RLS-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)](supabase/schema.sql)
[![Tests](https://img.shields.io/badge/Pytest-74_Passing-059669?style=for-the-badge&logo=pytest&logoColor=white)](tests/)
[![License](https://img.shields.io/badge/License-Open_Source-475569?style=for-the-badge)](AGENT_RULES.md)

**Live Production Endpoints**
- **Web App (Vercel):** https://wodouh-puce.vercel.app
- **Backend API (Hugging Face Spaces):** https://hatemomara-wodouh-api.hf.space
- **API Health Check:** https://hatemomara-wodouh-api.hf.space/api/v1/health

---

## Overview

**Wodouh (وضوح)** is an Arabic-first, bilingual (Arabic RTL / English LTR) HealthTech platform built to help Egyptian patients and families understand medical lab panels, radiology reports, and oncology terminology in plain language, track daily chemotherapy symptoms safely, and locate spatially verified oncology centers across Egypt.

The repository combines a **stateless, zero-retention FastAPI backend** (in-memory PDF/OCR extraction, Egyptian PII scrubbing, clinical safety guardrails, and grounded Gemini 2.5 Flash explanations) with a **Next.js 15 PWA frontend**, backed by an open epidemiological & geospatial data pipeline (IARC GLOBOCAN, WorldPop 2025, GADM v4.1, and 28 verified oncology centers).

> **Medical & Privacy Disclaimer:** Wodouh is strictly an educational and visit-preparation aid. It does **not** diagnose disease, confirm cancer staging, or prescribe/adjust medications or dosages. All uploaded files and report texts are processed strictly in RAM with automatic PII redaction and **zero server-side storage**. Urgent warning signs escalate immediately to Egypt Ambulance (**123**) and the Ministry of Health Hotline (**105**).

---

## Screenshots

### Home — Report Explainer & Dual-Report Comparison (Desktop RTL)
![Wodouh Home — Report Upload & Explainer](docs/screenshots/home.png)

### Egypt Cancer & Care Access Atlas (Desktop RTL)
![Wodouh Atlas — Egypt Cancer Burden & Governorate Spotlight](docs/screenshots/atlas.png)

### Daily Chemotherapy Symptom Tracker (Mobile PWA View)
<p align="center">
  <img src="docs/screenshots/mobile.png" alt="Wodouh Mobile — Daily Chemotherapy Symptom Tracker" width="380" />
</p>

---

## Key Features

- **Multi-Page Lab & Radiology Explainer (`/`, `POST /api/v1/explain`, `/api/v1/explain/file`, `/api/v1/explain/files`):**
  - Accepts up to **3 PDFs or images** per report plus direct mobile camera capture (`capture="environment"`), client-side `<canvas>` image compression (`1500px`, JPEG `0.85`), and non-blocking blur/brightness clarity checks.
  - Local in-memory text extraction via **PyMuPDF** + pre-warmed **RapidOCR** (never sends raw medical images to external vision APIs; hard 5 MB/file and 5-page PDF caps; magic-byte validation).
  - Mandatory deterministic **Egyptian PII Scrubber** (14-digit National IDs, `+20`/`01x` mobile numbers, names, emails, DOBs) before any parsing or LLM call.
  - Plain-language Arabic/English explanations powered by **Gemini 2.5 Flash** (`thinking_budget=0` low-latency config) grounded in a curated bilingual knowledge base (**96 glossary terms, 125 ZSTD-Parquet chunks**), with automatic deterministic offline fallback and visual reference-range gauges (`LabRangeBar`).
  - Covers **all general lab panels** (CBC, HbA1c, lipids, LFTs, KFTs, thyroid, vitamins, urinalysis, coagulation, cardiac) and **all radiology modalities** (X-Ray, Ultrasound, CT, MRI, DEXA, Echo, Mammogram, Pathology), with negation-aware critical value & red-flag triage (`123` / `105`).
- **Stateless Dual-Report Comparison (`POST /api/v1/compare`):**
  - Compares an older and newer report (PDFs, images, or text) strictly in RAM, computing deterministic numeric deltas, percent changes, and directional trends (`improved`, `worsened`, `stable`, `changed`) alongside targeted doctor follow-up questions.
- **Chemotherapy Symptom Tracker (`/tracker`, `POST /api/v1/tracker/check-entry`):**
  - Works immediately in browser `localStorage`-only mode with an interactive temperature trend chart (`38.0°C` fever threshold line), stateless red-flag triage, and 1-click printable/WhatsApp doctor summary.
  - Optional **Supabase Cloud Sync** gated by explicit user consent, strict PostgreSQL Row-Level Security (`auth.uid() = user_id`), and 1-click right-to-erasure (`delete_my_chemo_data()` RPC). Medical reports are never stored in Supabase.
- **Egypt Cancer Burden & Access Atlas (`/atlas`, `GET /api/v1/atlas/summary`):**
  - Plain-language national GLOBOCAN estimates (2026 release), interactive 27-governorate spatial accessibility spotlight, and visual comparison bars linking directly to pre-filtered centers.
- **Verified Egypt Oncology Centers Directory (`/centers`, `GET /api/v1/centers`):**
  - 28 spatially validated active oncology centers across 20 governorates with direct Google Maps links and automatic nearest-hub guidance for the 7 governorates without a local general center.
- **Accessibility & PWA Readiness:**
  - Installable standalone mobile PWA (`manifest.ts`, custom icons, install banner) and persistent **Senior Large-Text & High-Contrast Mode** (`أ+` / `A+`).

---

## Architecture & Tech Stack

```text
+-----------------------------------------------------------------------+
|                       User Browser / Mobile PWA                       |
|      Arabic RTL (default) / English LTR  •  Client <canvas> Compress  |
+----------------------------------+------------------------------------+
                                   |
                                   | HTTPS (Same-Origin /api/v1/* proxy)
                                   v
+-----------------------------------------------------------------------+
|                    Frontend — Vercel (Next.js 15)                     |
|   App Router • TypeScript • Tailwind CSS • Framer Motion • next/og    |
+-------------------+--------------------------------+------------------+
                    |                                |
   BACKEND_INTERNAL_URL (/api/v1/*)         Optional Auth & Chemo Logs ONLY
                    |                        (Strict RLS: auth.uid()=user_id)
                    v                                v
+-----------------------------------------+   +-------------------------+
|  Backend — Hugging Face Spaces (Docker) |   |   Supabase PostgreSQL   |
|  FastAPI + Uvicorn (Port 7860, UID 1000)|   |   chemo_symptom_logs    |
|  • PyMuPDF + RapidOCR (In-RAM Only)     |   |   delete_my_chemo_data()|
|  • Egyptian PII Scrubber (Pre-LLM Gate) |   +-------------------------+
|  • Deterministic Guardrails & Triage    |
|  • Hybrid KB Retriever (96 terms/125 ch)|
|  • Star Schema Mart (ZSTD Parquet)      |
+--------------------+--------------------+
                     | Redacted text + grounded context ONLY
                     v
       +---------------------------+
       |     Gemini 2.5 Flash      |
       | (thinking_budget=0 + safe |
       |  offline fallback)        |
       +---------------------------+
```

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Framer Motion, Lucide Icons, `next/og`, PWA Manifest |
| **Backend API** | FastAPI, Uvicorn, Pydantic v2, SlowAPI rate limiting, PyMuPDF (`fitz`), RapidOCR (`onnxruntime`), Pillow |
| **AI & Safety** | `google-genai` (Gemini 2.5 Flash), Hybrid BM25 + TF-IDF Retriever, Deterministic Egyptian PII Scrubber, 35-case Bilingual Safety Benchmark |
| **Data & GIS** | Python 3.12, DuckDB, ZSTD Parquet, GeoPandas, Rasterio, SciPy `cKDTree` (`EPSG:32636`) |
| **Optional Sync** | Supabase Auth + PostgreSQL with strict Row-Level Security (`supabase/schema.sql`) |
| **Deployment** | Vercel (Frontend), Hugging Face Spaces Docker / Render Blueprint (`Dockerfile`, `render.yaml`) |

---

## Local Development & Testing

### Prerequisites
- Python `3.12+` with virtual environment (`.venv`)
- Node.js `20+` and `npm`

### 1. Backend Setup (FastAPI on `http://127.0.0.1:8000`)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a local `.env` in the repository root (never commit secrets):

```env
GEMINI_API_KEY=your-gemini-api-key-optional
ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

> If `GEMINI_API_KEY` is omitted, the backend automatically runs in deterministic `offline_grounded` mode.

Start the API server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend Setup (Next.js on `http://localhost:3000`)

Create `frontend/.env.local` from `frontend/.env.example` using placeholder/your own values:

```env
BACKEND_INTERNAL_URL=http://127.0.0.1:8000
NEXT_PUBLIC_API_BASE_URL=
# Optional: omit both Supabase variables to run /tracker in local-only mode
NEXT_PUBLIC_SUPABASE_URL=https://your-project-ref.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-supabase-publishable-key
```

Install dependencies and run:

```powershell
cd frontend
npm install
npm run dev
```

Or launch both servers together on Windows PowerShell with the one-command helper:

```powershell
.\scripts\dev.ps1
```

### 3. Automated Test Suite & Production Build

Run all **74 automated tests** (ETL, GIS spatial accessibility, Star Schema mart, 35-case bilingual safety benchmark, PII zero-leak traps, in-memory PDF/image OCR, multi-page upload, dual-report comparator, and Streamlit parity):

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Verify the Next.js TypeScript & production build:

```powershell
npm --prefix frontend run build
```

---

## Supporting Documentation

- [Deployment Guide (Vercel + Hugging Face Spaces / Render + Supabase)](docs/deployment_guide.md)
- [Release 1 Executive Research Summary (GLOBOCAN + Spatial Accessibility)](reports/phase1_research_summary.md)
- [Power BI Star Schema Handoff Guide](docs/power_bi_handoff.md)
- [Engineering & Zero-Fabrication Rules](AGENT_RULES.md)
