"""Task 01: Raw Data Audit for Egypt Cancer Intelligence & Spatial Accessibility (Release 1).

Strictly read-only over `data/raw/`. Never fabricates, modifies, or silently skips files.
Generates:
  - reports/data_availability_matrix.xlsx
  - reports/data_dictionary.md
"""

from __future__ import annotations

import json
import os
import re
import sys
import tracemalloc
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import chardet
import geopandas as gpd
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd
import psutil
import pyarrow.parquet as pq
from pypdf import PdfReader
import rasterio

# Resolve project root strictly via relative pathlib.Path (Rule 6: no hardcoded paths)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "reports"
MATRIX_XLSX_PATH = REPORTS_DIR / "data_availability_matrix.xlsx"
DATA_DICTIONARY_MD_PATH = REPORTS_DIR / "data_dictionary.md"

EXPECTED_BUCKETS: list[str] = [
    "globocan",
    "admin_boundaries",
    "worldpop",
    "oncology_centers",
    "capmas",
    "national_registry",
]

BUCKET_METADATA: dict[str, dict[str, Any]] = {
    "globocan": {
        "geographic_level": "National (Egypt)",
        "default_period": "2024 (IARC GLOBOCAN)",
        "required_for_task_02": True,
        "role": "Core Epidemiological (National cancer incidence & mortality estimates)",
        "provenance_note": (
            "National-level statistical estimates only (NOT a direct patient census; "
            "NEVER disaggregate to governorates)."
        ),
    },
    "admin_boundaries": {
        "geographic_level": "Governorate (Admin 1 — 27 Governorates)",
        "default_period": "Latest Official Admin 1",
        "required_for_task_02": True,
        "role": "Core Geospatial (Master governorate polygons for spatial joins & UTM 36N projection)",
        "provenance_note": (
            "Must verify CRS, repair invalid geometries, standardize to 27 governorates, "
            "and reproject to EPSG:32636 before metric distance/area calculations."
        ),
    },
    "worldpop": {
        "geographic_level": "Gridded Population Raster (~100m / 1km)",
        "default_period": "2020 (or latest constrained)",
        "required_for_task_02": False,
        "role": "Spatial Accessibility Modeling (Required for Task 03)",
        "provenance_note": (
            "Inspect metadata only; never load full GeoTIFF raster into RAM. "
            "Use windowed/chunked reading (rasterio.windows) during spatial modeling."
        ),
    },
    "oncology_centers": {
        "geographic_level": "Facility (Point Coordinates)",
        "default_period": "Curated Release 1",
        "required_for_task_02": True,
        "role": "Core Geospatial (Verified oncology treatment centers inside Egypt)",
        "provenance_note": (
            "Only verified real facilities with validated coordinates inside Egypt. "
            "Zero fabricated coordinates permitted."
        ),
    },
    "capmas": {
        "geographic_level": "Governorate (Admin 1 — General Healthcare Capacity)",
        "default_period": "Latest CAPMAS Yearbook",
        "required_for_task_02": False,
        "role": "Optional Health Capacity Context (Skip cleanly if MISSING)",
        "provenance_note": (
            "General healthcare capacity (hospitals, beds, physicians) — NOT oncology-specific "
            "unless explicitly separated in source table."
        ),
    },
    "national_registry": {
        "geographic_level": "5 Governorates Only (Beheira, Damietta, Minya, Sohag, Luxor)",
        "default_period": "2022-2024",
        "required_for_task_02": False,
        "role": "Optional Registry Sub-National Data (Skip cleanly if MISSING)",
        "provenance_note": (
            "Covers 5 governorates only. Never extrapolate to remaining 22 governorates; "
            "label uncovered governorates as 'No Published Registry Data', never 0."
        ),
    },
    "other": {
        "geographic_level": "Unclassified",
        "default_period": "Unknown",
        "required_for_task_02": False,
        "role": "Unclassified Raw File",
        "provenance_note": "Move into one of the 6 canonical source buckets if used in ETL.",
    },
}

MATRIX_COLUMNS: list[str] = [
    "source_bucket",
    "file_name",
    "relative_path",
    "file_format",
    "status",
    "file_size_mb",
    "geographic_level",
    "year_or_period",
    "row_or_feature_count",
    "crs_or_encoding",
    "max_null_pct",
    "usability_status",
    "limitations_and_notes",
]

TABULAR_EXTENSIONS = {".csv", ".xlsx", ".xls", ".parquet", ".json"}
VECTOR_EXTENSIONS = {".geojson", ".shp", ".gpkg"}
RASTER_EXTENSIONS = {".tif", ".tiff"}
PDF_EXTENSIONS = {".pdf"}
SHAPEFILE_SIDECAR_EXTENSIONS = {".dbf", ".shx", ".prj", ".cpg", ".sbn", ".sbx", ".qix", ".fix"}
ARCHIVE_EXTENSIONS = {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"}

BUCKET_KEYWORDS: dict[str, tuple[str, ...]] = {
    "globocan": ("globocan", "iarc", "gco", "cancer_today"),
    "admin_boundaries": ("admin", "boundar", "admbnda", "gadm", "hdx", "governorate_poly", "egy_adm"),
    "worldpop": ("worldpop", "egy_ppp", "ppp_", "population_raster"),
    "oncology_centers": ("oncology", "cancer_center", "oncology_center", "facilities"),
    "capmas": ("capmas", "health_service", "hospital", "beds", "physicians"),
    "national_registry": ("national_registry", "registry", "ncrp", "5gov", "egypt_ncr"),
}


@dataclass
class ColumnProfile:
    name: str
    dtype: str
    null_pct: float | None
    samples: list[str] = field(default_factory=list)


@dataclass
class SheetOrLayerProfile:
    label: str
    row_or_feature_count: int
    column_count: int
    max_null_pct: float | None
    crs: str | None = None
    geometry_types: list[str] = field(default_factory=list)
    bounds: list[float] | None = None
    invalid_geometry_count: int | None = None
    columns: list[ColumnProfile] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class FileAuditRecord:
    source_bucket: str
    file_name: str
    relative_path: str
    file_format: str
    status: str
    file_size_mb: float | None
    geographic_level: str
    year_or_period: str
    row_or_feature_count: int | str | None
    crs_or_encoding: str
    max_null_pct: float | None
    usability_status: str
    limitations_and_notes: str
    # Extended details for data_dictionary.md
    column_count: int | None = None
    sheets_or_layers: list[SheetOrLayerProfile] = field(default_factory=list)
    raster_metadata: dict[str, Any] = field(default_factory=dict)
    pdf_metadata: dict[str, Any] = field(default_factory=dict)
    archive_members: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error_message: str | None = None

    def to_matrix_row(self) -> dict[str, Any]:
        return {
            "source_bucket": self.source_bucket,
            "file_name": self.file_name,
            "relative_path": self.relative_path,
            "file_format": self.file_format,
            "status": self.status,
            "file_size_mb": self.file_size_mb,
            "geographic_level": self.geographic_level,
            "year_or_period": self.year_or_period,
            "row_or_feature_count": self.row_or_feature_count,
            "crs_or_encoding": self.crs_or_encoding,
            "max_null_pct": self.max_null_pct,
            "usability_status": self.usability_status,
            "limitations_and_notes": self.limitations_and_notes,
        }


def get_rss_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)


