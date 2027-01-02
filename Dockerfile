# =============================================================================
# Wodouh (وضوح) Medical Clarity API — Free-Tier Production Container
# Compatible with BOTH Hugging Face Spaces (Docker, port 7860) and Render ($PORT)
# =============================================================================
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/user \
    PORT=7860

# Minimal native runtime libs required by ONNXRuntime / RapidOCR / Pillow on Debian slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (UID 1000 required by Hugging Face Spaces)
RUN useradd -m -u 1000 user

WORKDIR /app

# Install lightweight FastAPI + in-memory PDF/OCR backend dependencies
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --upgrade pip && pip install -r backend/requirements.txt

# Copy strictly the curated runtime assets (zero raw rasters, zero secrets, zero frontend)
COPY backend ./backend
COPY src ./src
COPY configs ./configs
COPY data/mart ./data/mart
COPY data/knowledge_base ./data/knowledge_base
COPY data/processed/analytics_spatial_access_national.parquet ./data/processed/analytics_spatial_access_national.parquet
COPY reports/safety_benchmark_results.csv ./reports/safety_benchmark_results.csv

RUN chown -R user:user /app
USER user

EXPOSE 7860

# Honors Render's injected $PORT automatically; defaults to 7860 for Hugging Face Spaces
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
