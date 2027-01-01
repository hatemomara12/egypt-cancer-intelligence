"""Step 1 of Task 02: Build Master Dimensions (`dim_governorate.parquet` & `dim_data_source.parquet`).

Uses Python + DuckDB to export ZSTD-compressed Parquet tables to `data/processed/`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.etl.normalize_geo import load_governorate_config

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

DIM_GOVERNORATE_PATH = PROCESSED_DIR / "dim_governorate.parquet"
DIM_DATA_SOURCE_PATH = PROCESSED_DIR / "dim_data_source.parquet"

SOURCE_ID_ADMIN = "SRC_ADMIN_GADM41"
SOURCE_ID_ONCOLOGY = "SRC_ONCOLOGY_CENTERS_CURATED"
SOURCE_ID_GLOBOCAN = "SRC_GLOBOCAN_2024_EGYPT"
SOURCE_ID_WORLDPOP = "SRC_WORLDPOP_2025_1KM"
SOURCE_ID_CAPMAS = "SRC_CAPMAS_HEALTH_CAPACITY"
SOURCE_ID_NCR = "SRC_NCR_EGYPT_5GOV"


def write_parquet_zstd_duckdb(df: pd.DataFrame, output_path: Path) -> None:
    """Write a Pandas DataFrame to ZSTD-compressed Parquet via DuckDB."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(database=":memory:")
    try:
        con.register("src_df", df)
        out_str = output_path.as_posix().replace("'", "''")
        con.execute(f"COPY src_df TO '{out_str}' (FORMAT PARQUET, COMPRESSION 'ZSTD')")
    finally:
        con.close()


def build_data_sources_table(ingested_at: str) -> pd.DataFrame:
    """Create `dim_data_source` rows strictly for datasets physically present and ingested in Task 02."""
    sources: list[dict[str, Any]] = []

    admin_files = sorted(
        p
        for p in (RAW_DIR / "admin_boundaries").rglob("*")
        if p.is_file() and p.suffix.lower() in {".geojson", ".json", ".gpkg", ".shp"}
    )
    if admin_files:
        sources.append(
            {
                "source_id": SOURCE_ID_ADMIN,
                "source_name": "GADM v4.1 — Egypt Admin 1 Boundaries (27 Governorates)",
                "geographic_level": "Governorate (Admin 1 — 27 Governorates)",
                "year_or_period": "GADM v4.1 (2022–2024 Release)",
                "file_origin": ", ".join(p.relative_to(PROJECT_ROOT).as_posix() for p in admin_files),
                "known_limitations": (
                    "Geographic EPSG:4326 source reprojected to EPSG:32636 for metric calculations. "
                    "Upgraded from geoBoundaries to resolve New Valley eastern Nile border generalization and Cairo-Qalyubia edge alignment."
                ),
                "ingested_at": ingested_at,
            }
        )

    oncology_file = RAW_DIR / "oncology_centers" / "oncology_centers_egypt.csv"
    if oncology_file.is_file():
        sources.append(
            {
                "source_id": SOURCE_ID_ONCOLOGY,
                "source_name": "Curated Egypt Oncology Centers (OSM Overpass + Wikidata + Google Maps Pins)",
                "geographic_level": "Facility (Point Coordinates)",
                "year_or_period": "2026-12-31 Verified Release 1",
                "file_origin": oncology_file.relative_to(PROJECT_ROOT).as_posix(),
                "known_limitations": (
                    "Curated verified hubs (28 facilities across 20 governorates); has_radiotherapy currently Unknown "
                    "pending direct facility verification. Distance metrics reflect approximate geographic accessibility only."
                ),
                "ingested_at": ingested_at,
            }
        )

    globocan_csvs = sorted(
        p for p in (RAW_DIR / "globocan").glob("*.csv") if p.is_file()
    )
    if globocan_csvs:
        sources.append(
            {
                "source_id": SOURCE_ID_GLOBOCAN,
                "source_name": "IARC Global Cancer Observatory (Cancer Today — GLOBOCAN 2024 v1.0, Egypt)",
                "geographic_level": "National",
                "year_or_period": "2024",
                "file_origin": f"data/raw/globocan/ ({len(globocan_csvs)} CSV tables)",
                "known_limitations": (
                    "National-level statistical estimates for Egypt (not a direct patient census and NEVER "
                    "disaggregated by governorate). Colorectum 95% UI values reported as '-' (NULL). "
                    "MIR is an exploratory descriptive proxy, not direct survival."
                ),
                "ingested_at": ingested_at,
            }
        )

    worldpop_tifs = sorted(
        p for p in (RAW_DIR / "worldpop").rglob("*") if p.is_file() and p.suffix.lower() in {".tif", ".tiff"}
    ) if (RAW_DIR / "worldpop").is_dir() else []
    if worldpop_tifs:
        sources.append(
            {
                "source_id": SOURCE_ID_WORLDPOP,
                "source_name": "WorldPop 2025 Constrained 1km UN-Adjusted Population Count (R2025A — Egypt)",
                "geographic_level": "Gridded (~1km Raster, EPSG:4326 -> Aggregated in EPSG:32636)",
                "year_or_period": "2025",
                "file_origin": ", ".join(p.relative_to(PROJECT_ROOT).as_posix() for p in worldpop_tifs),
                "known_limitations": (
                    "Modeled gridded population estimates (1km constrained UN-adjusted). Combined with curated "
                    "oncology centers in EPSG:32636 to produce straight-line Euclidean accessibility indicators only "
                    "(not road travel time or clinical quality)."
                ),
                "ingested_at": ingested_at,
            }
        )

    capmas_files = sorted(
        p for p in (RAW_DIR / "capmas").rglob("*") if p.is_file() and p.suffix.lower() in {".csv", ".xlsx", ".xls", ".parquet"}
    )
    if capmas_files:
        sources.append(
            {
                "source_id": SOURCE_ID_CAPMAS,
                "source_name": "CAPMAS Health Services Statistics (General Healthcare Capacity)",
                "geographic_level": "Governorate (Admin 1)",
                "year_or_period": "Latest Available",
                "file_origin": ", ".join(p.relative_to(PROJECT_ROOT).as_posix() for p in capmas_files),
                "known_limitations": "General healthcare capacity (hospitals, beds, physicians), NOT oncology-specific.",
                "ingested_at": ingested_at,
            }
        )

    ncr_files = sorted(
        p for p in (RAW_DIR / "national_registry").rglob("*") if p.is_file() and p.suffix.lower() in {".csv", ".xlsx", ".xls", ".parquet"}
    )
    if ncr_files:
        sources.append(
            {
                "source_id": SOURCE_ID_NCR,
                "source_name": "Egypt National Cancer Registry Program (5 Published Governorates)",
                "geographic_level": "5 Governorates Only (Beheira, Damietta, Minya, Sohag, Luxor)",
                "year_or_period": "2022-2024",
                "file_origin": ", ".join(p.relative_to(PROJECT_ROOT).as_posix() for p in ncr_files),
                "known_limitations": (
                    "Covers 5 governorates only; remaining 22 governorates have 'No Published Registry Data' (never 0)."
                ),
                "ingested_at": ingested_at,
            }
        )

    if not sources:
        raise RuntimeError("No ingestible raw datasets found in data/raw/ to build dim_data_source.")

    return pd.DataFrame(sources)