def classify_bucket(rel_path: Path) -> str:
    """Map a file's path relative to `data/raw/` into one of the 6 expected buckets or `other`."""
    parts = [p.lower() for p in rel_path.parts]
    if parts and parts[0] in EXPECTED_BUCKETS:
        return parts[0]

    full_lower = rel_path.as_posix().lower()
    for bucket, keywords in BUCKET_KEYWORDS.items():
        if any(kw in full_lower for kw in keywords):
            return bucket
    return "other"


def infer_year_or_period(path: Path, bucket: str) -> str:
    text = path.as_posix()
    range_match = re.search(r"(199\d|20[0-3]\d)\s*[-_]\s*(199\d|20[0-3]\d)", text)
    if range_match:
        return f"{range_match.group(1)}-{range_match.group(2)}"
    single_years = re.findall(r"(?<!\d)(199\d|20[0-3]\d)(?!\d)", text)
    if single_years:
        unique_years = sorted(set(single_years))
        return ", ".join(unique_years)
    return BUCKET_METADATA.get(bucket, BUCKET_METADATA["other"])["default_period"]


def format_sample_value(val: Any) -> str:
    text = str(val).replace("\r", " ").replace("\n", " ").strip()
    if len(text) > 60:
        return text[:57] + "..."
    return text


def profile_dataframe(df: pd.DataFrame, label: str = "default") -> SheetOrLayerProfile:
    row_count = int(len(df))
    col_count = int(len(df.columns))
    warnings: list[str] = []
    col_profiles: list[ColumnProfile] = []
    null_pcts: list[float] = []

    unnamed_cols = [str(c) for c in df.columns if str(c).strip().lower().startswith("unnamed:")]
    if unnamed_cols:
        warnings.append(
            f"Contains {len(unnamed_cols)} unnamed column(s) ({', '.join(unnamed_cols[:5])}); "
            "likely multi-row/messy header layout."
        )

    whitespace_cols = [str(c) for c in df.columns if str(c) != str(c).strip()]
    if whitespace_cols:
        warnings.append(f"{len(whitespace_cols)} column header(s) have leading/trailing whitespace.")

    for col in df.columns:
        series = df[col]
        if row_count == 0:
            null_pct = None
            samples: list[str] = []
        else:
            null_pct = round(float(series.isna().mean() * 100.0), 2)
            null_pcts.append(null_pct)
            non_null = series.dropna()
            unique_samples: list[str] = []
            for v in non_null.head(20):
                sv = format_sample_value(v)
                if sv and sv not in unique_samples:
                    unique_samples.append(sv)
                if len(unique_samples) >= 3:
                    break
            samples = unique_samples

        col_profiles.append(
            ColumnProfile(
                name=str(col),
                dtype=str(series.dtype),
                null_pct=null_pct,
                samples=samples,
            )
        )

    max_null = round(max(null_pcts), 2) if null_pcts else None
    if max_null is not None and max_null >= 50.0:
        high_null_cols = [c.name for c in col_profiles if (c.null_pct or 0.0) >= 50.0]
        warnings.append(
            f"High null rate (>=50%) in {len(high_null_cols)} column(s): {', '.join(high_null_cols[:5])}."
        )

    return SheetOrLayerProfile(
        label=label,
        row_or_feature_count=row_count,
        column_count=col_count,
        max_null_pct=max_null,
        columns=col_profiles,
        warnings=warnings,
    )


def detect_csv_encoding(file_path: Path) -> tuple[str, float, list[str]]:
    warnings: list[str] = []
    with file_path.open("rb") as fh:
        sample = fh.read(65536)

    if not sample:
        return "empty_file", 1.0, ["File is 0 bytes (empty)."]

    if sample.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig", 1.0, ["UTF-8 with BOM detected; read with encoding='utf-8-sig'."]

    detected = chardet.detect(sample)
    enc = (detected.get("encoding") or "utf-8").lower()
    conf = float(detected.get("confidence") or 0.0)

    if enc == "ascii":
        return "utf-8", conf, []

    if enc not in {"utf-8", "utf8", "utf-8-sig"}:
        warnings.append(
            f"Non-UTF-8 encoding detected ({enc}, confidence={conf:.2f}); "
            "verify Arabic text decoding explicitly in ETL."
        )
    return enc, conf, warnings


def audit_csv(file_path: Path, record: FileAuditRecord) -> None:
    enc, conf, enc_warnings = detect_csv_encoding(file_path)
    record.warnings.extend(enc_warnings)

    if enc == "empty_file":
        record.crs_or_encoding = "Empty (0 bytes)"
        record.row_or_feature_count = 0
        record.usability_status = "BLOCKED_EMPTY"
        record.limitations_and_notes = "0-byte CSV file; cannot parse headers or rows."
        return

    encodings_to_try = [enc]
    for fallback in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
        if fallback not in encodings_to_try:
            encodings_to_try.append(fallback)

    df = None
    used_encoding = enc
    last_err: Exception | None = None
    for candidate in encodings_to_try:
        try:
            df = pd.read_csv(file_path, encoding=candidate, low_memory=False)
            used_encoding = candidate
            if candidate != enc:
                record.warnings.append(
                    f"Initial detected encoding '{enc}' failed; fell back to '{candidate}'."
                )
            break
        except Exception as exc:
            last_err = exc

    if df is None:
        raise RuntimeError(f"Failed to parse CSV with encodings {encodings_to_try}: {last_err}")

    profile = profile_dataframe(df, label="csv")
    record.sheets_or_layers.append(profile)
    record.warnings.extend(profile.warnings)
    record.row_or_feature_count = profile.row_or_feature_count
    record.column_count = profile.column_count
    record.max_null_pct = profile.max_null_pct
    record.crs_or_encoding = f"{used_encoding} (conf={conf:.2f})"

    if profile.row_or_feature_count == 0:
        record.usability_status = "BLOCKED_EMPTY_TEMPLATE"
        record.warnings.append(
            f"Header-only CSV template ({profile.column_count} columns, 0 data rows); "
            "populate with verified real data before Task 02."
        )
    elif record.warnings:
        record.usability_status = "NEEDS_CLEANING"
    else:
        record.usability_status = "READY"


