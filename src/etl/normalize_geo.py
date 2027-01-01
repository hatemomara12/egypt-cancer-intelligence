"""Reusable Arabic & English Egyptian governorate normalization utility.

Maps raw Arabic or English governorate strings to canonical `gov_pcode` values defined in
`configs/governorate_mapping.json`. Raises an explicit ValueError on any unmapped value
(Rule 1: Fail Loud, zero silent drops).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MAPPING_CONFIG_PATH = PROJECT_ROOT / "configs" / "governorate_mapping.json"

ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def normalize_text_key(raw: str) -> str:
    """Normalize Arabic/English governorate names into a canonical lookup key."""
    if raw is None:
        raise ValueError("Governorate string cannot be None.")
    text = str(raw).strip()
    if not text:
        raise ValueError("Governorate string cannot be empty.")

    # Arabic character unification (أ/إ/آ -> ا, ة -> ه, ى -> ي) + strip diacritics/tatweel
    text = ARABIC_DIACRITICS_RE.sub("", text)
    text = re.sub(r"[أإآٱ]", "ا", text)
    text = text.replace("ة", "ه").replace("ى", "ي")

    # Strip Arabic administrative prefix 'محافظه'
    text = re.sub(r"^محافظه\s+", "", text)

    # English lowercasing, strip administrative suffixes & punctuation/hyphens/backticks
    text = text.lower()
    text = re.sub(r"\b(governorate|governate|gov\.?)\b", " ", text)
    text = re.sub(r"[-_/.,'’`]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    # Strip leading English articles 'al ' / 'el ' / 'ad ' / 'ash ' / 'as '
    text = re.sub(r"^(al|el|ad|ash|as)\s+", "", text).strip()
    return text


@lru_cache(maxsize=4)
def load_governorate_config(config_path: Path = MAPPING_CONFIG_PATH) -> dict[str, Any]:
    if not config_path.is_file():
        raise FileNotFoundError(f"Master governorate mapping config not found: {config_path}")
    data = json.loads(config_path.read_text(encoding="utf-8"))
    govs = data.get("governorates", [])
    if len(govs) != 27:
        raise ValueError(f"Expected exactly 27 Egyptian governorates in config, found {len(govs)}.")
    return data


@lru_cache(maxsize=4)
def _build_lookup_index(config_path: Path = MAPPING_CONFIG_PATH) -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    data = load_governorate_config(config_path)
    alias_to_pcode: dict[str, str] = {}
    pcode_to_record: dict[str, dict[str, Any]] = {}

    for rec in data["governorates"]:
        pcode = str(rec["gov_pcode"]).strip()
        if pcode in pcode_to_record:
            raise ValueError(f"Duplicate gov_pcode in config: {pcode}")
        pcode_to_record[pcode] = rec

        candidates = [
            pcode,
            rec["governorate_en"],
            rec["governorate_ar"],
            *rec.get("aliases", []),
        ]
        for cand in candidates:
            key = normalize_text_key(cand)
            if key in alias_to_pcode and alias_to_pcode[key] != pcode:
                raise ValueError(
                    f"Ambiguous alias '{cand}' (normalized '{key}') maps to both "
                    f"{alias_to_pcode[key]} and {pcode}."
                )
            alias_to_pcode[key] = pcode
    return alias_to_pcode, pcode_to_record


def map_governorate_to_pcode(raw_name: str, config_path: Path = MAPPING_CONFIG_PATH) -> str:
    """Map any raw Arabic or English governorate string (or gov_pcode) to canonical `gov_pcode`.

    Raises ValueError on any unmapped value (no silent drops).
    """
    alias_to_pcode, _ = _build_lookup_index(config_path)
    norm_key = normalize_text_key(raw_name)
    if norm_key not in alias_to_pcode:
        raise ValueError(
            f"Unmapped governorate value: raw='{raw_name}' (normalized='{norm_key}'). "
            "Add an explicit verified alias to configs/governorate_mapping.json."
        )
    return alias_to_pcode[norm_key]


def get_governorate_record(gov_pcode: str, config_path: Path = MAPPING_CONFIG_PATH) -> dict[str, Any]:
    _, pcode_to_record = _build_lookup_index(config_path)
    if gov_pcode not in pcode_to_record:
        raise ValueError(f"Unknown gov_pcode: '{gov_pcode}'")
    return pcode_to_record[gov_pcode]
