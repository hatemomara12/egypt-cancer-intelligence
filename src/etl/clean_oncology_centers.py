"""Step 3 of Task 02: Clean & Spatially Validate Egypt Oncology Centers.

Runs all 5 spatial and schema validation checks on `data/raw/oncology_centers/oncology_centers_egypt.csv`:
  1. Egypt Bounding Box Check (22.0 <= lat <= 31.7, 24.7 <= lon <= 36.9)
  2. Within-Egypt Polygon Check (against `egypt_governorates_wgs84.gpkg`)
  3. Governorate Point-in-Polygon Match (Lat/Lon Swap Detector + <= 2.0 km border-generalization tolerance)
  4. Near-Duplicate Proximity Check (< 50 m in EPSG:32636)
  5. Schema, Categorical Domain & Null Integrity Check

Writes:
  - reports/oncology_centers_validation.md
  - reports/oncology_centers_issues.csv (if any warnings or errors exist)
  - data/processed/oncology_centers.parquet (ZSTD via DuckDB)

Fails Loud on any hard error in Checks 1, 2, 3 (> 2.0 km), or 5.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from src.etl.build_dimensions import DIM_GOVERNORATE_PATH, SOURCE_ID_ONCOLOGY, write_parquet_zstd_duckdb
from src.etl.clean_admin_boundaries import OUT_UTM36N_GPKG, OUT_WGS84_GPKG
from src.etl.normalize_geo import map_governorate_to_pcode

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_ONCOLOGY_CSV = PROJECT_ROOT / "data" / "raw" / "oncology_centers" / "oncology_centers_egypt.csv"
OUT_ONCOLOGY_PARQUET = PROJECT_ROOT / "data" / "processed" / "oncology_centers.parquet"
VALIDATION_MD_PATH = PROJECT_ROOT / "reports" / "oncology_centers_validation.md"
ISSUES_CSV_PATH = PROJECT_ROOT / "reports" / "oncology_centers_issues.csv"

REQUIRED_COLUMNS = [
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

CRITICAL_NON_NULL_COLS = [
    "facility_id",
    "name_ar",
    "patient_scope",
    "gov_pcode",
    "latitude",
    "longitude",
    "operational_status",
]

ALLOWED_CATEGORIES: dict[str, set[str]] = {
    "affiliation": {"MOHP_SMC", "University", "NGO", "MOHP_GOTHI", "Military_Police", "UHI", "Private"},
    "patient_scope": {"All", "Adults", "Pediatric", "Women_Breast"},
    "coord_precision": {"Exact_Building", "Campus_Gate", "Approx_City"},
    "has_radiotherapy": {"Yes", "No", "Unknown"},
    "operational_status": {"Active", "Under_Construction", "Inactive"},
}

EGYPT_LAT_MIN, EGYPT_LAT_MAX = 22.0, 31.7
EGYPT_LON_MIN, EGYPT_LON_MAX = 24.7, 36.9
BORDER_TOLERANCE_M = 2000.0  # Approved <= 2.0 km border-generalization tolerance (e.g. GADM v4.1 New Thebes / Luxor–Qena border)
NEAR_DUP_THRESHOLD_M = 50.0


def _write_validation_outputs(
    df: pd.DataFrame,
    issues: list[dict[str, Any]],
    check_summary: dict[str, Any],
    min_pair_info: tuple[float, str, str] | None,
) -> None:
    VALIDATION_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    hard_errors = [x for x in issues if x["severity"] == "HARD_ERROR"]
    warnings = [x for x in issues if x["severity"] == "WARNING"]

    if issues:
        pd.DataFrame(issues).to_csv(ISSUES_CSV_PATH, index=False, encoding="utf-8")
    elif ISSUES_CSV_PATH.exists():
        ISSUES_CSV_PATH.unlink()

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    status_banner = "FAILED (HARD ERRORS DETECTED)" if hard_errors else (
        "PASSED WITH WARNINGS" if warnings else "PASSED CLEAN"
    )
    lines = [
        "# Oncology Centers Spatial & Schema Validation Report",
        "",
        f"- **Validation Timestamp (UTC):** `{ts}`",
        f"- **Source CSV:** `{RAW_ONCOLOGY_CSV.relative_to(PROJECT_ROOT).as_posix()}`",
        f"- **Total Facilities Evaluated:** `{len(df)}`",
        f"- **Overall Result:** **{status_banner}** (`{len(hard_errors)}` hard errors, `{len(warnings)}` warnings)",
        f"- **Approved Border-Generalization Tolerance (Check 3):** `<= {BORDER_TOLERANCE_M:.0f} m` (`{BORDER_TOLERANCE_M / 1000.0:.1f} km` in `EPSG:32636`)",
        "",
        "## 1. Five-Check Summary",
        "",
        "| Check | Rule | Hard Errors | Warnings | Status |",
        "| :--- | :--- | :---: | :---: | :--- |",
    ]
    for chk_name, meta in check_summary.items():
        lines.append(
            f"| {chk_name} | {meta['rule']} | {meta['hard_errors']} | {meta['warnings']} | **{meta['status']}** |"
        )

    if min_pair_info is not None:
        dist_m, fid_a, fid_b = min_pair_info
        lines.extend(
            [
                "",
                f"- **Minimum Pairwise Distance (`EPSG:32636`):** `{dist_m:.1f} m` between `{fid_a}` and `{fid_b}` "
                f"(Near-duplicate threshold: `< {NEAR_DUP_THRESHOLD_M:.0f} m`).",
            ]
        )

    lines.extend(["", "## 2. Logged Issues & Warnings", ""])
    if not issues:
        lines.append("- None. All 5 validation checks passed with zero errors and zero warnings.")
    else:
        lines.append("| Severity | Check | Facility ID | Facility Name (EN) | Detail |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for iss in issues:
            lines.append(
                f"| **{iss['severity']}** | {iss['check']} | `{iss['facility_id']}` | "
                f"{iss['name_en']} | {iss['detail']} |"
            )

    lines.extend(
        [
            "",
            "## 3. Facility Coverage by Governorate",
            "",
            f"- **Governorates with >= 1 Verified Facility:** `{df['gov_pcode'].nunique()}` / `27`",
            "",
        ]
    )
    VALIDATION_MD_PATH.write_text("\n".join(lines), encoding="utf-8")


def run() -> dict[str, Any]:
    if not RAW_ONCOLOGY_CSV.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing core input file: {RAW_ONCOLOGY_CSV}")
    if not OUT_WGS84_GPKG.is_file() or not OUT_UTM36N_GPKG.is_file():
        raise FileNotFoundError("FAIL LOUD: Standardized Admin 1 GeoPackages missing; run Step 2 first.")

    df = pd.read_csv(RAW_ONCOLOGY_CSV, encoding="utf-8")
    if len(df) == 0:
        raise ValueError(f"FAIL LOUD: {RAW_ONCOLOGY_CSV} has 0 data rows.")

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise KeyError(f"FAIL LOUD: Missing required columns in oncology_centers_egypt.csv: {missing_cols}")

    # Clean whitespace on string columns
    for col in df.columns:
        if df[col].dtype == object or str(df[col].dtype) == "string":
            df[col] = df[col].apply(lambda v: v.strip() if isinstance(v, str) else v)

    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")

    issues: list[dict[str, Any]] = []

    def add_issue(severity: str, check: str, fid: Any, name_en: Any, detail: str) -> None:
        issues.append(
            {
                "severity": severity,
                "check": check,
                "facility_id": str(fid),
                "name_en": str(name_en),
                "detail": detail,
            }
        )

    # Map governorate_ar & governorate_en via normalize_geo.py and verify agreement
    gov_pcodes: list[str | None] = []
    for _, row in df.iterrows():
        fid = row["facility_id"]
        name_en = row["name_en"]
        pcode_ar = None
        pcode_en = None
        try:
            pcode_ar = map_governorate_to_pcode(row["governorate_ar"])
        except Exception as exc:
            add_issue("HARD_ERROR", "Check 5 (Schema/Geo)", fid, name_en, f"governorate_ar unmapped: {exc}")
        try:
            pcode_en = map_governorate_to_pcode(row["governorate_en"])
        except Exception as exc:
            add_issue("HARD_ERROR", "Check 5 (Schema/Geo)", fid, name_en, f"governorate_en unmapped: {exc}")

        if pcode_ar and pcode_en and pcode_ar != pcode_en:
            add_issue(
                "HARD_ERROR",
                "Check 5 (Schema/Geo)",
                fid,
                name_en,
                f"governorate_ar ({pcode_ar}) != governorate_en ({pcode_en})",
            )
            gov_pcodes.append(None)
        else:
            gov_pcodes.append(pcode_en or pcode_ar)

    df["gov_pcode"] = gov_pcodes

    # Check 5: Schema, uniqueness, categorical domains, and non-null critical fields
    chk5_err_before = len([x for x in issues if x["severity"] == "HARD_ERROR"])
    dup_ids = df.loc[df["facility_id"].duplicated(keep=False), "facility_id"].unique().tolist()
    for d_id in dup_ids:
        add_issue("HARD_ERROR", "Check 5 (Schema/Null)", d_id, "DUPLICATE", f"Duplicate facility_id: {d_id}")

    for col in CRITICAL_NON_NULL_COLS:
        null_rows = df.loc[df[col].isna() | (df[col].astype(str).str.strip() == "")]
        for _, r in null_rows.iterrows():
            add_issue("HARD_ERROR", "Check 5 (Schema/Null)", r["facility_id"], r["name_en"], f"Null/empty critical column '{col}'")

    for col, allowed in ALLOWED_CATEGORIES.items():
        bad_rows = df.loc[~df[col].isin(allowed)]
        for _, r in bad_rows.iterrows():
            add_issue(
                "HARD_ERROR",
                "Check 5 (Schema/Category)",
                r["facility_id"],
                r["name_en"],
                f"Invalid value '{r[col]}' in '{col}'; allowed={sorted(allowed)}",
            )
    chk5_errors = len([x for x in issues if x["severity"] == "HARD_ERROR"]) - chk5_err_before

    # Check 1: Bounding Box Check
    chk1_errors = 0
    for _, r in df.iterrows():
        lat, lon = r["latitude"], r["longitude"]
        if pd.isna(lat) or pd.isna(lon):
            chk1_errors += 1
            add_issue("HARD_ERROR", "Check 1 (Bounding Box)", r["facility_id"], r["name_en"], "Missing numeric lat/lon")
        elif not (EGYPT_LAT_MIN <= lat <= EGYPT_LAT_MAX and EGYPT_LON_MIN <= lon <= EGYPT_LON_MAX):
            chk1_errors += 1
            add_issue(
                "HARD_ERROR",
                "Check 1 (Bounding Box)",
                r["facility_id"],
                r["name_en"],
                f"Coordinates ({lat}, {lon}) outside Egypt bbox [{EGYPT_LAT_MIN}..{EGYPT_LAT_MAX}, {EGYPT_LON_MIN}..{EGYPT_LON_MAX}]",
            )

    # Spatial checks 2, 3, 4
    admin_wgs84 = gpd.read_file(OUT_WGS84_GPKG)
    admin_utm = gpd.read_file(OUT_UTM36N_GPKG)
    admin_utm_by_pcode = admin_utm.set_index("gov_pcode")["geometry"].to_dict()

    pts_wgs84 = gpd.GeoDataFrame(
        df.copy(),
        geometry=[
            Point(lon, lat) if pd.notna(lat) and pd.notna(lon) else None
            for lat, lon in zip(df["latitude"], df["longitude"])
        ],
        crs="EPSG:4326",
    )
    pts_utm = pts_wgs84.to_crs("EPSG:32636")

    joined = gpd.sjoin(
        pts_wgs84[["facility_id", "name_en", "gov_pcode", "latitude", "longitude", "geometry"]],
        admin_wgs84[["gov_pcode", "governorate_en", "geometry"]].rename(
            columns={"gov_pcode": "polygon_gov_pcode", "governorate_en": "polygon_governorate_en"}
        ),
        how="left",
        predicate="within",
    )
    # Keep first match if a point lands exactly on a shared border edge
    joined = joined.loc[~joined.index.duplicated(keep="first")]

    chk2_errors = 0
    chk3_errors = 0
    chk3_warnings = 0
    border_warning_flags: list[bool] = []
    border_dist_list: list[float] = []
    polygon_pcodes: list[str | None] = []

    for idx, r in joined.iterrows():
        fid = r["facility_id"]
        name_en = r["name_en"]
        decl_pcode = r["gov_pcode"]
        poly_pcode = r["polygon_gov_pcode"]
        polygon_pcodes.append(None if pd.isna(poly_pcode) else str(poly_pcode))

        # Check 2: Within-Egypt Polygon Check
        if pd.isna(poly_pcode):
            chk2_errors += 1
            border_warning_flags.append(False)
            border_dist_list.append(float("nan"))
            add_issue(
                "HARD_ERROR",
                "Check 2 (Within Egypt)",
                fid,
                name_en,
                f"Point ({r['latitude']}, {r['longitude']}) falls outside all 27 Egypt Admin 1 polygons.",
            )
            continue

        # Check 3: Governorate Point-in-Polygon Match (with <= 2.0 km border-generalization tolerance)
        if decl_pcode != poly_pcode:
            pt_m = pts_utm.geometry.loc[idx]
            decl_geom = admin_utm_by_pcode.get(decl_pcode)
            dist_to_decl_m = float(pt_m.distance(decl_geom)) if decl_geom is not None else float("inf")
            border_dist_list.append(round(dist_to_decl_m, 1))
            if dist_to_decl_m <= BORDER_TOLERANCE_M:
                chk3_warnings += 1
                border_warning_flags.append(True)
                add_issue(
                    "WARNING",
                    "Check 3 (Border-Generalization Warning)",
                    fid,
                    name_en,
                    (
                        f"Declared gov_pcode='{decl_pcode}', containing GADM v4.1 polygon='{poly_pcode}' "
                        f"({r['polygon_governorate_en']}); distance to declared governorate border is "
                        f"{dist_to_decl_m:.1f} m (<= {BORDER_TOLERANCE_M:.0f} m approved tolerance; kept as '{decl_pcode}')."
                    ),
                )
            else:
                chk3_errors += 1
                border_warning_flags.append(False)
                add_issue(
                    "HARD_ERROR",
                    "Check 3 (Gov Point-in-Polygon)",
                    fid,
                    name_en,
                    (
                        f"TRUE MISMATCH / POSSIBLE LAT-LON SWAP: declared='{decl_pcode}' vs "
                        f"polygon='{poly_pcode}' ({r['polygon_governorate_en']}); distance to declared border = "
                        f"{dist_to_decl_m:.1f} m (> {BORDER_TOLERANCE_M:.0f} m)."
                    ),
                )
        else:
            border_warning_flags.append(False)
            border_dist_list.append(0.0)

    # Check 4: Near-Duplicate Proximity Check (< 50 m in EPSG:32636)
    chk4_warnings = 0
    min_pair_info: tuple[float, str, str] | None = None
    n_pts = len(pts_utm)
    for i in range(n_pts):
        geom_i = pts_utm.geometry.iloc[i]
        if geom_i is None or geom_i.is_empty:
            continue
        for j in range(i + 1, n_pts):
            geom_j = pts_utm.geometry.iloc[j]
            if geom_j is None or geom_j.is_empty:
                continue
            d_m = float(geom_i.distance(geom_j))
            fid_i = str(df.iloc[i]["facility_id"])
            fid_j = str(df.iloc[j]["facility_id"])
            if min_pair_info is None or d_m < min_pair_info[0]:
                min_pair_info = (d_m, fid_i, fid_j)
            if d_m < NEAR_DUP_THRESHOLD_M:
                chk4_warnings += 1
                add_issue(
                    "WARNING",
                    "Check 4 (Near-Duplicate <50m)",
                    f"{fid_i} / {fid_j}",
                    f"{df.iloc[i]['name_en']} <-> {df.iloc[j]['name_en']}",
                    f"Distinct facilities are {d_m:.1f} m apart (< {NEAR_DUP_THRESHOLD_M:.0f} m threshold).",
                )

    check_summary = {
        "Check 1 — Bounding Box": {
            "rule": f"lat in [{EGYPT_LAT_MIN}, {EGYPT_LAT_MAX}], lon in [{EGYPT_LON_MIN}, {EGYPT_LON_MAX}]",
            "hard_errors": chk1_errors,
            "warnings": 0,
            "status": "FAIL" if chk1_errors else "PASS",
        },
        "Check 2 — Within-Egypt Polygon": {
            "rule": "Point within standardized Egypt Admin 1 polygons",
            "hard_errors": chk2_errors,
            "warnings": 0,
            "status": "FAIL" if chk2_errors else "PASS",
        },
        "Check 3 — Governorate Match": {
            "rule": f"Polygon gov_pcode matches declared gov_pcode (<= {BORDER_TOLERANCE_M:.0f}m border tolerance)",
            "hard_errors": chk3_errors,
            "warnings": chk3_warnings,
            "status": "FAIL" if chk3_errors else ("PASS (WITH WARNING)" if chk3_warnings else "PASS"),
        },
        "Check 4 — Near-Duplicate Proximity": {
            "rule": f"Pairwise distance >= {NEAR_DUP_THRESHOLD_M:.0f} m in EPSG:32636",
            "hard_errors": 0,
            "warnings": chk4_warnings,
            "status": "WARNING" if chk4_warnings else "PASS",
        },
        "Check 5 — Schema & Null Integrity": {
            "rule": "Required cols, unique ID, allowed enums, 0 critical nulls, AR/EN gov agreement",
            "hard_errors": chk5_errors,
            "warnings": 0,
            "status": "FAIL" if chk5_errors else "PASS",
        },
    }

    _write_validation_outputs(df, issues, check_summary, min_pair_info)

    hard_errors = [x for x in issues if x["severity"] == "HARD_ERROR"]
    if hard_errors:
        msg_lines = [
            f"FAIL LOUD: {len(hard_errors)} hard spatial/schema error(s) in oncology_centers_egypt.csv "
            f"(see {VALIDATION_MD_PATH.relative_to(PROJECT_ROOT).as_posix()}):"
        ]
        for err in hard_errors:
            msg_lines.append(f"  - [{err['check']}] {err['facility_id']} ({err['name_en']}): {err['detail']}")
        raise RuntimeError("\n".join(msg_lines))

    # Attach standardized governorate fields, UTM 36N metric coords, and source_id
    dim_gov = pd.read_parquet(DIM_GOVERNORATE_PATH)[["gov_pcode", "governorate_en", "governorate_ar", "region_en"]]
    out_df = df.drop(columns=["governorate_en", "governorate_ar"]).merge(
        dim_gov, on="gov_pcode", how="inner", validate="many_to_one"
    )
    out_df["x_utm36n"] = [round(float(g.x), 3) for g in pts_utm.geometry]
    out_df["y_utm36n"] = [round(float(g.y), 3) for g in pts_utm.geometry]
    out_df["polygon_gov_pcode"] = polygon_pcodes
    out_df["border_generalization_warning"] = border_warning_flags
    out_df["distance_to_declared_gov_m"] = border_dist_list
    out_df["source_id"] = SOURCE_ID_ONCOLOGY

    ordered_cols = [
        "facility_id",
        "name_ar",
        "name_en",
        "affiliation",
        "patient_scope",
        "gov_pcode",
        "governorate_en",
        "governorate_ar",
        "region_en",
        "city_or_district",
        "latitude",
        "longitude",
        "x_utm36n",
        "y_utm36n",
        "coord_precision",
        "has_radiotherapy",
        "operational_status",
        "polygon_gov_pcode",
        "border_generalization_warning",
        "distance_to_declared_gov_m",
        "source_url",
        "verified_date",
        "notes",
        "source_id",
    ]
    out_df = out_df[ordered_cols].sort_values("facility_id", kind="mergesort").reset_index(drop=True)
    write_parquet_zstd_duckdb(out_df, OUT_ONCOLOGY_PARQUET)

    print(
        f"[Step 3] Validated {len(out_df)} oncology centers across {out_df['gov_pcode'].nunique()} governorates "
        f"| hard_errors=0 | warnings={len(issues)} | min_dist={min_pair_info[0]:.1f}m -> "
        f"{OUT_ONCOLOGY_PARQUET.relative_to(PROJECT_ROOT).as_posix()}"
    )
    return {
        "row_count": len(out_df),
        "governorates_covered": int(out_df["gov_pcode"].nunique()),
        "hard_errors": 0,
        "warnings": len(issues),
        "warning_details": [x for x in issues if x["severity"] == "WARNING"],
        "min_pairwise_distance_m": round(min_pair_info[0], 1) if min_pair_info else None,
        "min_pairwise_pair": (min_pair_info[1], min_pair_info[2]) if min_pair_info else None,
    }


if __name__ == "__main__":
    run()
