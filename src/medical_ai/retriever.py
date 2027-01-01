"""Task 09: Lightweight Bilingual Hybrid Retriever (BM25 + Sparse TF-IDF Cosine + Alias Boost).

Zero-bloat, Streamlit-Cloud-friendly architecture:
  - Pure Python + NumPy + SciPy sparse matrices (`<= 100 MB` RAM; zero PyTorch / multi-GB models).
  - Bilingual English & Arabic normalization (Alef/Ta-Marbuta/Ya unification, diacritics removal,
    Arabic definite-article stemming, and Egyptian colloquial oncology keyword mapping).
  - Hybrid scoring:
      1. BM25 (k1=1.5, b=0.75) over normalized bilingual word tokens
      2. Sparse TF-IDF cosine similarity (word tokens + character 3–5 n-grams)
      3. Deterministic clinical marker / glossary alias boost (e.g., BI-RADS, LI-RADS, HER2, Ki-67, AFP, T2N1M0)
  - Fail-safe abstention: returns `[]` when no chunk satisfies lexical/clinical grounding & `min_score`.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KB_PARQUET = PROJECT_ROOT / "data" / "knowledge_base" / "kb_chunks.parquet"
DEFAULT_GLOSSARY_JSON = PROJECT_ROOT / "configs" / "oncology_glossary_bilingual.json"

_AR_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_AR_DIGIT_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_AR_LETTER_TRANS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي"})
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[\-\+\.][a-z0-9]+)*\+?|[\u0621-\u064a0-9]+", flags=re.IGNORECASE)
_TNM_CODE_RE = re.compile(r"\b[cp]?t[0-4][a-c]?n[0-3][a-c]?m[01]\b", flags=re.IGNORECASE)

# Bilingual stopwords excluded from scoring so generic filler never triggers false hits
_STOPWORDS: set[str] = {
    # English
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "has", "have",
    "how", "i", "if", "in", "is", "it", "its", "mean", "meaning", "my", "of", "on", "or", "should",
    "that", "the", "their", "this", "to", "was", "we", "what", "when", "where", "which", "who", "why", "with", "you", "your",
    # Arabic (normalized) & Egyptian colloquial fillers
    "ما", "ماذا", "معني", "معناه", "معناها", "يعني", "ايه", "اي", "في", "من", "عن", "علي", "الي",
    "هو", "هي", "هم", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي", "هل", "كيف", "متي", "اين", "لماذا",
    "او", "و", "ان", "مع", "اثناء", "خلال", "بعد", "قبل", "عندي", "لدي", "يا", "دكتور", "لو", "سمحت",
}

# Egyptian colloquial -> standard bilingual oncology query expansion (transparent & deterministic)
_COLLOQUIAL_EXPANSIONS: dict[str, list[str]] = {
    "سخونيه": ["حراره", "fever", "neutropenic", "كيماوي"],
    "سخونه": ["حراره", "fever", "neutropenic", "كيماوي"],
    "حراره": ["سخونيه", "fever", "neutropenic"],
    "كيماوي": ["chemotherapy", "neutropenia", "حراره"],
    "كيميائي": ["chemotherapy", "neutropenia"],
    "اشعاعي": ["radiotherapy", "margins"],
    "عينه": ["biopsy", "خزعه", "pathology"],
    "خزعه": ["biopsy", "عينه", "pathology"],
    "تحليل": ["marker", "lab", "دلالات"],
    "ورم": ["tumor", "cancer", "سرطان"],
    "بؤره": ["lesion", "li-rads", "كبد"],
    "كبد": ["liver", "hcc", "afp", "li-rads"],
    "ثدي": ["breast", "bi-rads", "ماموجرام"],
    "قولون": ["colorectal", "colon", "cea"],
    "مثانه": ["bladder", "turbt", "cystoscopy"],
    "رئه": ["lung", "nsclc", "egfr"],
    "ليمفوما": ["lymphoma", "nhl", "cd20", "pet-ct"],
    "خطيره": ["emergency", "red", "flag", "طوارئ"],
    "طوارئ": ["emergency", "red", "flag", "عاجل"],
    # Routine Egyptian lab & radiology terms
    "كوليسترول": ["cholesterol", "ldl", "hdl", "lipid"],
    "دهون": ["lipid", "triglycerides", "cholesterol"],
    "انزيمات": ["ast", "alt", "sgot", "sgpt", "liver"],
    "انزيم": ["ast", "alt", "alp", "ggt", "ldh"],
    "صفراء": ["bilirubin", "liver"],
    "كرياتينين": ["creatinine", "egfr", "kidney"],
    "كلي": ["kidney", "creatinine", "egfr", "urea"],
    "سكر": ["glucose", "hba1c", "diabetes"],
    "تراكمي": ["hba1c", "glucose"],
    "غده": ["thyroid", "tsh", "ti-rads"],
    "درقيه": ["thyroid", "tsh", "ti-rads"],
    "انيميا": ["anemia", "hemoglobin", "ferritin", "cbc"],
    "هيموجلوبين": ["hemoglobin", "anemia", "cbc"],
    "حديد": ["ferritin", "iron", "anemia"],
    "فيتامين": ["vitamin", "b12"],
    "ترسيب": ["esr", "crp", "inflammation"],
    "رنين": ["mri", "magnetic", "pi-rads"],
    "مقطعيه": ["ct", "computed", "tomography"],
    "سونار": ["ultrasound", "sonar", "doppler"],
    "دوبلر": ["doppler", "ultrasound"],
    "ايكو": ["echo", "echocardiogram", "lvef"],
    "هشاشه": ["dexa", "bone", "density"],
    "عظام": ["dexa", "bone", "x-ray"],
    "قلب": ["ecg", "ekg", "echo", "echocardiogram"],
    "منظار": ["endoscopy", "colonoscopy", "cystoscopy", "bronchoscopy"],
}


# Generic geographic/temporal/common words that appear in KB chunks but do NOT by themselves
# establish oncology/medical domain relevance (prevents false hits like "Best football player in Egypt 2026").
_NON_DOMAIN_CONTEXT_TOKENS: set[str] = {
    "egypt", "egyptian", "cairo", "alexandria", "giza", "luxor", "assiut", "mansoura",
    "2022", "2023", "2024", "2025", "2026", "2027", "100",
    "best", "top", "new", "old", "big", "small", "high", "low", "good", "bad", "one", "two", "three",
    "first", "second", "third", "more", "most", "very", "much", "many", "some", "all", "only",
    "time", "year", "years", "month", "months", "day", "days", "week", "weeks", "way", "part", "make", "need",
    "مصر", "مصريه", "المصريه", "القاهره", "الاسكندريه", "افضل", "احسن", "اكبر", "جديد", "فقط", "جدا", "يوم", "سنه",
}


def normalize_bilingual_text(text: str) -> str:
    """Normalize Arabic letters/diacritics and lowercase ASCII while preserving clinical symbols."""
    if not text:
        return ""
    s = _AR_DIACRITICS_RE.sub("", text)
    s = s.translate(_AR_DIGIT_TRANS).translate(_AR_LETTER_TRANS)
    return s.lower().strip()


def tokenize_bilingual(text: str, expand_colloquial: bool = False) -> list[str]:
    """Extract normalized word tokens + Arabic definite-article stems + punctuation-stripped clinical variants."""
    norm = normalize_bilingual_text(text)
    raw_tokens = _TOKEN_RE.findall(norm)
    tokens: list[str] = []

    for tok in raw_tokens:
        if len(tok) <= 1 or tok in _STOPWORDS:
            continue
        tokens.append(tok)

        # Punctuation-stripped variant for hyphenated/plus clinical codes (e.g., bi-rads -> birads, her2+ -> her2)
        if any(ch in tok for ch in ("-", "+", ".")):
            compact = re.sub(r"[\-\+\.]", "", tok)
            if len(compact) >= 2 and compact != tok and compact not in _STOPWORDS:
                tokens.append(compact)
            for part in re.split(r"[\-\+\.]", tok):
                if len(part) >= 2 and part not in _STOPWORDS:
                    tokens.append(part)

        # Lightweight Arabic prefix stripping (ال / وال / بال / لل / فال)
        if "\u0621" <= tok[0] <= "\u064a":
            stem = tok
            for pref in ("وال", "بال", "كال", "فال", "ال", "لل"):
                if stem.startswith(pref) and len(stem) - len(pref) >= 3:
                    stem = stem[len(pref):]
                    break
            if stem != tok and stem not in _STOPWORDS:
                tokens.append(stem)

            if expand_colloquial:
                for key in (tok, stem):
                    if key in _COLLOQUIAL_EXPANSIONS:
                        tokens.extend(_COLLOQUIAL_EXPANSIONS[key])

    # Recognize full TNM patterns like T2N1M0 / pT2N1M0 and add 'tnm' + 'staging'
    if expand_colloquial and _TNM_CODE_RE.search(norm):
        tokens.extend(["tnm", "staging"])

    return tokens


def extract_char_ngrams(text: str, min_n: int = 3, max_n: int = 5) -> list[str]:
    """Word-boundary character n-grams over non-stopword tokens for Arabic/English morphological matching."""
    toks = [t for t in tokenize_bilingual(text, expand_colloquial=False) if len(t) >= 3]
    ngrams: list[str] = []
    for tok in toks:
        padded = f"<{tok}>"
        L = len(padded)
        for n in range(min_n, max_n + 1):
            if L < n:
                continue
            for i in range(L - n + 1):
                ngrams.append(padded[i : i + n])
    return ngrams


class MedicalKnowledgeRetriever:
    """Lightweight, deterministic hybrid retriever (BM25 + Sparse TF-IDF Cosine + Clinical Alias Boost)."""

    def __init__(
        self,
        kb_parquet_path: Path | None = None,
        glossary_path: Path | None = None,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
    ) -> None:
        self.kb_path = Path(kb_parquet_path) if kb_parquet_path else DEFAULT_KB_PARQUET
        self.glossary_path = Path(glossary_path) if glossary_path else DEFAULT_GLOSSARY_JSON
        if not self.kb_path.is_file():
            raise FileNotFoundError(
                f"FAIL LOUD: Knowledge base Parquet not found at {self.kb_path}. "
                "Run `python src/medical_ai/build_knowledge_base.py` first."
            )

        self.k1 = bm25_k1
        self.b = bm25_b
        self.df = pd.read_parquet(self.kb_path).reset_index(drop=True)
        self.n_docs = len(self.df)
        if self.n_docs == 0:
            raise ValueError("FAIL LOUD: Knowledge base Parquet contains 0 chunks.")

        # Build bilingual searchable text per chunk
        self._doc_texts: list[str] = []
        self._doc_tokens: list[list[str]] = []
        self._doc_term_freqs: list[Counter[str]] = []
        self._doc_lengths: np.ndarray = np.zeros(self.n_docs, dtype=np.float64)

        for idx, row in self.df.iterrows():
            combined = " ".join(
                [
                    str(row.get("title_en", "")),
                    str(row.get("title_ar", "")),
                    str(row.get("text_en", "")),
                    str(row.get("text_ar", "")),
                    str(row.get("search_keywords", "")),
                    str(row.get("topic_category", "")),
                    str(row.get("cancer_site", "")),
                ]
            )
            self._doc_texts.append(normalize_bilingual_text(combined))
            toks = tokenize_bilingual(combined, expand_colloquial=False)
            self._doc_tokens.append(toks)
            self._doc_term_freqs.append(Counter(toks))
            self._doc_lengths[idx] = float(len(toks))

        self._avgdl = float(self._doc_lengths.mean()) if self.n_docs > 0 else 1.0

        # 1. BM25 IDF table
        df_counts: Counter[str] = Counter()
        for tf in self._doc_term_freqs:
            df_counts.update(tf.keys())
        self._bm25_idf: dict[str, float] = {
            term: math.log(1.0 + (self.n_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df_counts.items()
        }

        # 2. Sparse TF-IDF matrices (word + char_wb n-grams)
        self._word_vocab, self._word_idf, self._word_tfidf = self._build_sparse_tfidf(self._doc_tokens)
        char_docs = [extract_char_ngrams(txt) for txt in self._doc_texts]
        self._char_vocab, self._char_idf, self._char_tfidf = self._build_sparse_tfidf(char_docs)

        # 3. Clinical term & alias lookup table from glossary + high-signal markers
        self._alias_to_doc_indices: dict[str, set[int]] = self._build_alias_index()

    def _build_sparse_tfidf(
        self, tokenized_docs: list[list[str]]
    ) -> tuple[dict[str, int], np.ndarray, csr_matrix]:
        vocab: dict[str, int] = {}
        doc_freq: Counter[int] = Counter()
        per_doc_counts: list[Counter[int]] = []

        for toks in tokenized_docs:
            c: Counter[int] = Counter()
            for tok in toks:
                vid = vocab.get(tok)
                if vid is None:
                    vid = len(vocab)
                    vocab[tok] = vid
                c[vid] += 1
            per_doc_counts.append(c)
            doc_freq.update(c.keys())

        n_vocab = len(vocab)
        idf = np.zeros(n_vocab, dtype=np.float64)
        for vid, df_val in doc_freq.items():
            idf[vid] = math.log((1.0 + self.n_docs) / (1.0 + df_val)) + 1.0

        rows_idx: list[int] = []
        cols_idx: list[int] = []
        vals: list[float] = []
        for d_i, c in enumerate(per_doc_counts):
            if not c:
                continue
            weights = {vid: (1.0 + math.log(cnt)) * idf[vid] for vid, cnt in c.items()}
            norm = math.sqrt(sum(w * w for w in weights.values()))
            if norm <= 0.0:
                continue
            for vid, w in weights.items():
                rows_idx.append(d_i)
                cols_idx.append(vid)
                vals.append(w / norm)

        mat = csr_matrix((vals, (rows_idx, cols_idx)), shape=(self.n_docs, n_vocab), dtype=np.float64)
        return vocab, idf, mat

    def _build_alias_index(self) -> dict[str, set[int]]:
        aliases_set: set[str] = {
            "bi-rads", "birads", "li-rads", "lirads", "ti-rads", "tirads", "pi-rads", "pirads",
            "tnm", "her2", "ki-67", "ki67",
            "afp", "cea", "ca 15-3", "ca 125", "psa", "cbc", "anc", "cd20", "egfr", "alk", "pd-l1",
            "turbt", "pet-ct", "suvmax", "mibc", "nmibc", "nsclc", "hcc", "nhl", "dlbcl", "dcis", "idc", "tnbc",
            "msi", "mmr", "lvi", "neutropenia", "neutropenic fever",
            "ast", "sgot", "alt", "sgpt", "ldl", "hdl", "cholesterol", "triglycerides", "bilirubin", "albumin",
            "alp", "ggt", "inr", "creatinine", "urea", "bun", "uric acid", "hba1c", "tsh", "ferritin",
            "vitamin d", "vitamin b12", "crp", "esr", "mri", "ct scan", "ultrasound", "sonar", "doppler",
            "x-ray", "dexa", "echo", "echocardiogram", "ecg", "ekg", "endoscopy", "ldh",
            "سخونيه", "سخونه", "حراره", "كيماوي", "صحه المراه", "100 مليون صحه",
            "كوليسترول", "انزيمات الكبد", "رنين مغناطيسي", "سونار", "اشعه مقطعيه", "سكر تراكمي", "مخزون الحديد",
        }
        if self.glossary_path.is_file():
            g_data = json.loads(self.glossary_path.read_text(encoding="utf-8"))
            for item in g_data.get("terms", []):
                aliases_set.add(normalize_bilingual_text(str(item["term"])))
                for al in item.get("aliases", []):
                    norm_al = normalize_bilingual_text(str(al))
                    if len(norm_al) >= 2:
                        aliases_set.add(norm_al)

        alias_map: dict[str, set[int]] = {}
        for al in sorted(aliases_set):
            if len(al) < 2:
                continue
            matched_docs: set[int] = set()
            pat = re.compile(rf"(?<![a-z0-9\u0621-\u064a]){re.escape(al)}(?![a-z0-9\u0621-\u064a])")
            for idx, doc_txt in enumerate(self._doc_texts):
                if pat.search(doc_txt):
                    matched_docs.add(idx)
            if matched_docs:
                alias_map[al] = matched_docs
        return alias_map

    def _query_tfidf_cosine(
        self,
        tokens: list[str],
        vocab: dict[str, int],
        idf: np.ndarray,
        mat: csr_matrix,
    ) -> np.ndarray:
        if not tokens or mat.shape[1] == 0:
            return np.zeros(self.n_docs, dtype=np.float64)
        c = Counter(t for t in tokens if t in vocab)
        if not c:
            return np.zeros(self.n_docs, dtype=np.float64)
        cols = [vocab[t] for t in c]
        weights = np.array([(1.0 + math.log(cnt)) * idf[vocab[t]] for t, cnt in c.items()], dtype=np.float64)
        norm = float(np.linalg.norm(weights))
        if norm <= 0.0:
            return np.zeros(self.n_docs, dtype=np.float64)
        q_vec = csr_matrix((weights / norm, (np.zeros(len(cols), dtype=np.int32), cols)), shape=(1, mat.shape[1]))
        return np.asarray((mat @ q_vec.T).toarray()).ravel()

    def _bm25_scores(self, query_tokens: list[str]) -> np.ndarray:
        scores = np.zeros(self.n_docs, dtype=np.float64)
        unique_q = list(dict.fromkeys(query_tokens))
        if not unique_q:
            return scores

        max_possible = 0.0
        for qtok in unique_q:
            idf = self._bm25_idf.get(qtok)
            if idf is None:
                continue
            max_possible += idf * (self.k1 + 1.0)
            for d_i, tf_counter in enumerate(self._doc_term_freqs):
                tf = tf_counter.get(qtok, 0)
                if tf <= 0:
                    continue
                dl = self._doc_lengths[d_i]
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / self._avgdl))
                scores[d_i] += idf * ((tf * (self.k1 + 1.0)) / denom)

        if max_possible > 0.0:
            # Smooth bounded normalization into [0, 1]
            scores = scores / (scores + 2.5)
        return scores

    def _alias_boosts(self, query: str) -> np.ndarray:
        boosts = np.zeros(self.n_docs, dtype=np.float64)
        q_norm = normalize_bilingual_text(query)
        matched_aliases: list[str] = []

        for al in self._alias_to_doc_indices:
            if al in q_norm:
                pat = re.compile(rf"(?<![a-z0-9\u0621-\u064a]){re.escape(al)}(?![a-z0-9\u0621-\u064a])")
                if pat.search(q_norm):
                    matched_aliases.append(al)

        if _TNM_CODE_RE.search(q_norm) and "tnm" in self._alias_to_doc_indices:
            matched_aliases.append("tnm")

        for al in set(matched_aliases):
            docs = self._alias_to_doc_indices.get(al, set())
            for d_i in docs:
                # Extra precision boost when the alias appears directly in the chunk's title
                title_norm = normalize_bilingual_text(
                    f"{self.df.at[d_i, 'title_en']} {self.df.at[d_i, 'title_ar']}"
                )
                boosts[d_i] += 0.35 if al in title_norm else 0.16
        return np.minimum(boosts, 0.70)

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        cancer_site: str | None = None,
        min_score: float = 0.05,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k grounded bilingual educational chunks for a clinical/patient query.

        Returns an empty list (`[]`) when no chunk achieves lexical/clinical grounding above `min_score`.
        """
        if not query or not query.strip():
            return []

        q_tokens = tokenize_bilingual(query, expand_colloquial=True)
        q_raw_tokens = tokenize_bilingual(query, expand_colloquial=False)
        q_chars = extract_char_ngrams(query)

        bm25 = self._bm25_scores(q_tokens)
        word_cos = self._query_tfidf_cosine(q_tokens, self._word_vocab, self._word_idf, self._word_tfidf)
        char_cos = self._query_tfidf_cosine(q_chars, self._char_vocab, self._char_idf, self._char_tfidf)
        alias_boost = self._alias_boosts(query)

        # Strict domain grounding gate: require real lexical overlap on at least ONE domain-bearing
        # (non-geographic/non-generic) token OR an exact clinical alias hit.
        domain_q_tokens = [tok for tok in q_tokens if tok not in _NON_DOMAIN_CONTEXT_TOKENS]
        domain_word_cos = self._query_tfidf_cosine(domain_q_tokens, self._word_vocab, self._word_idf, self._word_tfidf)
        grounded_mask = (domain_word_cos > 0.0) | (alias_boost > 0.0)

        tfidf_hybrid = 0.70 * word_cos + 0.30 * char_cos
        combined = np.where(grounded_mask, 0.45 * bm25 + 0.35 * tfidf_hybrid + alias_boost, 0.0)

        # Require meaningful grounding (prevent single generic non-medical token matches from polluting results)
        # If no alias matched and word_cos is tiny, keep threshold strict.
        if cancer_site is not None and cancer_site.strip():
            target_site = cancer_site.strip().lower()
            site_mask = self.df["cancer_site"].astype(str).str.lower() == target_site
            combined = np.where(site_mask.to_numpy(), combined, 0.0)

        ranked_idx = np.argsort(-combined)
        results: list[dict[str, Any]] = []
        for idx in ranked_idx:
            sc = float(combined[idx])
            if sc < min_score:
                break
            row = self.df.iloc[int(idx)]
            results.append(
                {
                    "chunk_id": str(row["chunk_id"]),
                    "score": round(sc, 4),
                    "title_en": str(row["title_en"]),
                    "title_ar": str(row["title_ar"]),
                    "text_en": str(row["text_en"]),
                    "text_ar": str(row["text_ar"]),
                    "source_org": str(row["source_org"]),
                    "source_title": str(row["source_title"]),
                    "source_url": str(row["source_url"]),
                    "topic_category": str(row["topic_category"]),
                    "cancer_site": str(row["cancer_site"]),
                    "evidence_type": str(row["evidence_type"]),
                }
            )
            if len(results) >= top_k:
                break
        return results
