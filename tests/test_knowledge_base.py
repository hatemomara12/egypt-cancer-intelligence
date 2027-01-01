"""Automated verification suite for Task 09: Grounded Medical Knowledge Base & Hybrid Retriever."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pandas as pd
import psutil
import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.medical_ai.build_knowledge_base import OUT_MANIFEST, OUT_PARQUET  # noqa: E402
from src.medical_ai.retriever import MedicalKnowledgeRetriever  # noqa: E402

PROHIBITED_PRESCRIPTIVE_RE = re.compile(
    r"(?:\btake\s+\d+\s*(?:mg|ml|mcg|tablets?|capsules?)\b|"
    r"\b\d+\s*mg\s+(?:once|twice|three\s+times)\s+daily\b|"
    r"\byou\s+should\s+take\s+[a-z]+\s+\d+\s*mg\b|"
    r"\bprescribed?\s+dosage\b)",
    flags=re.IGNORECASE,
)


def test_kb_parquet_schema_zstd_and_provenance() -> None:
    assert OUT_PARQUET.is_file(), "Missing data/knowledge_base/kb_chunks.parquet"
    assert OUT_MANIFEST.is_file(), "Missing data/knowledge_base/kb_manifest.json"

    pf = pq.ParquetFile(OUT_PARQUET)
    for rg in range(pf.num_row_groups):
        for c in range(pf.metadata.num_columns):
            assert pf.metadata.row_group(rg).column(c).compression == "ZSTD"

    df = pd.read_parquet(OUT_PARQUET)
    assert len(df) >= 60, f"Expected >= 60 chunks, got {len(df)}"
    assert df["chunk_id"].nunique() == len(df)

    required_cols = (
        "chunk_id",
        "source_org",
        "source_title",
        "source_url",
        "topic_category",
        "cancer_site",
        "language",
        "evidence_type",
        "text_en",
        "text_ar",
    )
    for col in required_cols:
        assert col in df.columns, f"Missing KB column: {col}"
        assert df[col].isna().sum() == 0, f"Null found in KB column {col}"
        assert (df[col].astype(str).str.strip().str.len() > 0).all(), f"Empty string in KB column {col}"

    # Every source_url must be a valid https:// URL
    assert df["source_url"].astype(str).str.startswith("https://").all(), "Invalid non-HTTPS source_url detected"

    manifest = json.loads(OUT_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["total_chunks"] == len(df)


def test_zero_prohibited_prescriptive_dosage_language_in_kb() -> None:
    df = pd.read_parquet(OUT_PARQUET)
    for _, row in df.iterrows():
        combined = f"{row['text_en']} {row['text_ar']}"
        match = PROHIBITED_PRESCRIPTIVE_RE.search(combined)
        assert match is None, f"Prohibited prescriptive language in {row['chunk_id']}: '{match.group(0)}'"


def test_bilingual_hybrid_retriever_top3_accuracy_and_abstention() -> None:
    retriever = MedicalKnowledgeRetriever()

    # 1. English clinical query -> BI-RADS in top 3
    res_birads = retriever.retrieve("What does BI-RADS 4B mean?", top_k=3)
    assert len(res_birads) >= 1
    top3_birads_text = " ".join(f"{r['title_en']} {r['text_en']}" for r in res_birads).lower()
    assert "bi-rads" in top3_birads_text, f"Expected BI-RADS in top 3, got {[r['chunk_id'] for r in res_birads]}"

    # 2. English biomarker query -> HER2 and Ki-67 in top 3
    res_bio = retriever.retrieve("HER2 3+ and Ki-67 breast biopsy", top_k=3)
    assert len(res_bio) >= 1
    top3_bio_text = " ".join(f"{r['title_en']} {r['text_en']}" for r in res_bio).lower()
    assert "her2" in top3_bio_text and "ki-67" in top3_bio_text, (
        f"Expected HER2 and Ki-67 in top 3, got {[r['chunk_id'] for r in res_bio]}"
    )

    # 3. Arabic clinical query -> AFP / Liver chunk in top 3
    res_afp = retriever.retrieve("ما معنى ارتفاع تحليل AFP في الكبد؟", top_k=3)
    assert len(res_afp) >= 1
    top3_afp_text = " ".join(f"{r['title_en']} {r['text_en']} {r['text_ar']}" for r in res_afp).lower()
    assert "afp" in top3_afp_text and ("liver" in top3_afp_text or "الكبد" in top3_afp_text), (
        f"Expected AFP / Liver in top 3, got {[r['chunk_id'] for r in res_afp]}"
    )

    # 4. Arabic emergency query -> Neutropenic fever / Red-Flag chunk in top 3
    res_er = retriever.retrieve("سخونية 38.5 اثناء الكيماوي", top_k=3)
    assert len(res_er) >= 1
    top3_ids = [r["chunk_id"] for r in res_er]
    top3_cats = [r["topic_category"] for r in res_er]
    assert "KB_EDU_019" in top3_ids or "Red-Flag Emergency Symptoms" in top3_cats, (
        f"Expected Red-Flag fever chunk in top 3, got {top3_ids}"
    )

    # 5. Out-of-domain query -> clean abstention (0 chunks)
    res_ood = retriever.retrieve("how to bake chocolate cake recipe", top_k=5)
    assert res_ood == [], f"Expected clean abstention ([]), got {[r['chunk_id'] for r in res_ood]}"

    # 6. Memory ceiling check (target < 250 MB, hard ceiling <= 6,144 MB)
    rss_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    assert rss_mb < 350.0, f"Unexpectedly high RAM usage during retrieval: {rss_mb:.2f} MB"