def build_governorate_dimension() -> pd.DataFrame:
    config = load_governorate_config()
    rows = []
    for rec in config["governorates"]:
        rows.append(
            {
                "gov_pcode": rec["gov_pcode"],
                "governorate_en": rec["governorate_en"],
                "governorate_ar": rec["governorate_ar"],
                "region_en": rec["region_en"],
                "ncr_2022_2024_status": rec["ncr_2022_2024_status"],
                "source_id": SOURCE_ID_ADMIN,
            }
        )
    df = pd.DataFrame(rows).sort_values("gov_pcode", kind="mergesort").reset_index(drop=True)
    if len(df) != 27 or df["gov_pcode"].nunique() != 27 or df["governorate_en"].nunique() != 27:
        raise ValueError(f"dim_governorate integrity failure: rows={len(df)}")
    return df


def run() -> dict[str, Any]:
    ingested_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    dim_source_df = build_data_sources_table(ingested_at)
    dim_gov_df = build_governorate_dimension()

    write_parquet_zstd_duckdb(dim_source_df, DIM_DATA_SOURCE_PATH)
    write_parquet_zstd_duckdb(dim_gov_df, DIM_GOVERNORATE_PATH)

    print(f"[Step 1] Wrote {DIM_DATA_SOURCE_PATH.relative_to(PROJECT_ROOT).as_posix()} ({len(dim_source_df)} rows)")
    print(f"[Step 1] Wrote {DIM_GOVERNORATE_PATH.relative_to(PROJECT_ROOT).as_posix()} ({len(dim_gov_df)} rows)")
    return {
        "dim_data_source_rows": len(dim_source_df),
        "dim_governorate_rows": len(dim_gov_df),
    }


if __name__ == "__main__":
    run()
