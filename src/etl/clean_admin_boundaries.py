"""Step 2 of Task 02: Standardize Egypt Admin 1 (27 Governorates) Boundaries.

Reads strictly read-only from `data/raw/admin_boundaries/`, repairs invalid geometries via
`make_valid()`, standardizes governorates via `normalize_geo.py`, verifies exact 27-to-27 match
with `dim_governorate.parquet`, computes metric area in `EPSG:32636` (Rule 4), and exports:
  - data/processed/egypt_governorates_wgs84.gpkg (EPSG:4326)
  - data/processed/egypt_governorates_utm36n.gpkg (EPSG:32636)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely import make_valid

from src.etl.build_dimensions import DIM_GOVERNORATE_PATH, SOURCE_ID_ADMIN
from src.etl.normalize_geo import map_governorate_to_pcode

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_ADMIN_DIR = PROJECT_ROOT / "data" / "raw" / "admin_boundaries"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

OUT_WGS84_GPKG = PROCESSED_DIR / "egypt_governorates_wgs84.gpkg"
OUT_UTM36N_GPKG = PROCESSED_DIR / "egypt_governorates_utm36n.gpkg"

VECTOR_EXTS = {".geojson", ".json", ".gpkg", ".shp"}
NAME_CANDIDATE_COLS = ("NAME_1", "shapeName", "ADM1_EN", "adm1_en", "ADM1_AR", "adm1_ar", "name_en", "governorate_en")


def _find_admin1_source() -> Path:
    if not RAW_ADMIN_DIR.is_dir():
        raise FileNotFoundError(f"Missing required directory: {RAW_ADMIN_DIR}")
    candidates = sorted(p for p in RAW_ADMIN_DIR.rglob("*") if p.is_file() and p.suffix.lower() in VECTOR_EXTS)
    if not candidates:
        raise FileNotFoundError(
            f"FAIL LOUD: No vector boundary files ({sorted(VECTOR_EXTS)}) found in {RAW_ADMIN_DIR}"
        )
    # Prefer GADM v4.1 Egypt Level-1 if present, else explicit Admin 1 files
    gadm = [p for p in candidates if "gadm41_egy_1" in p.name.lower()]
    if gadm:
        return gadm[0]
    adm1 = [p for p in candidates if "adm1" in p.name.lower() or "admin1" in p.name.lower()]
    return adm1[0] if adm1 else candidates[0]


def run() -> dict[str, Any]:
    src_path = _find_admin1_source()
    gdf = gpd.read_file(src_path)

    if gdf.crs is None:
        raise ValueError(f"FAIL LOUD: Admin boundaries file has missing CRS: {src_path}")
    orig_crs = gdf.crs.to_string()
    print(f"[Step 2] Loaded {src_path.relative_to(PROJECT_ROOT).as_posix()} | CRS={orig_crs} | features={len(gdf)}")

    # Check and repair invalid geometries via shapely.make_valid()
    invalid_mask = ~gdf.geometry.is_valid
    repaired_count = int(invalid_mask.sum())
    if repaired_count > 0:
        gdf.loc[invalid_mask, "geometry"] = gdf.loc[invalid_mask, "geometry"].apply(make_valid)
        remaining_invalid = int((~gdf.geometry.is_valid).sum())
        if remaining_invalid > 0:
            raise RuntimeError(f"FAIL LOUD: {remaining_invalid} geometries remain invalid after make_valid().")
    print(f"[Step 2] Geometry validity check complete | repaired={repaired_count} | invalid_remaining=0")

    # Locate raw governorate name column and map via normalize_geo.py
    name_col = next((c for c in NAME_CANDIDATE_COLS if c in gdf.columns), None)
    if name_col is None:
        raise KeyError(
            f"FAIL LOUD: Could not identify governorate name column in {list(gdf.columns)}."
        )

    gdf["raw_admin_name"] = gdf[name_col].astype(str)
    gdf["gov_pcode"] = gdf["raw_admin_name"].apply(map_governorate_to_pcode)

    # Cross-verify against ISO_1 (GADM) or shapeISO (geoBoundaries) where populated
    iso_col = "ISO_1" if "ISO_1" in gdf.columns else ("shapeISO" if "shapeISO" in gdf.columns else None)
    if iso_col is not None:
        valid_iso = gdf[iso_col].astype(str).str.strip()
        iso_check_mask = valid_iso.str.startswith("EG-")
        iso_mismatch = gdf.loc[iso_check_mask & (valid_iso != gdf["gov_pcode"])]
        if len(iso_mismatch) > 0:
            raise ValueError(
                f"FAIL LOUD: {iso_col} disagrees with mapped gov_pcode on {len(iso_mismatch)} rows: "
                f"{iso_mismatch[['raw_admin_name', iso_col, 'gov_pcode']].to_dict('records')}"
            )

    # Verify exact 27-to-27 match against dim_governorate.parquet
    if not DIM_GOVERNORATE_PATH.is_file():
        raise FileNotFoundError(f"Missing dim_governorate.parquet; run Step 1 first: {DIM_GOVERNORATE_PATH}")
    dim_gov = pd.read_parquet(DIM_GOVERNORATE_PATH)
    expected_pcodes = set(dim_gov["gov_pcode"].tolist())
    actual_pcodes = set(gdf["gov_pcode"].tolist())

    if len(gdf) != 27 or actual_pcodes != expected_pcodes:
        missing = sorted(expected_pcodes - actual_pcodes)
        extra = sorted(actual_pcodes - expected_pcodes)
        raise ValueError(
            f"FAIL LOUD: Admin 1 boundary mismatch vs dim_governorate (rows={len(gdf)}). "
            f"Missing={missing}, Extra={extra}"
        )

    # Project to WGS84 (EPSG:4326) and UTM Zone 36N (EPSG:32636)
    gdf_wgs84 = gdf[["gov_pcode", "raw_admin_name", "geometry"]].to_crs("EPSG:4326")
    gdf_wgs84 = gdf_wgs84.merge(
        dim_gov[["gov_pcode", "governorate_en", "governorate_ar", "region_en"]],
        on="gov_pcode",
        how="inner",
        validate="one_to_one",
    )
    gdf_wgs84["source_id"] = SOURCE_ID_ADMIN

    # Compute metric area strictly in EPSG:32636 (Rule 4: NEVER in EPSG:4326 degrees)
    gdf_utm = gdf_wgs84.to_crs("EPSG:32636")
    gdf_utm["area_km2"] = (gdf_utm.geometry.area / 1_000_000.0).round(2)
    gdf_wgs84["area_km2"] = gdf_utm["area_km2"].values

    ordered_cols = [
        "gov_pcode",
        "governorate_en",
        "governorate_ar",
        "region_en",
        "raw_admin_name",
        "area_km2",
        "source_id",
        "geometry",
    ]
    gdf_wgs84 = gdf_wgs84[ordered_cols].sort_values("gov_pcode", kind="mergesort").reset_index(drop=True)
    gdf_utm = gdf_utm[ordered_cols].sort_values("gov_pcode", kind="mergesort").reset_index(drop=True)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    gdf_wgs84.to_file(OUT_WGS84_GPKG, driver="GPKG", layer="egypt_governorates_wgs84")
    gdf_utm.to_file(OUT_UTM36N_GPKG, driver="GPKG", layer="egypt_governorates_utm36n")

    print(
        f"[Step 2] Exported {OUT_WGS84_GPKG.relative_to(PROJECT_ROOT).as_posix()} (EPSG:4326, {len(gdf_wgs84)} features) "
        f"& {OUT_UTM36N_GPKG.relative_to(PROJECT_ROOT).as_posix()} (EPSG:32636, {len(gdf_utm)} features)"
    )
    return {
        "original_crs": orig_crs,
        "feature_count": len(gdf_wgs84),
        "repaired_geometries": repaired_count,
        "total_area_km2": round(float(gdf_utm["area_km2"].sum()), 2),
    }


if __name__ == "__main__":
    run()