def audit_excel(file_path: Path, record: FileAuditRecord) -> None:
    ext = file_path.suffix.lower()
    engine = "openpyxl" if ext == ".xlsx" else "xlrd"
    merged_cell_counts: dict[str, int] = {}

    if ext == ".xlsx":
        wb = openpyxl.load_workbook(file_path, read_only=False, data_only=True)
        try:
            for name in wb.sheetnames:
                ws = wb[name]
                merged_count = len(ws.merged_cells.ranges)
                if merged_count > 0:
                    merged_cell_counts[name] = merged_count
        finally:
            wb.close()

    xl = pd.ExcelFile(file_path, engine=engine)
    total_rows = 0
    max_nulls: list[float] = []
    sheet_names = xl.sheet_names

    for sheet in sheet_names:
        df = xl.parse(sheet_name=sheet)
        profile = profile_dataframe(df, label=sheet)
        if sheet in merged_cell_counts:
            profile.warnings.append(
                f"Sheet '{sheet}' has {merged_cell_counts[sheet]} merged cell range(s) — "
                "requires explicit unmerging/header normalization."
            )
        record.sheets_or_layers.append(profile)
        record.warnings.extend([f"[{sheet}] {w}" for w in profile.warnings])
        total_rows += profile.row_or_feature_count
        if profile.max_null_pct is not None:
            max_nulls.append(profile.max_null_pct)

    record.row_or_feature_count = total_rows
    record.column_count = max((p.column_count for p in record.sheets_or_layers), default=0)
    record.max_null_pct = round(max(max_nulls), 2) if max_nulls else None
    record.crs_or_encoding = f"Excel ({engine}, {len(sheet_names)} sheet(s))"

    if total_rows == 0:
        record.usability_status = "BLOCKED_EMPTY"
        record.warnings.append("Workbook contains 0 data rows across all sheets.")
    elif record.warnings:
        record.usability_status = "NEEDS_CLEANING"
    else:
        record.usability_status = "READY"


def audit_parquet(file_path: Path, record: FileAuditRecord) -> None:
    pf = pq.ParquetFile(file_path)
    num_rows = pf.metadata.num_rows
    schema = pf.schema_arrow
    col_names = schema.names

    if num_rows <= 500_000:
        df = pd.read_parquet(file_path)
        profile = profile_dataframe(df, label="parquet")
    else:
        # Memory-safe chunked profiling via PyArrow batches
        null_counts = {c: 0 for c in col_names}
        samples_map: dict[str, list[str]] = {c: [] for c in col_names}
        for batch in pf.iter_batches(batch_size=50_000):
            batch_df = batch.to_pandas()
            for c in col_names:
                s = batch_df[c]
                null_counts[c] += int(s.isna().sum())
                if len(samples_map[c]) < 3:
                    for v in s.dropna().head(10):
                        sv = format_sample_value(v)
                        if sv and sv not in samples_map[c]:
                            samples_map[c].append(sv)
                        if len(samples_map[c]) >= 3:
                            break
        col_profiles = []
        null_pcts = []
        for field_schema in schema:
            c = field_schema.name
            pct = round((null_counts[c] / num_rows) * 100.0, 2) if num_rows > 0 else None
            if pct is not None:
                null_pcts.append(pct)
            col_profiles.append(
                ColumnProfile(name=c, dtype=str(field_schema.type), null_pct=pct, samples=samples_map[c])
            )
        profile = SheetOrLayerProfile(
            label="parquet",
            row_or_feature_count=num_rows,
            column_count=len(col_names),
            max_null_pct=round(max(null_pcts), 2) if null_pcts else None,
            columns=col_profiles,
        )

    record.sheets_or_layers.append(profile)
    record.warnings.extend(profile.warnings)
    record.row_or_feature_count = profile.row_or_feature_count
    record.column_count = profile.column_count
    record.max_null_pct = profile.max_null_pct
    record.crs_or_encoding = f"Parquet (row_groups={pf.num_row_groups})"
    record.usability_status = "BLOCKED_EMPTY" if num_rows == 0 else ("NEEDS_CLEANING" if record.warnings else "READY")


def audit_json(file_path: Path, record: FileAuditRecord) -> None:
    enc, conf, enc_warnings = detect_csv_encoding(file_path)
    record.warnings.extend(enc_warnings)
    with file_path.open("r", encoding="utf-8-sig") as fh:
        payload = json.load(fh)

    if isinstance(payload, dict) and payload.get("type") == "FeatureCollection" and "features" in payload:
        record.warnings.append("JSON file is a GeoJSON FeatureCollection; inspecting as vector layer.")
        audit_vector(file_path, record)
        return

    if isinstance(payload, list):
        df = pd.json_normalize(payload) if payload else pd.DataFrame()
        profile = profile_dataframe(df, label="json_records")
        record.sheets_or_layers.append(profile)
        record.warnings.extend(profile.warnings)
        record.row_or_feature_count = profile.row_or_feature_count
        record.column_count = profile.column_count
        record.max_null_pct = profile.max_null_pct
        record.crs_or_encoding = f"JSON UTF-8 (conf={conf:.2f})"
        record.usability_status = (
            "BLOCKED_EMPTY" if profile.row_or_feature_count == 0 else ("NEEDS_CLEANING" if record.warnings else "READY")
        )
    elif isinstance(payload, dict):
        keys = list(payload.keys())
        record.row_or_feature_count = len(keys)
        record.column_count = len(keys)
        record.crs_or_encoding = f"JSON Object UTF-8 (conf={conf:.2f})"
        record.usability_status = "NEEDS_CLEANING"
        record.warnings.append(f"Nested JSON object with top-level keys: {', '.join(keys[:10])}.")
    else:
        record.row_or_feature_count = 1
        record.crs_or_encoding = f"JSON Scalar UTF-8 (conf={conf:.2f})"
        record.usability_status = "NEEDS_CLEANING"


