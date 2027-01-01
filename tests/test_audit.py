"""Automated verification tests for Task 01: Project Scaffolding & Raw Data Audit."""

from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.audit.audit_raw_data import (  # noqa: E402
    DATA_DICTIONARY_MD_PATH,
    EXPECTED_BUCKETS,
    MATRIX_COLUMNS,
    MATRIX_XLSX_PATH,
    RAW_DATA_DIR,
    run_audit,
)

REQUIRED_DIRECTORIES = [
    "data/raw",
    "data/raw/globocan",
    "data/raw/admin_boundaries",
    "data/raw/worldpop",
    "data/raw/oncology_centers",
    "data/raw/capmas",
    "data/raw/national_registry",
    "data/processed",
    "data/mart",
    "src/audit",
    "src/etl",
    "src/analytics",
    "src/gis",
    "app",
    "configs",
    "reports",
    "tests",
]

REQUIRED_TEMPLATE_COLUMNS = [
    "facility_id",
    "name_ar",
    "name_en",
    "affiliation",
    "patient_scope",
    "governorate_ar",
    "governorate_en",
    "city_or_district",
    "latitude",
    "longitude",
    "coord_precision",
    "has_radiotherapy",
    "operational_status",
    "source_url",
    "verified_date",
    "notes",
]


def _snapshot_raw_dir() -> dict[str, tuple[int, int]]:
    """Capture exact relative path -> (size_bytes, mtime_ns) for every file in data/raw/."""
    return {
        p.relative_to(PROJECT_ROOT).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
        for p in sorted(RAW_DATA_DIR.rglob("*"))
        if p.is_file()
    }


def test_required_folder_structure_exists() -> None:
    missing_dirs = [d for d in REQUIRED_DIRECTORIES if not (PROJECT_ROOT / d).is_dir()]
    assert not missing_dirs, f"Missing required directories: {missing_dirs}"
    assert (PROJECT_ROOT / "AGENT_RULES.md").is_file(), "AGENT_RULES.md missing from project root"
    assert (PROJECT_ROOT / ".gitignore").is_file(), ".gitignore missing from project root"
    assert (PROJECT_ROOT / "requirements.txt").is_file(), "requirements.txt missing from project root"


def test_audit_deliverables_exist_and_non_empty() -> None:
    assert MATRIX_XLSX_PATH.is_file(), f"Missing {MATRIX_XLSX_PATH}"
    assert MATRIX_XLSX_PATH.stat().st_size > 0, "data_availability_matrix.xlsx is empty"
    assert DATA_DICTIONARY_MD_PATH.is_file(), f"Missing {DATA_DICTIONARY_MD_PATH}"
    assert DATA_DICTIONARY_MD_PATH.stat().st_size > 0, "data_dictionary.md is empty"

    md_text = DATA_DICTIONARY_MD_PATH.read_text(encoding="utf-8")
    for bucket in EXPECTED_BUCKETS:
        assert f"`{bucket}`" in md_text, f"Bucket '{bucket}' missing from data_dictionary.md"


def test_excel_matrix_schema_and_corporate_formatting() -> None:
    wb = openpyxl.load_workbook(MATRIX_XLSX_PATH)
    try:
        assert "Data_Availability_Matrix" in wb.sheetnames
        ws = wb["Data_Availability_Matrix"]
        header_values = [ws.cell(row=1, column=i).value for i in range(1, len(MATRIX_COLUMNS) + 1)]
        assert header_values == MATRIX_COLUMNS, f"Unexpected header columns: {header_values}"

        # Corporate Deep Navy (#1E3A5F) header with bold white text
        first_hdr = ws.cell(row=1, column=1)
        assert first_hdr.fill.start_color.rgb.endswith("1E3A5F"), (
            f"Expected Deep Navy #1E3A5F header fill, got {first_hdr.fill.start_color.rgb}"
        )
        assert first_hdr.font.bold is True
        assert first_hdr.font.color.rgb.endswith("FFFFFF")
        assert ws.freeze_panes == "A2", f"Expected frozen header pane A2, got {ws.freeze_panes}"
        assert ws.auto_filter.ref is not None, "Expected auto-filter on Data_Availability_Matrix"
    finally:
        wb.close()


def test_every_physical_raw_file_accounted_for_in_matrix() -> None:
    physical_files = {
        p.relative_to(PROJECT_ROOT).as_posix()
        for p in RAW_DATA_DIR.rglob("*")
        if p.is_file()
    }
    df = pd.read_excel(MATRIX_XLSX_PATH, sheet_name="Data_Availability_Matrix")
    matrix_available_paths = set(
        df.loc[df["status"] == "AVAILABLE", "relative_path"].astype(str).tolist()
    )
    missing_from_matrix = physical_files - matrix_available_paths
    ghost_entries = matrix_available_paths - physical_files

    assert not missing_from_matrix, f"Physical files silently skipped from matrix: {missing_from_matrix}"
    assert not ghost_entries, f"Matrix lists non-existent AVAILABLE files: {ghost_entries}"


def test_all_six_expected_buckets_appear_in_matrix() -> None:
    df = pd.read_excel(MATRIX_XLSX_PATH, sheet_name="Data_Availability_Matrix")
    buckets_in_matrix = set(df["source_bucket"].astype(str).tolist())
    missing_buckets = set(EXPECTED_BUCKETS) - buckets_in_matrix
    assert not missing_buckets, f"Expected source buckets missing from matrix: {missing_buckets}"

    invalid_statuses = set(df["status"].astype(str).tolist()) - {"AVAILABLE", "MISSING"}
    assert not invalid_statuses, f"Unexpected status values in matrix: {invalid_statuses}"

    for bucket in EXPECTED_BUCKETS:
        bucket_rows = df.loc[df["source_bucket"] == bucket]
        assert len(bucket_rows) >= 1
        statuses = set(bucket_rows["status"].astype(str).tolist())
        assert statuses in ({"AVAILABLE"}, {"MISSING"}), (
            f"Bucket '{bucket}' has inconsistent statuses: {statuses}"
        )


def test_no_synthetic_or_fabricated_files_created_in_raw_dir() -> None:
    # 1. Running audit must be strictly read-only on data/raw/
    before = _snapshot_raw_dir()
    run_audit(RAW_DATA_DIR)
    after = _snapshot_raw_dir()
    assert before == after, f"Audit modified data/raw/! Before={before}, After={after}"

    # 2. Verify oncology_centers_egypt.csv template matches exact expected schema
    template_path = RAW_DATA_DIR / "oncology_centers" / "oncology_centers_egypt.csv"
    if template_path.is_file():
        df_template = pd.read_csv(template_path, encoding="utf-8")
        assert list(df_template.columns) == REQUIRED_TEMPLATE_COLUMNS, (
            f"Template columns mismatch: {list(df_template.columns)}"
        )

    # 3. Verify no obvious dummy/synthetic files exist in data/raw/
    forbidden_patterns = ("dummy", "fake", "synthetic", "mock", "sample_generated")
    for rel_path in after:
        lower = rel_path.lower()
        assert not any(pat in lower for pat in forbidden_patterns), (
            f"Potential synthetic/fabricated file found in data/raw/: {rel_path}"
        )