def audit_vector(file_path: Path, record: FileAuditRecord) -> None:
    ext = file_path.suffix.lower()
    layers: list[str | None] = [None]
    if ext == ".gpkg":
        layers_df = gpd.list_layers(file_path)
        layers = layers_df["name"].tolist() if len(layers_df) > 0 else [None]

    total_features = 0
    max_nulls: list[float] = []
    crs_values: list[str] = []

    for layer in layers:
        gdf = gpd.read_file(file_path, layer=layer) if layer else gpd.read_file(file_path)
        label = layer or file_path.stem
        crs_str = gdf.crs.to_string() if gdf.crs is not None else "MISSING_CRS"
        crs_values.append(crs_str)

        geom_types = sorted(gdf.geometry.geom_type.dropna().unique().tolist()) if len(gdf) > 0 else []
        bounds = [round(float(b), 6) for b in gdf.total_bounds] if len(gdf) > 0 else None
        invalid_count = int((~gdf.geometry.is_valid).sum()) if len(gdf) > 0 else 0

        attr_df = pd.DataFrame(gdf.drop(columns=[gdf.geometry.name], errors="ignore"))
        profile = profile_dataframe(attr_df, label=label)
        profile.row_or_feature_count = int(len(gdf))
        profile.crs = crs_str
        profile.geometry_types = geom_types
        profile.bounds = bounds
        profile.invalid_geometry_count = invalid_count

        if gdf.crs is None:
            profile.warnings.append("Missing CRS definition — must verify source projection before ETL.")
        elif gdf.crs.is_geographic:
            profile.warnings.append(
                f"Geographic CRS ({crs_str}) uses degrees; MUST reproject to EPSG:32636 "
                "before computing metric distances or areas (Rule 4)."
            )
        if invalid_count > 0:
            profile.warnings.append(
                f"{invalid_count} invalid geometry feature(s) detected; repair via make_valid() in Task 02."
            )

        record.sheets_or_layers.append(profile)
        record.warnings.extend([f"[{label}] {w}" for w in profile.warnings])
        total_features += len(gdf)
        if profile.max_null_pct is not None:
            max_nulls.append(profile.max_null_pct)

    unique_crs = sorted(set(crs_values))
    record.row_or_feature_count = total_features
    record.column_count = max((p.column_count for p in record.sheets_or_layers), default=0)
    record.max_null_pct = round(max(max_nulls), 2) if max_nulls else None
    record.crs_or_encoding = ", ".join(unique_crs)

    has_hard_issue = any("Missing CRS" in w or "invalid geometry" in w for w in record.warnings)
    if total_features == 0:
        record.usability_status = "BLOCKED_EMPTY"
    elif has_hard_issue:
        record.usability_status = "NEEDS_CLEANING"
    else:
        record.usability_status = "READY"


def audit_raster_metadata_only(file_path: Path, record: FileAuditRecord) -> None:
    """Strictly inspect GeoTIFF metadata ONLY via rasterio. NEVER reads raster arrays into RAM."""
    with rasterio.open(file_path) as src:
        crs_str = src.crs.to_string() if src.crs is not None else "MISSING_CRS"
        res_x, res_y = src.res
        bounds = [round(float(b), 6) for b in src.bounds]
        meta = {
            "driver": src.driver,
            "crs": crs_str,
            "is_geographic": bool(src.crs.is_geographic) if src.crs is not None else None,
            "width": int(src.width),
            "height": int(src.height),
            "band_count": int(src.count),
            "dtypes": list(src.dtypes),
            "nodata": src.nodata,
            "pixel_resolution": [round(float(res_x), 8), round(float(res_y), 8)],
            "bounds": bounds,
            "compression": str(src.compression) if src.compression else "None",
        }
        record.raster_metadata = meta
        record.crs_or_encoding = crs_str
        record.row_or_feature_count = f"{src.width}x{src.height} px ({src.count} band)"
        record.max_null_pct = None

        if src.crs is None:
            record.warnings.append("Raster has MISSING CRS; cannot perform spatial modeling without CRS.")
            record.usability_status = "NEEDS_CLEANING"
        else:
            if src.crs.is_geographic:
                record.warnings.append(
                    f"Raster CRS is geographic ({crs_str}); use windowed/zonal processing and "
                    "metric reprojection (EPSG:32636) for distance calculations."
                )
            record.usability_status = "READY"


def audit_pdf(file_path: Path, record: FileAuditRecord) -> None:
    reader = PdfReader(str(file_path))
    page_count = len(reader.pages)
    sample_pages = min(page_count, 10)
    total_chars = 0
    pages_with_text = 0

    for idx in range(sample_pages):
        text = (reader.pages[idx].extract_text() or "").strip()
        non_ws_len = len(re.sub(r"\s+", "", text))
        total_chars += non_ws_len
        if non_ws_len >= 30:
            pages_with_text += 1

    if page_count == 0:
        extractability = "Empty PDF (0 pages)"
        usability = "BLOCKED_EMPTY"
    elif pages_with_text >= max(1, sample_pages // 2):
        extractability = "Digitally Extractable Text"
        usability = "NEEDS_EXTRACTION"
    elif total_chars > 0:
        extractability = "Mixed / Sparse Text (Partial OCR Likely Needed)"
        usability = "NEEDS_OCR_OR_EXTRACTION"
    else:
        extractability = "Likely Scanned / Image-Based (OCR Required)"
        usability = "BLOCKED_SCANNED_PDF"

    record.pdf_metadata = {
        "page_count": page_count,
        "sampled_pages": sample_pages,
        "pages_with_text": pages_with_text,
        "extracted_non_ws_chars_sample": total_chars,
        "text_extractability": extractability,
    }
    record.row_or_feature_count = f"{page_count} pages"
    record.crs_or_encoding = extractability
    record.max_null_pct = None
    record.usability_status = usability
    record.warnings.append(
        f"PDF ({page_count} pages): {extractability} "
        f"({pages_with_text}/{sample_pages} sampled pages had >=30 non-whitespace chars)."
    )


def audit_single_file(file_path: Path, raw_dir: Path) -> FileAuditRecord:
    rel_from_raw = file_path.relative_to(raw_dir)
    rel_from_root = file_path.relative_to(PROJECT_ROOT).as_posix()
    bucket = classify_bucket(rel_from_raw)
    bucket_meta = BUCKET_METADATA.get(bucket, BUCKET_METADATA["other"])
    ext = file_path.suffix.lower()
    size_mb = round(file_path.stat().st_size / (1024 * 1024), 4)
    period = infer_year_or_period(rel_from_raw, bucket)

    record = FileAuditRecord(
        source_bucket=bucket,
        file_name=file_path.name,
        relative_path=rel_from_root,
        file_format=ext.lstrip(".").upper() if ext else "UNKNOWN",
        status="AVAILABLE",
        file_size_mb=size_mb,
        geographic_level=bucket_meta["geographic_level"],
        year_or_period=period,
        row_or_feature_count=None,
        crs_or_encoding="N/A",
        max_null_pct=None,
        usability_status="UNKNOWN",
        limitations_and_notes=bucket_meta["provenance_note"],
    )

    try:
        if ext == ".csv":
            audit_csv(file_path, record)
        elif ext in {".xlsx", ".xls"}:
            audit_excel(file_path, record)
        elif ext == ".parquet":
            audit_parquet(file_path, record)
        elif ext == ".json":
            audit_json(file_path, record)
        elif ext in VECTOR_EXTENSIONS:
            audit_vector(file_path, record)
        elif ext in RASTER_EXTENSIONS:
            audit_raster_metadata_only(file_path, record)
        elif ext in PDF_EXTENSIONS:
            audit_pdf(file_path, record)
        elif ext in SHAPEFILE_SIDECAR_EXTENSIONS:
            record.crs_or_encoding = "Shapefile Sidecar"
            record.usability_status = "SUPPORT_FILE"
            record.warnings.append(
                f"Shapefile companion component ({ext}); audited alongside parent .shp."
            )
        elif ext in ARCHIVE_EXTENSIONS:
            record.crs_or_encoding = "Compressed Archive"
            record.usability_status = "NEEDS_EXTRACTION"
            if ext == ".zip":
                with zipfile.ZipFile(file_path, "r") as zf:
                    members = zf.namelist()
                record.archive_members = members[:50]
                record.row_or_feature_count = f"{len(members)} archived files"
                record.warnings.append(
                    f"ZIP archive containing {len(members)} member(s); extract before ETL."
                )
            else:
                record.warnings.append(f"Archive ({ext}); extract manually before ETL.")
        else:
            record.crs_or_encoding = "Unrecognized Format"
            record.usability_status = "UNSUPPORTED_FORMAT"
            record.warnings.append(f"Unrecognized file extension '{ext}'; inspect manually.")
    except Exception as exc:
        # Rule 1: Fail Loud — never silently swallow exceptions
        err_msg = f"{type(exc).__name__}: {exc}"
        record.error_message = err_msg
        record.usability_status = "ERROR_UNREADABLE"
        record.warnings.append(f"AUDIT_ERROR: {err_msg}")
        print(f"[AUDIT ERROR] Failed inspecting {rel_from_root}: {err_msg}", file=sys.stderr)

    notes_parts = [bucket_meta["provenance_note"]]
    if record.warnings:
        notes_parts.append("Audit findings: " + " | ".join(record.warnings))
    record.limitations_and_notes = " ".join(notes_parts)
    return record


def build_missing_bucket_record(bucket: str) -> FileAuditRecord:
    meta = BUCKET_METADATA[bucket]
    blocker_tag = (
        "BLOCKER for Task 02 (Required core input)."
        if meta["required_for_task_02"]
        else "Optional for Task 02 (will be cleanly skipped unless added; required if used downstream)."
    )
    if bucket == "worldpop":
        blocker_tag = "Not required for Task 02 ETL, but BLOCKER for Task 03 (Spatial Accessibility)."

    return FileAuditRecord(
        source_bucket=bucket,
        file_name="MISSING",
        relative_path=f"data/raw/{bucket}/",
        file_format="NONE",
        status="MISSING",
        file_size_mb=0.0,
        geographic_level=meta["geographic_level"],
        year_or_period=meta["default_period"],
        row_or_feature_count=0,
        crs_or_encoding="N/A",
        max_null_pct=None,
        usability_status="MISSING",
        limitations_and_notes=f"No raw files present in data/raw/{bucket}/. {blocker_tag} {meta['provenance_note']}",
        warnings=[f"No files found in data/raw/{bucket}/."],
    )


def write_availability_matrix_excel(
    records: list[FileAuditRecord],
    output_path: Path,
    peak_rss_mb: float,
    audit_ts: str,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    # Palette (Corporate Deep Navy + Teal)
    navy_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    teal_fill = PatternFill(start_color="0D9488", end_color="0D9488", fill_type="solid")
    soft_teal_fill = PatternFill(start_color="CCFBF1", end_color="CCFBF1", fill_type="solid")
    soft_red_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    soft_amber_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    section_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, color="1E293B")
    bold_navy_font = Font(name="Calibri", size=10, bold=True, color="1E3A5F")
    teal_status_font = Font(name="Calibri", size=10, bold=True, color="0F766E")
    red_status_font = Font(name="Calibri", size=10, bold=True, color="991B1B")
    amber_status_font = Font(name="Calibri", size=10, bold=True, color="92400E")

    thin_gray = Side(style="thin", color="CBD5E1")
    teal_medium = Side(style="medium", color="0D9488")
    header_border = Border(left=thin_gray, right=thin_gray, top=thin_gray, bottom=teal_medium)
    cell_border = Border(left=thin_gray, right=thin_gray, top=thin_gray, bottom=thin_gray)

    # Sheet 1: Data_Availability_Matrix (Row 1 = exact header columns for clean parsing & filters)
    ws = wb.active
    ws.title = "Data_Availability_Matrix"
    ws.views.sheetView[0].showGridLines = True

    ws.append(MATRIX_COLUMNS)
    ws.row_dimensions[1].height = 28
    for col_idx in range(1, len(MATRIX_COLUMNS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = navy_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = header_border

    for row_idx, rec in enumerate(records, start=2):
        row_dict = rec.to_matrix_row()
        row_values = [row_dict[col] for col in MATRIX_COLUMNS]
        ws.append(row_values)
        ws.row_dimensions[row_idx].height = 34
        base_fill = zebra_fill if row_idx % 2 == 1 else white_fill

        for col_idx, col_name in enumerate(MATRIX_COLUMNS, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.font = body_font
            cell.fill = base_fill
            cell.border = cell_border
            cell.alignment = Alignment(vertical="center", wrap_text=True)

            if col_name == "source_bucket":
                cell.font = bold_navy_font
            elif col_name in {"file_size_mb", "max_null_pct"}:
                cell.alignment = Alignment(horizontal="right", vertical="center")
                if isinstance(cell.value, (int, float)):
                    cell.number_format = "0.0000" if col_name == "file_size_mb" else "0.00"
            elif col_name == "row_or_feature_count":
                cell.alignment = Alignment(horizontal="right", vertical="center")
                if isinstance(cell.value, int):
                    cell.number_format = "#,##0"
            elif col_name == "status":
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if rec.status == "AVAILABLE":
                    cell.fill = soft_teal_fill
                    cell.font = teal_status_font
                else:
                    cell.fill = soft_red_fill
                    cell.font = red_status_font
            elif col_name == "usability_status":
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if rec.usability_status in {"READY", "SUPPORT_FILE"}:
                    cell.fill = soft_teal_fill
                    cell.font = teal_status_font
                elif rec.usability_status in {"MISSING", "ERROR_UNREADABLE", "BLOCKED_SCANNED_PDF"}:
                    cell.fill = soft_red_fill
                    cell.font = red_status_font
                else:
                    cell.fill = soft_amber_fill
                    cell.font = amber_status_font

    # Freeze header row & apply auto-filter
    ws.freeze_panes = "A2"
    last_col_letter = get_column_letter(len(MATRIX_COLUMNS))
    ws.auto_filter.ref = f"A1:{last_col_letter}{max(2, len(records) + 1)}"

    # Auto-fit column widths with clean caps
    max_width_caps = {
        "source_bucket": 20,
        "file_name": 32,
        "relative_path": 46,
        "file_format": 13,
        "status": 14,
        "file_size_mb": 14,
        "geographic_level": 34,
        "year_or_period": 24,
        "row_or_feature_count": 22,
        "crs_or_encoding": 28,
        "max_null_pct": 14,
        "usability_status": 26,
        "limitations_and_notes": 62,
    }
    for col_idx, col_name in enumerate(MATRIX_COLUMNS, start=1):
        max_len = len(col_name)
        for row_idx in range(2, len(records) + 2):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        col_width = min(max(max_len + 4, 12), max_width_caps.get(col_name, 40))
        ws.column_dimensions[get_column_letter(col_idx)].width = col_width

    # Sheet 2: Executive_Summary (Teal section accents + readiness overview)
    ws_sum = wb.create_sheet(title="Executive_Summary")
    ws_sum["A1"] = "Egypt Cancer Intelligence & Spatial Accessibility (Release 1) — Raw Data Audit Summary"
    ws_sum.merge_cells("A1:E1")
    ws_sum["A1"].fill = navy_fill
    ws_sum["A1"].font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    ws_sum["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws_sum.row_dimensions[1].height = 30

    meta_rows = [
        ("Audit Timestamp (UTC)", audit_ts),
        ("Peak Process Memory (MB)", peak_rss_mb),
        ("Total Physical Raw Files Discovered", sum(1 for r in records if r.status == "AVAILABLE")),
        (
            "Expected Buckets with Files",
            sum(
                1
                for b in EXPECTED_BUCKETS
                if any(r.source_bucket == b and r.status == "AVAILABLE" for r in records)
            ),
        ),
        (
            "Expected Buckets MISSING",
            sum(
                1
                for b in EXPECTED_BUCKETS
                if not any(r.source_bucket == b and r.status == "AVAILABLE" for r in records)
            ),
        ),
    ]
    for idx, (k, v) in enumerate(meta_rows, start=3):
        ws_sum.cell(row=idx, column=1, value=k).font = bold_navy_font
        ws_sum.cell(row=idx, column=2, value=v).font = body_font

    sec_row = 9
    ws_sum.cell(row=sec_row, column=1, value="Source Bucket Readiness Overview")
    ws_sum.merge_cells(start_row=sec_row, start_column=1, end_row=sec_row, end_column=5)
    for c in range(1, 6):
        cell = ws_sum.cell(row=sec_row, column=c)
        cell.fill = teal_fill
        cell.font = section_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
    ws_sum.row_dimensions[sec_row].height = 24

    sum_headers = ["source_bucket", "bucket_status", "file_count", "task_02_required", "readiness_summary"]
    hdr_row = sec_row + 1
    for c_idx, h in enumerate(sum_headers, start=1):
        cell = ws_sum.cell(row=hdr_row, column=c_idx, value=h)
        cell.fill = navy_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = header_border

    for offset, bucket in enumerate(EXPECTED_BUCKETS, start=1):
        r_idx = hdr_row + offset
        b_recs = [r for r in records if r.source_bucket == bucket and r.status == "AVAILABLE"]
        b_status = "AVAILABLE" if b_recs else "MISSING"
        req_flag = "YES (Core)" if BUCKET_METADATA[bucket]["required_for_task_02"] else "NO (Optional / Downstream)"

        if not b_recs:
            summary_text = f"MISSING — No files in data/raw/{bucket}/."
        elif all(r.usability_status == "BLOCKED_EMPTY_TEMPLATE" for r in b_recs):
            summary_text = "BLOCKED — Header-only template (0 rows); populate with verified records."
        elif any(r.usability_status.startswith("ERROR") or r.usability_status.startswith("BLOCKED") for r in b_recs):
            summary_text = "BLOCKED — Contains unreadable or blocked file(s); see Data_Availability_Matrix."
        elif any(r.usability_status != "READY" for r in b_recs):
            summary_text = "NEEDS CLEANING — Files present with CRS/encoding/formatting warnings."
        else:
            summary_text = "READY — Files validated for Task 02 ingestion."

        vals = [bucket, b_status, len(b_recs), req_flag, summary_text]
        for c_idx, val in enumerate(vals, start=1):
            cell = ws_sum.cell(row=r_idx, column=c_idx, value=val)
            cell.font = body_font
            cell.border = cell_border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if c_idx == 1:
                cell.font = bold_navy_font
            elif c_idx == 2:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.fill = soft_teal_fill if b_status == "AVAILABLE" else soft_red_fill
                cell.font = teal_status_font if b_status == "AVAILABLE" else red_status_font
        ws_sum.row_dimensions[r_idx].height = 24

    for c_idx, width in enumerate([22, 16, 14, 26, 66], start=1):
        ws_sum.column_dimensions[get_column_letter(c_idx)].width = width
    ws_sum.freeze_panes = f"A{hdr_row + 1}"

    wb.save(output_path)


def write_data_dictionary_md(
    records: list[FileAuditRecord],
    output_path: Path,
    peak_rss_mb: float,
    audit_ts: str,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        "# Data Dictionary & Raw Data Audit — Egypt Cancer Intelligence (Release 1)",
        "",
        f"- **Audit Timestamp (UTC):** `{audit_ts}`",
        "- **Raw Directory Audited:** `data/raw/` (strictly read-only)",
        f"- **Peak Process Memory Usage:** `{peak_rss_mb:.2f} MB` (Ceiling: `<= 6,144 MB`)",
        f"- **Physical Files Discovered:** `{sum(1 for r in records if r.status == 'AVAILABLE')}`",
        "",
        "## 1. Source Bucket Overview",
        "",
        "| Source Bucket | Bucket Status | Physical Files | Geographic Level | Required for Task 02 | Usability / Notes |",
        "| :--- | :--- | :---: | :--- | :---: | :--- |",
    ]

    for bucket in EXPECTED_BUCKETS:
        b_avail = [r for r in records if r.source_bucket == bucket and r.status == "AVAILABLE"]
        meta = BUCKET_METADATA[bucket]
        req_str = "Yes" if meta["required_for_task_02"] else "No"
        if not b_avail:
            lines.append(
                f"| `{bucket}` | **MISSING** | 0 | {meta['geographic_level']} | {req_str} | "
                f"No raw files in `data/raw/{bucket}/` |"
            )
        else:
            statuses = ", ".join(sorted(set(r.usability_status for r in b_avail)))
            lines.append(
                f"| `{bucket}` | **AVAILABLE** | {len(b_avail)} | {meta['geographic_level']} | {req_str} | "
                f"{statuses} |"
            )

    other_avail = [r for r in records if r.source_bucket == "other" and r.status == "AVAILABLE"]
    if other_avail:
        lines.append(
            f"| `other` | **AVAILABLE** | {len(other_avail)} | Unclassified | No | "
            "Review and move into canonical buckets if needed |"
        )

    lines.extend(["", "## 2. Detailed Bucket & File Schemas", ""])

    buckets_to_render = list(EXPECTED_BUCKETS) + (["other"] if other_avail else [])
    for bucket in buckets_to_render:
        meta = BUCKET_METADATA.get(bucket, BUCKET_METADATA["other"])
        b_records = [r for r in records if r.source_bucket == bucket]
        lines.append(f"### Bucket: `{bucket}`")
        lines.append(f"- **Role:** {meta['role']}")
        lines.append(f"- **Geographic Level:** {meta['geographic_level']}")
        lines.append(f"- **Provenance Rule:** {meta['provenance_note']}")
        lines.append("")

        avail_files = [r for r in b_records if r.status == "AVAILABLE"]
        if not avail_files:
            lines.append(f"> **STATUS: MISSING** — No files currently exist in `data/raw/{bucket}/`.")
            if meta["required_for_task_02"]:
                lines.append(
                    f"> **Task 02 Blocker:** Download and place verified raw files in `data/raw/{bucket}/` "
                    "before running Task 02."
                )
            elif bucket == "worldpop":
                lines.append(
                    "> **Task 03 Blocker:** Download Egypt WorldPop population GeoTIFF into `data/raw/worldpop/` "
                    "before spatial accessibility modeling."
                )
            else:
                lines.append(
                    "> **Task 02 Handling:** Optional bucket — Task 02 will cleanly skip this bucket "
                    "without fabricating placeholder tables."
                )
            lines.append("")
            continue

        for rec in avail_files:
            lines.append(f"#### File: `{rec.relative_path}`")
            lines.append(f"- **Format:** `{rec.file_format}` | **Size:** `{rec.file_size_mb:.4f} MB`")
            lines.append(
                f"- **Status:** `{rec.status}` | **Usability:** `{rec.usability_status}` | "
                f"**Rows / Features:** `{rec.row_or_feature_count}`"
            )
            lines.append(
                f"- **CRS / Encoding:** `{rec.crs_or_encoding}` | "
                f"**Max Null %:** `{rec.max_null_pct if rec.max_null_pct is not None else 'N/A'}`"
            )
            if rec.warnings:
                lines.append("- **Warnings / Findings:**")
                for w in rec.warnings:
                    lines.append(f"  - {w}")

            if rec.raster_metadata:
                rm = rec.raster_metadata
                lines.append("- **Raster Metadata (Metadata-Only Inspection — Zero Array Load):**")
                lines.append(
                    f"  - Dimensions: `{rm['width']} x {rm['height']}` px | Bands: `{rm['band_count']}` | "
                    f"Dtypes: `{rm['dtypes']}`"
                )
                lines.append(
                    f"  - CRS: `{rm['crs']}` | Pixel Resolution: `{rm['pixel_resolution']}` | "
                    f"NoData: `{rm['nodata']}` | Compression: `{rm['compression']}`"
                )
                lines.append(f"  - Bounds: `{rm['bounds']}`")

            if rec.pdf_metadata:
                pm = rec.pdf_metadata
                lines.append("- **PDF Inspection:**")
                lines.append(
                    f"  - Pages: `{pm['page_count']}` | Sampled: `{pm['sampled_pages']}` | "
                    f"Text Extractability: `{pm['text_extractability']}`"
                )

            if rec.archive_members:
                lines.append(f"- **Archive Members (first {len(rec.archive_members)}):** `{', '.join(rec.archive_members[:15])}`")

            for sl in rec.sheets_or_layers:
                lines.append("")
                header_title = f"Sheet / Layer: `{sl.label}`" if len(rec.sheets_or_layers) > 1 or sl.crs else "Schema"
                lines.append(f"**{header_title}** — Rows/Features: `{sl.row_or_feature_count}`, Columns: `{sl.column_count}`")
                if sl.crs is not None:
                    lines.append(
                        f"- **CRS:** `{sl.crs}` | **Geometry Types:** `{sl.geometry_types}` | "
                        f"**Invalid Geometries:** `{sl.invalid_geometry_count}` | **Bounds:** `{sl.bounds}`"
                    )
                if sl.columns:
                    lines.append("")
                    lines.append("| Column Name | Dtype | Null % | Sample Non-Null Values |")
                    lines.append("| :--- | :--- | :---: | :--- |")
                    for col in sl.columns:
                        null_str = f"{col.null_pct:.2f}%" if col.null_pct is not None else "N/A (0 rows)"
                        sample_str = ", ".join(f"`{s.replace('|', '/')}`" for s in col.samples) if col.samples else "—"
                        lines.append(f"| `{col.name.replace('|', '/')}` | `{col.dtype}` | {null_str} | {sample_str} |")
            lines.append("")

    # Section 3: Explicit Task 02 Blockers
    lines.extend(["## 3. Blockers Before Task 02 (ETL & Master Governorate Standardization)", ""])
    blockers = collect_task_02_blockers(records)
    if not blockers:
        lines.append("- None. All required core Task 02 inputs are available and readable.")
    else:
        for b in blockers:
            lines.append(f"- {b}")
    lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")


def collect_task_02_blockers(records: list[FileAuditRecord]) -> list[str]:
    blockers: list[str] = []
    for bucket in EXPECTED_BUCKETS:
        meta = BUCKET_METADATA[bucket]
        b_avail = [r for r in records if r.source_bucket == bucket and r.status == "AVAILABLE"]
        if meta["required_for_task_02"]:
            if not b_avail:
                blockers.append(
                    f"**`{bucket}` is MISSING:** No files found in `data/raw/{bucket}/` ({meta['role']})."
                )
            elif all(r.usability_status in {"BLOCKED_EMPTY_TEMPLATE", "BLOCKED_EMPTY"} for r in b_avail):
                blockers.append(
                    f"**`{bucket}` has 0 data rows:** Only empty/header-only template exists "
                    f"({', '.join(r.relative_path for r in b_avail)}). Populate with verified real data."
                )
            elif any(r.usability_status == "ERROR_UNREADABLE" for r in b_avail):
                bad = [r.relative_path for r in b_avail if r.usability_status == "ERROR_UNREADABLE"]
                blockers.append(f"**`{bucket}` has unreadable file(s):** {', '.join(bad)}.")
        else:
            if bucket == "worldpop" and not b_avail:
                blockers.append(
                    "**`worldpop` is MISSING (Downstream Task 03 Blocker):** "
                    "Not required for Task 02 tabular ETL, but required before Task 03 spatial accessibility."
                )
    return blockers


def run_audit(raw_dir: Path = RAW_DATA_DIR) -> tuple[list[FileAuditRecord], float]:
    """Execute full read-only audit over `data/raw/` and generate Excel + Markdown reports."""
    if not raw_dir.exists():
        raise FileNotFoundError(f"Expected raw data directory does not exist: {raw_dir}")

    tracemalloc.start()
    peak_rss_mb = get_rss_mb()
    audit_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    discovered_files = sorted(p for p in raw_dir.rglob("*") if p.is_file())
    records: list[FileAuditRecord] = []

    for fp in discovered_files:
        rec = audit_single_file(fp, raw_dir)
        records.append(rec)
        peak_rss_mb = max(peak_rss_mb, get_rss_mb())

    present_buckets = {r.source_bucket for r in records}
    for bucket in EXPECTED_BUCKETS:
        if bucket not in present_buckets:
            records.append(build_missing_bucket_record(bucket))

    # Deterministic ordering: expected buckets in canonical order, then 'other', then relative_path
    bucket_rank = {b: i for i, b in enumerate(EXPECTED_BUCKETS)}
    records.sort(key=lambda r: (bucket_rank.get(r.source_bucket, 99), r.relative_path))

    peak_rss_mb = max(peak_rss_mb, get_rss_mb())
    write_availability_matrix_excel(records, MATRIX_XLSX_PATH, peak_rss_mb, audit_ts)
    write_data_dictionary_md(records, DATA_DICTIONARY_MD_PATH, peak_rss_mb, audit_ts)
    peak_rss_mb = max(peak_rss_mb, get_rss_mb())
    tracemalloc.stop()

    return records, peak_rss_mb


def print_terminal_summary(records: list[FileAuditRecord], peak_rss_mb: float) -> None:
    print("=" * 78)
    print("TASK 01 RAW DATA AUDIT SUMMARY — EGYPT CANCER INTELLIGENCE (RELEASE 1)")
    print("=" * 78)

    print("\n1. Source Bucket Status (6 Expected Buckets):")
    for bucket in EXPECTED_BUCKETS:
        b_avail = [r for r in records if r.source_bucket == bucket and r.status == "AVAILABLE"]
        if not b_avail:
            print(f"   - {bucket:<18}: MISSING (0 files in data/raw/{bucket}/)")
        else:
            details = "; ".join(
                f"{r.file_name} [{r.usability_status}, rows={r.row_or_feature_count}]" for r in b_avail
            )
            print(f"   - {bucket:<18}: AVAILABLE ({len(b_avail)} file(s)) -> {details}")

    other_avail = [r for r in records if r.source_bucket == "other" and r.status == "AVAILABLE"]
    if other_avail:
        print(f"   - {'other':<18}: {len(other_avail)} unclassified file(s)")

    print("\n2. Detected CRS, Encoding, and Formatting Issues:")
    issue_lines: list[str] = []
    for r in records:
        if r.status == "AVAILABLE" and r.warnings:
            for w in r.warnings:
                issue_lines.append(f"   - [{r.source_bucket}] {r.file_name}: {w}")
    if issue_lines:
        for line in issue_lines:
            print(line)
    else:
        print("   - None detected across currently available files.")

    print("\n3. Blockers Before Task 02 (ETL & Master Governorate Standardization):")
    blockers = collect_task_02_blockers(records)
    if blockers:
        for b in blockers:
            print(f"   - {b.replace('**', '')}")
    else:
        print("   - None. Ready for Task 02.")

    print("\n4. Deliverables & Resource Telemetry:")
    print(f"   - Excel Matrix     : {MATRIX_XLSX_PATH.relative_to(PROJECT_ROOT).as_posix()}")
    print(f"   - Data Dictionary  : {DATA_DICTIONARY_MD_PATH.relative_to(PROJECT_ROOT).as_posix()}")
    print(f"   - Peak RAM Usage   : {peak_rss_mb:.2f} MB (Ceiling <= 6,144 MB)")
    print("=" * 78)


def main() -> int:
    records, peak_rss_mb = run_audit()
    print_terminal_summary(records, peak_rss_mb)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
