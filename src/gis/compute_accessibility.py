"""Task 04: Spatial Accessibility GIS Analysis for Egypt Cancer Intelligence (Release 1).

Memory-safe, strictly metric (`EPSG:32636`) straight-line geographic accessibility modeling:
  - Streams `data/raw/worldpop/egy_pop_2025_CN_1km_R2025A_UA_v1.tif` block-by-block via `rasterio.block_windows`.
  - Never loads full raster into a dense Pandas DataFrame in one shot.
  - Builds 3 `scipy.spatial.cKDTree` facility cohorts in `EPSG:32636`:
      1. `general_adult`      : operational_status == 'Active' AND patient_scope IN ('All', 'Adults')
      2. `public_ngo_general` : general_adult AND affiliation != 'Private'
      3. `breast_care`        : operational_status == 'Active' AND patient_scope IN ('All', 'Adults', 'Women_Breast')
  - Assigns populated cells to Egypt's 27 governorates (with transparent <= 2.5 km coastal/border snapping).
  - Exports ZSTD Parquet tables (`fact_spatial_accessibility.parquet`, `analytics_spatial_access_national.parquet`),
    interactive mapping GeoJSON (`egypt_spatial_access_map.geojson`), and `reports/spatial_accessibility_analysis.md`.

Run from project root:
    python src/gis/compute_accessibility.py
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import geopandas as gpd
import numpy as np
import pandas as pd
import psutil
from pyproj import Transformer
import rasterio
from rasterio.transform import xy as transform_xy
from scipy.spatial import cKDTree
from shapely import points as shapely_points
from shapely.strtree import STRtree

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

RAW_WORLDPOP_TIF = PROJECT_ROOT / "data" / "raw" / "worldpop" / "egy_pop_2025_CN_1km_R2025A_UA_v1.tif"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"

ADMIN_UTM36N_GPKG = PROCESSED_DIR / "egypt_governorates_utm36n.gpkg"
ADMIN_WGS84_GPKG = PROCESSED_DIR / "egypt_governorates_wgs84.gpkg"
ONCOLOGY_PARQUET = PROCESSED_DIR / "oncology_centers.parquet"
DIM_GOVERNORATE_PARQUET = PROCESSED_DIR / "dim_governorate.parquet"
DIM_DATA_SOURCE_PARQUET = PROCESSED_DIR / "dim_data_source.parquet"
REGISTRY_COVERAGE_PARQUET = PROCESSED_DIR / "analytics_registry_coverage_27gov.parquet"

OUT_FACT_ACCESS_PARQUET = PROCESSED_DIR / "fact_spatial_accessibility.parquet"
OUT_NATIONAL_ACCESS_PARQUET = PROCESSED_DIR / "analytics_spatial_access_national.parquet"
OUT_MAP_GEOJSON = PROCESSED_DIR / "egypt_spatial_access_map.geojson"
OUT_REPORT_MD = REPORTS_DIR / "spatial_accessibility_analysis.md"

SOURCE_ID_WORLDPOP = "SRC_WORLDPOP_2025_1KM"
COASTAL_SNAP_MAX_M = 2500.0
METHODOLOGY_NOTE = (
    "Straight-line (Euclidean) distance in EPSG:32636 — an approximate geographic accessibility "
    "lower-bound proxy ONLY; NOT road travel time, public transit time, wait time, or clinical care quality "
    "(AGENT_RULES.md Section 5)."
)


def get_rss_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)


def _sql_path(p: Path) -> str:
    return p.as_posix().replace("'", "''")


def write_parquet_zstd_duckdb(df: pd.DataFrame, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(database=":memory:")
    try:
        con.register("src_df", df)
        con.execute(f"COPY src_df TO '{_sql_path(output_path)}' (FORMAT PARQUET, COMPRESSION 'ZSTD')")
    finally:
        con.close()


def ensure_worldpop_source_registered() -> None:
    """Register WorldPop 2025 1km Constrained raster in `dim_data_source.parquet` if not already present."""
    if not DIM_DATA_SOURCE_PARQUET.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing {DIM_DATA_SOURCE_PARQUET}")
    df = pd.read_parquet(DIM_DATA_SOURCE_PARQUET)
    if SOURCE_ID_WORLDPOP in set(df["source_id"].astype(str).tolist()):
        return

    new_row = pd.DataFrame(
        [
            {
                "source_id": SOURCE_ID_WORLDPOP,
                "source_name": "WorldPop 2025 Constrained 1km UN-Adjusted Population Count (R2025A — Egypt)",
                "geographic_level": "Gridded (~1km Raster, EPSG:4326 -> Aggregated in EPSG:32636)",
                "year_or_period": "2025",
                "file_origin": RAW_WORLDPOP_TIF.relative_to(PROJECT_ROOT).as_posix(),
                "known_limitations": (
                    "Modeled gridded population estimates (1km constrained UN-adjusted). Combined with curated "
                    "oncology centers in EPSG:32636 to produce straight-line Euclidean accessibility indicators only "
                    "(not road travel time or clinical quality)."
                ),
                "ingested_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            }
        ]
    )
    updated = pd.concat([df, new_row], ignore_index=True)
    write_parquet_zstd_duckdb(updated, DIM_DATA_SOURCE_PARQUET)
    print(f"[Task 04 / Step 1] Registered '{SOURCE_ID_WORLDPOP}' in {DIM_DATA_SOURCE_PARQUET.relative_to(PROJECT_ROOT).as_posix()}")


def weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float | None:
    """Compute exact population-weighted quantile in [0, 1] without exploding memory."""
    if len(values) == 0 or float(weights.sum()) <= 0.0:
        return None
    order = np.argsort(values)
    sorted_vals = values[order]
    sorted_weights = weights[order]
    cum_w = np.cumsum(sorted_weights)
    target = q * float(cum_w[-1])
    idx = int(np.searchsorted(cum_w, target, side="left"))
    idx = min(idx, len(sorted_vals) - 1)
    return float(sorted_vals[idx])


def build_facility_cohorts() -> dict[str, dict[str, Any]]:
    if not ONCOLOGY_PARQUET.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing {ONCOLOGY_PARQUET}")
    df = pd.read_parquet(ONCOLOGY_PARQUET)
    active = df.loc[df["operational_status"] == "Active"].copy().reset_index(drop=True)
    if len(active) == 0:
        raise ValueError("FAIL LOUD: Zero active oncology centers found in oncology_centers.parquet.")

    general = active.loc[active["patient_scope"].isin(["All", "Adults"])].copy().reset_index(drop=True)
    public_ngo = general.loc[general["affiliation"] != "Private"].copy().reset_index(drop=True)
    breast = active.loc[active["patient_scope"].isin(["All", "Adults", "Women_Breast"])].copy().reset_index(drop=True)

    for label, sub in (("general_adult", general), ("public_ngo_general", public_ngo), ("breast_care", breast)):
        if len(sub) == 0:
            raise ValueError(f"FAIL LOUD: Facility cohort '{label}' is empty.")

    def _make_tree(sub: pd.DataFrame) -> cKDTree:
        coords = np.column_stack([sub["x_utm36n"].to_numpy(dtype=np.float64), sub["y_utm36n"].to_numpy(dtype=np.float64)])
        return cKDTree(coords)

    cohorts = {
        "active_all": {"df": active},
        "general_adult": {"df": general, "tree": _make_tree(general)},
        "public_ngo_general": {"df": public_ngo, "tree": _make_tree(public_ngo)},
        "breast_care": {"df": breast, "tree": _make_tree(breast)},
    }
    print(
        f"[Task 04 / Step 1] Built EPSG:32636 cKDTree cohorts from {len(active)} active centers: "
        f"general_adult={len(general)}, public_ngo_general={len(public_ngo)}, breast_care={len(breast)}"
    )
    return cohorts


def stream_worldpop_and_compute_distances(
    cohorts: dict[str, dict[str, Any]],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not RAW_WORLDPOP_TIF.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing WorldPop raster: {RAW_WORLDPOP_TIF}")
    if not ADMIN_UTM36N_GPKG.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing metric governorates GeoPackage: {ADMIN_UTM36N_GPKG}")

    admin_utm = gpd.read_file(ADMIN_UTM36N_GPKG)
    if admin_utm.crs is None or admin_utm.crs.to_epsg() != 32636:
        raise ValueError(f"FAIL LOUD: Expected EPSG:32636 in {ADMIN_UTM36N_GPKG}, got {admin_utm.crs}")

    poly_geoms = admin_utm.geometry.to_numpy()
    poly_pcodes = admin_utm["gov_pcode"].astype(str).to_numpy()
    poly_tree = STRtree(poly_geoms)

    gen_tree: cKDTree = cohorts["general_adult"]["tree"]
    pub_tree: cKDTree = cohorts["public_ngo_general"]["tree"]
    brs_tree: cKDTree = cohorts["breast_care"]["tree"]
    gen_fids = cohorts["general_adult"]["df"]["facility_id"].astype(str).to_numpy()

    chunk_gov_idx: list[np.ndarray] = []
    chunk_pop: list[np.ndarray] = []
    chunk_dist_gen: list[np.ndarray] = []
    chunk_dist_pub: list[np.ndarray] = []
    chunk_dist_brs: list[np.ndarray] = []
    chunk_nearest_gen_idx: list[np.ndarray] = []

    total_raster_cells_pop = 0
    total_raster_pop = 0.0
    direct_cells = 0
    direct_pop = 0.0
    snapped_cells = 0
    snapped_pop = 0.0
    unassigned_cells = 0
    unassigned_pop = 0.0
    windows_processed = 0

    with rasterio.open(RAW_WORLDPOP_TIF) as src:
        if src.crs is None:
            raise ValueError(f"FAIL LOUD: WorldPop raster has missing CRS: {RAW_WORLDPOP_TIF}")
        raster_crs_str = src.crs.to_string()
        nodata = src.nodata
        print(
            f"[Task 04 / Step 2] Streaming {RAW_WORLDPOP_TIF.relative_to(PROJECT_ROOT).as_posix()} | "
            f"CRS={raster_crs_str} | shape={src.width}x{src.height} | block_shapes={src.block_shapes}"
        )
        transformer = Transformer.from_crs(src.crs, "EPSG:32636", always_xy=True)

        for _, window in src.block_windows(1):
            windows_processed += 1
            block = src.read(1, window=window)
            valid_mask = np.isfinite(block) & (block > 0.0)
            if nodata is not None and not np.isnan(nodata):
                valid_mask &= block != nodata
            if not np.any(valid_mask):
                continue

            rows_idx, cols_idx = np.nonzero(valid_mask)
            pops = block[rows_idx, cols_idx].astype(np.float64)
            total_raster_cells_pop += len(pops)
            total_raster_pop += float(pops.sum())

            win_transform = src.window_transform(window)
            lons, lats = transform_xy(win_transform, rows_idx, cols_idx, offset="center")
            lons_arr = np.asarray(lons, dtype=np.float64)
            lats_arr = np.asarray(lats, dtype=np.float64)

            # Mandatory reprojection to EPSG:32636 BEFORE any spatial join or distance calculation (Rule 4)
            xs, ys = transformer.transform(lons_arr, lats_arr)
            xs_arr = np.asarray(xs, dtype=np.float64)
            ys_arr = np.asarray(ys, dtype=np.float64)
            pts_geom = shapely_points(xs_arr, ys_arr)

            # Direct Point-in-Polygon containment in EPSG:32636
            assigned_poly_idx = np.full(len(pops), -1, dtype=np.int32)
            pt_hits, poly_hits = poly_tree.query(pts_geom, predicate="intersects")
            if len(pt_hits) > 0:
                # Assign first matching polygon deterministically if on shared border
                _, first_unique = np.unique(pt_hits, return_index=True)
                assigned_poly_idx[pt_hits[first_unique]] = poly_hits[first_unique]

            direct_mask = assigned_poly_idx >= 0
            direct_cells += int(direct_mask.sum())
            direct_pop += float(pops[direct_mask].sum())

            # Transparent <= 2.5 km coastal/border snapping for remaining populated cells
            unmatched_idx = np.nonzero(~direct_mask)[0]
            if len(unmatched_idx) > 0:
                unmatched_pts = pts_geom[unmatched_idx]
                nearest_poly_indices = poly_tree.nearest(unmatched_pts)
                for local_i, orig_pt_i in enumerate(unmatched_idx):
                    cand_poly_i = int(nearest_poly_indices[local_i])
                    dist_m = float(unmatched_pts[local_i].distance(poly_geoms[cand_poly_i]))
                    if dist_m <= COASTAL_SNAP_MAX_M:
                        assigned_poly_idx[orig_pt_i] = cand_poly_i
                        snapped_cells += 1
                        snapped_pop += float(pops[orig_pt_i])
                    else:
                        unassigned_cells += 1
                        unassigned_pop += float(pops[orig_pt_i])

            keep_mask = assigned_poly_idx >= 0
            if not np.any(keep_mask):
                continue

            kept_coords = np.column_stack([xs_arr[keep_mask], ys_arr[keep_mask]])
            d_gen_m, nearest_gen_i = gen_tree.query(kept_coords, k=1)
            d_pub_m, _ = pub_tree.query(kept_coords, k=1)
            d_brs_m, _ = brs_tree.query(kept_coords, k=1)

            chunk_gov_idx.append(assigned_poly_idx[keep_mask])
            chunk_pop.append(pops[keep_mask])
            chunk_dist_gen.append(d_gen_m / 1000.0)
            chunk_dist_pub.append(d_pub_m / 1000.0)
            chunk_dist_brs.append(d_brs_m / 1000.0)
            chunk_nearest_gen_idx.append(nearest_gen_i.astype(np.int32))

    if not chunk_pop:
        raise RuntimeError("FAIL LOUD: Zero populated raster cells were assigned to Egypt governorates.")

    all_gov_idx = np.concatenate(chunk_gov_idx)
    all_pop = np.concatenate(chunk_pop)
    all_dist_gen = np.concatenate(chunk_dist_gen)
    all_dist_pub = np.concatenate(chunk_dist_pub)
    all_dist_brs = np.concatenate(chunk_dist_brs)
    all_nearest_gen = np.concatenate(chunk_nearest_gen_idx)

    cells_df = pd.DataFrame(
        {
            "gov_pcode": poly_pcodes[all_gov_idx],
            "pop": all_pop,
            "dist_general_km": all_dist_gen,
            "dist_public_ngo_km": all_dist_pub,
            "dist_breast_km": all_dist_brs,
            "nearest_general_facility_id": gen_fids[all_nearest_gen],
        }
    )

    reconcile = {
        "windows_processed": windows_processed,
        "raster_crs": raster_crs_str,
        "total_populated_cells": total_raster_cells_pop,
        "total_raster_pop": round(total_raster_pop, 2),
        "direct_assigned_cells": direct_cells,
        "direct_assigned_pop": round(direct_pop, 2),
        "direct_assigned_pop_pct": round((direct_pop / total_raster_pop) * 100.0, 4) if total_raster_pop > 0 else 0.0,
        "coastal_snapped_cells": snapped_cells,
        "coastal_snapped_pop": round(snapped_pop, 2),
        "coastal_snapped_pop_pct": round((snapped_pop / total_raster_pop) * 100.0, 4) if total_raster_pop > 0 else 0.0,
        "unassigned_cells": unassigned_cells,
        "unassigned_pop": round(unassigned_pop, 2),
        "unassigned_pop_pct": round((unassigned_pop / total_raster_pop) * 100.0, 4) if total_raster_pop > 0 else 0.0,
        "assigned_total_pop": round(direct_pop + snapped_pop, 2),
        "assigned_total_pop_pct": round(((direct_pop + snapped_pop) / total_raster_pop) * 100.0, 4)
        if total_raster_pop > 0
        else 0.0,
    }
    print(
        f"[Task 04 / Step 2] Streamed {windows_processed} blocks | Populated cells={total_raster_cells_pop:,} | "
        f"Total pop={total_raster_pop:,.0f} | Direct={reconcile['direct_assigned_pop_pct']:.2f}% | "
        f"Coastal-snapped (<={COASTAL_SNAP_MAX_M/1000:.1f}km)={snapped_cells:,} cells ({reconcile['coastal_snapped_pop_pct']:.3f}%) | "
        f"Unassigned={unassigned_cells:,} cells ({reconcile['unassigned_pop_pct']:.3f}%)"
    )
    return cells_df, reconcile


def aggregate_metrics(
    cells_df: pd.DataFrame,
    cohorts: dict[str, dict[str, Any]],
    reconcile: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    dim_gov = pd.read_parquet(DIM_GOVERNORATE_PARQUET)[["gov_pcode", "governorate_en", "governorate_ar", "region_en"]]
    active_all = cohorts["active_all"]["df"]
    general_df = cohorts["general_adult"]["df"]
    fac_lookup = general_df.set_index("facility_id")[["name_en", "gov_pcode", "governorate_en"]].to_dict(orient="index")

    total_counts = active_all.groupby("gov_pcode").size().to_dict()
    gen_counts = general_df.groupby("gov_pcode").size().to_dict()

    gov_rows: list[dict[str, Any]] = []
    for _, g in dim_gov.sort_values("gov_pcode").iterrows():
        pcode = str(g["gov_pcode"])
        sub = cells_df.loc[cells_df["gov_pcode"] == pcode]
        pops = sub["pop"].to_numpy(dtype=np.float64)
        total_p = float(pops.sum())

        if total_p <= 0.0:
            raise ValueError(f"FAIL LOUD: Governorate {pcode} ({g['governorate_en']}) has 0 assigned WorldPop residents.")

        d_gen = sub["dist_general_km"].to_numpy(dtype=np.float64)
        d_pub = sub["dist_public_ngo_km"].to_numpy(dtype=np.float64)
        d_brs = sub["dist_breast_km"].to_numpy(dtype=np.float64)

        w_mean_gen = float(np.average(d_gen, weights=pops))
        w_med_gen = weighted_quantile(d_gen, pops, 0.50)
        w_p90_gen = weighted_quantile(d_gen, pops, 0.90)
        w_mean_pub = float(np.average(d_pub, weights=pops))
        w_mean_brs = float(np.average(d_brs, weights=pops))

        pop_within_30 = float(pops[d_gen <= 30.0].sum())
        pop_over_30 = float(pops[d_gen > 30.0].sum())
        pop_over_60 = float(pops[d_gen > 60.0].sum())
        pop_over_100 = float(pops[d_gen > 100.0].sum())

        fac_pop = sub.groupby("nearest_general_facility_id")["pop"].sum().sort_values(ascending=False)
        dom_fid = str(fac_pop.index[0])
        dom_share = round((float(fac_pop.iloc[0]) / total_p) * 100.0, 2)
        dom_meta = fac_lookup[dom_fid]

        gov_rows.append(
            {
                "gov_pcode": pcode,
                "governorate_en": g["governorate_en"],
                "governorate_ar": g["governorate_ar"],
                "region_en": g["region_en"],
                "worldpop_2025_pop": round(total_p, 1),
                "centers_total_count": int(total_counts.get(pcode, 0)),
                "centers_general_count": int(gen_counts.get(pcode, 0)),
                "pop_weighted_mean_dist_km": round(w_mean_gen, 2),
                "pop_weighted_median_dist_km": round(float(w_med_gen), 2),
                "pop_weighted_p90_dist_km": round(float(w_p90_gen), 2),
                "pct_pop_within_30km": round((pop_within_30 / total_p) * 100.0, 2),
                "pct_pop_over_30km": round((pop_over_30 / total_p) * 100.0, 2),
                "pct_pop_over_60km": round((pop_over_60 / total_p) * 100.0, 2),
                "pct_pop_over_100km": round((pop_over_100 / total_p) * 100.0, 2),
                "pop_over_60km": round(pop_over_60, 1),
                "pop_over_100km": round(pop_over_100, 1),
                "dominant_nearest_facility_id": dom_fid,
                "dominant_nearest_facility_en": dom_meta["name_en"],
                "dominant_nearest_facility_gov_pcode": dom_meta["gov_pcode"],
                "dominant_nearest_facility_gov_en": dom_meta["governorate_en"],
                "dominant_facility_pop_share_pct": dom_share,
                "is_cross_governorate_dominant": bool(dom_meta["gov_pcode"] != pcode),
                "pop_weighted_mean_dist_public_ngo_km": round(w_mean_pub, 2),
                "pop_weighted_mean_dist_breast_km": round(w_mean_brs, 2),
                "methodology_note": METHODOLOGY_NOTE,
                "source_id": SOURCE_ID_WORLDPOP,
            }
        )

    gov_df = pd.DataFrame(gov_rows).sort_values("gov_pcode", kind="mergesort").reset_index(drop=True)

    # National summary computed across ALL assigned populated cells (not unweighted average of governorates)
    nat_pops = cells_df["pop"].to_numpy(dtype=np.float64)
    nat_total_p = float(nat_pops.sum())
    nat_gen = cells_df["dist_general_km"].to_numpy(dtype=np.float64)
    nat_pub = cells_df["dist_public_ngo_km"].to_numpy(dtype=np.float64)
    nat_brs = cells_df["dist_breast_km"].to_numpy(dtype=np.float64)

    nat_within_30 = float(nat_pops[nat_gen <= 30.0].sum())
    nat_over_30 = float(nat_pops[nat_gen > 30.0].sum())
    nat_over_60 = float(nat_pops[nat_gen > 60.0].sum())
    nat_over_100 = float(nat_pops[nat_gen > 100.0].sum())

    nat_df = pd.DataFrame(
        [
            {
                "country_iso3": "EGY",
                "country_name": "Egypt",
                "geographic_level": "National (Aggregated from 1km Gridded WorldPop 2025)",
                "worldpop_2025_raster_total_pop": reconcile["total_raster_pop"],
                "worldpop_2025_assigned_pop": round(nat_total_p, 1),
                "direct_assigned_pop": reconcile["direct_assigned_pop"],
                "direct_assigned_pop_pct": reconcile["direct_assigned_pop_pct"],
                "coastal_snapped_cells": reconcile["coastal_snapped_cells"],
                "coastal_snapped_pop": reconcile["coastal_snapped_pop"],
                "coastal_snapped_pop_pct": reconcile["coastal_snapped_pop_pct"],
                "unassigned_cells": reconcile["unassigned_cells"],
                "unassigned_pop": reconcile["unassigned_pop"],
                "unassigned_pop_pct": reconcile["unassigned_pop_pct"],
                "active_centers_total": len(active_all),
                "active_centers_general_adult": len(general_df),
                "active_centers_public_ngo_general": len(cohorts["public_ngo_general"]["df"]),
                "active_centers_breast_care": len(cohorts["breast_care"]["df"]),
                "governorates_with_local_general_center": int((gov_df["centers_general_count"] > 0).sum()),
                "governorates_without_local_general_center": int((gov_df["centers_general_count"] == 0).sum()),
                "pop_weighted_mean_dist_km": round(float(np.average(nat_gen, weights=nat_pops)), 2),
                "pop_weighted_median_dist_km": round(float(weighted_quantile(nat_gen, nat_pops, 0.50)), 2),
                "pop_weighted_p90_dist_km": round(float(weighted_quantile(nat_gen, nat_pops, 0.90)), 2),
                "pct_pop_within_30km": round((nat_within_30 / nat_total_p) * 100.0, 2),
                "pct_pop_over_30km": round((nat_over_30 / nat_total_p) * 100.0, 2),
                "pct_pop_over_60km": round((nat_over_60 / nat_total_p) * 100.0, 2),
                "pct_pop_over_100km": round((nat_over_100 / nat_total_p) * 100.0, 2),
                "pop_over_60km": round(nat_over_60, 1),
                "pop_over_100km": round(nat_over_100, 1),
                "pop_weighted_mean_dist_public_ngo_km": round(float(np.average(nat_pub, weights=nat_pops)), 2),
                "pop_weighted_mean_dist_breast_km": round(float(np.average(nat_brs, weights=nat_pops)), 2),
                "methodology_note": METHODOLOGY_NOTE,
                "source_id": SOURCE_ID_WORLDPOP,
            }
        ]
    )
    return gov_df, nat_df


def export_interactive_map_geojson(gov_df: pd.DataFrame) -> None:
    if not ADMIN_WGS84_GPKG.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing {ADMIN_WGS84_GPKG}")
    admin_wgs = gpd.read_file(ADMIN_WGS84_GPKG)[["gov_pcode", "area_km2", "geometry"]].to_crs("EPSG:4326")

    # Light topology-preserving simplification for fast web/Streamlit rendering
    admin_wgs["geometry"] = admin_wgs.geometry.simplify(tolerance=0.002, preserve_topology=True)
    if int((~admin_wgs.geometry.is_valid).sum()) > 0:
        raise RuntimeError("FAIL LOUD: Simplification produced invalid geometry in map GeoJSON.")

    map_gdf = admin_wgs.merge(gov_df, on="gov_pcode", how="inner", validate="one_to_one")
    if REGISTRY_COVERAGE_PARQUET.is_file():
        reg_df = pd.read_parquet(REGISTRY_COVERAGE_PARQUET)[["gov_pcode", "registry_coverage_status"]]
        map_gdf = map_gdf.merge(reg_df, on="gov_pcode", how="left", validate="one_to_one")

    if len(map_gdf) != 27:
        raise RuntimeError(f"FAIL LOUD: Expected 27 features in map GeoJSON, got {len(map_gdf)}")

    map_gdf.to_file(OUT_MAP_GEOJSON, driver="GeoJSON")
    print(
        f"[Task 04 / Step 3] Exported {OUT_MAP_GEOJSON.relative_to(PROJECT_ROOT).as_posix()} "
        f"(EPSG:4326, {len(map_gdf)} features, {OUT_MAP_GEOJSON.stat().st_size / 1024:.1f} KB)"
    )


def generate_spatial_report(
    gov_df: pd.DataFrame,
    nat_df: pd.DataFrame,
    reconcile: dict[str, Any],
    peak_ram_mb: float,
) -> None:
    OUT_REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    nat = nat_df.iloc[0]

    top5_dist = gov_df.sort_values("pop_weighted_mean_dist_km", ascending=False).head(5)
    top5_pop60 = gov_df.sort_values("pop_over_60km", ascending=False).head(5)
    zero_local = gov_df.loc[gov_df["centers_general_count"] == 0].sort_values("pop_weighted_mean_dist_km", ascending=False)
    cross_gov_all = gov_df.loc[gov_df["is_cross_governorate_dominant"]].sort_values("worldpop_2025_pop", ascending=False)

    # Sensitivity deltas per governorate
    sens_df = gov_df.copy()
    sens_df["delta_pub_minus_gen_km"] = (
        sens_df["pop_weighted_mean_dist_public_ngo_km"] - sens_df["pop_weighted_mean_dist_km"]
    ).round(2)
    sens_df["delta_gen_minus_breast_km"] = (
        sens_df["pop_weighted_mean_dist_km"] - sens_df["pop_weighted_mean_dist_breast_km"]
    ).round(2)
    sens_impacted = sens_df.loc[
        (sens_df["delta_pub_minus_gen_km"].abs() > 0) | (sens_df["delta_gen_minus_breast_km"].abs() > 0)
    ].sort_values(["delta_gen_minus_breast_km", "delta_pub_minus_gen_km"], ascending=False)

    lines: list[str] = [
        "# Spatial Accessibility Analysis — Egypt Oncology Centers (Release 1)",
        "",
        f"- **Generated (UTC):** `{ts}`",
        f"- **Population Raster:** `data/raw/worldpop/egy_pop_2025_CN_1km_R2025A_UA_v1.tif` (`WorldPop 2025 Constrained 1km UN-Adjusted`, `{reconcile['raster_crs']}` -> reprojected to `EPSG:32636`)",
        f"- **Active Facilities Modeled:** `{int(nat['active_centers_total'])}` total (`{int(nat['active_centers_general_adult'])}` Primary General Adult, `{int(nat['active_centers_public_ngo_general'])}` Public/NGO General, `{int(nat['active_centers_breast_care'])}` Breast Care)",
        f"- **Peak Pipeline Memory Usage:** `{peak_ram_mb:.2f} MB` *(Ceiling: `<= 6,144 MB`; streamed via `rasterio.block_windows`)*",
        "",
        "> **Methodological Framing (AGENT_RULES.md Sections 4 & 5):**",
        f"> - {METHODOLOGY_NOTE}",
        "> - All distances were computed strictly in meters in **`EPSG:32636` (WGS 84 / UTM Zone 36N)** and converted to kilometers; zero geographic degree (`EPSG:4326`) distance calculations were performed.",
        "> - Curated facilities represent verified hubs (`28` active centers across `20` governorates); results should not be interpreted as clinical quality, wait times, or treatment probability.",
        "",
        "---",
        "",
        "## 1. WorldPop 2025 Raster Population Reconciliation",
        "",
        "| Assignment Category | Populated 1km Cells | Estimated Population | Share of Raster Total (%) | Notes |",
        "| :--- | ---: | ---: | ---: | :--- |",
        f"| **Total Valid Raster Population (`pop > 0`)** | {reconcile['total_populated_cells']:,} | {reconcile['total_raster_pop']:,.0f} | 100.000% | Streamed across {reconcile['windows_processed']} raster blocks (`512x512`) |",
        f"| Direct Within-Polygon Assignment (`EPSG:32636`) | {reconcile['direct_assigned_cells']:,} | {reconcile['direct_assigned_pop']:,.0f} | {reconcile['direct_assigned_pop_pct']:.3f}% | Exact spatial containment inside 27 Admin 1 polygons |",
        f"| Coastal/Border Snapped (`<= {COASTAL_SNAP_MAX_M/1000:.1f} km`) | {reconcile['coastal_snapped_cells']:,} | {reconcile['coastal_snapped_pop']:,.0f} | {reconcile['coastal_snapped_pop_pct']:.3f}% | Populated coastal/edge cells outside generalized `GADM v4.1` polygons |",
        f"| **Total Assigned to 27 Governorates** | {reconcile['direct_assigned_cells'] + reconcile['coastal_snapped_cells']:,} | {reconcile['assigned_total_pop']:,.0f} | {reconcile['assigned_total_pop_pct']:.3f}% | Denominator for all national & governorate accessibility KPIs |",
        f"| Unassigned (`> {COASTAL_SNAP_MAX_M/1000:.1f} km` outside polygons) | {reconcile['unassigned_cells']:,} | {reconcile['unassigned_pop']:,.0f} | {reconcile['unassigned_pop_pct']:.3f}% | Excluded transparently (no forced snapping beyond 2.5 km) |",
        "",
        "---",
        "",
        "## 2. National Spatial Accessibility Headline KPIs (Primary `general_adult` Cohort)",
        "",
        "| Metric | Value |",
        "| :--- | ---: |",
        f"| Assigned WorldPop 2025 Population (27 Governorates) | {nat['worldpop_2025_assigned_pop']:,.0f} |",
        f"| Active General Adult Oncology Centers (`All` / `Adults`) | {int(nat['active_centers_general_adult'])} across {int(nat['governorates_with_local_general_center'])} / 27 governorates |",
        f"| Governorates with `0` Local General Oncology Centers | {int(nat['governorates_without_local_general_center'])} / 27 |",
        f"| Population-Weighted Mean Straight-Line Distance | **{nat['pop_weighted_mean_dist_km']:.2f} km** |",
        f"| Population-Weighted Median Distance (P50) | **{nat['pop_weighted_median_dist_km']:.2f} km** |",
        f"| Population-Weighted 90th Percentile Distance (P90) | **{nat['pop_weighted_p90_dist_km']:.2f} km** |",
        f"| Share of Residents Within `<= 30 km` | **{nat['pct_pop_within_30km']:.2f}%** |",
        f"| Share of Residents Over `> 30 km` | {nat['pct_pop_over_30km']:.2f}% |",
        f"| Residents Over `> 60 km` (% / Absolute) | **{nat['pct_pop_over_60km']:.2f}%** (`{nat['pop_over_60km']:,.0f}` residents) |",
        f"| Residents Over `> 100 km` (% / Absolute) | **{nat['pct_pop_over_100km']:.2f}%** (`{nat['pop_over_100km']:,.0f}` residents) |",
        "",
        "---",
        "",
        "## 3. Most Underserved Governorates (Approximate Geographic Proximity)",
        "",
        "### Top 5 Most Underserved by Population-Weighted Mean Distance",
        "",
        "| Rank | Governorate | Region | WorldPop 2025 | Local General Centers | Mean Dist (km) | Median (km) | P90 (km) | % > 60 km | % > 100 km |",
        "| :---: | :--- | :--- | ---: | :---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for rank, (_, r) in enumerate(top5_dist.iterrows(), start=1):
        lines.append(
            f"| {rank} | {r['governorate_en']} (`{r['gov_pcode']}`) | {r['region_en']} | "
            f"{r['worldpop_2025_pop']:,.0f} | {int(r['centers_general_count'])} | "
            f"**{r['pop_weighted_mean_dist_km']:.2f}** | {r['pop_weighted_median_dist_km']:.2f} | "
            f"{r['pop_weighted_p90_dist_km']:.2f} | {r['pct_pop_over_60km']:.1f}% | {r['pct_pop_over_100km']:.1f}% |"
        )

    lines.extend(
        [
            "",
            "### Top 5 by Absolute Estimated Residents Living `> 60 km` from Nearest General Oncology Center",
            "",
            "| Rank | Governorate | Region | WorldPop 2025 | Local General Centers | Residents > 60 km | % > 60 km | Residents > 100 km | Mean Dist (km) |",
            "| :---: | :--- | :--- | ---: | :---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for rank, (_, r) in enumerate(top5_pop60.iterrows(), start=1):
        lines.append(
            f"| {rank} | {r['governorate_en']} (`{r['gov_pcode']}`) | {r['region_en']} | "
            f"{r['worldpop_2025_pop']:,.0f} | {int(r['centers_general_count'])} | "
            f"**{r['pop_over_60km']:,.0f}** | {r['pct_pop_over_60km']:.1f}% | "
            f"{r['pop_over_100km']:,.0f} | {r['pop_weighted_mean_dist_km']:.2f} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Cross-Governorate Reliance (Governorates with `0` Local General Oncology Centers)",
            "",
            f"All **{len(zero_local)}** governorates with zero verified local general oncology centers rely entirely on neighboring governorates for closest geographic access:",
            "",
            "| Governorate | Region | WorldPop 2025 | Mean Dist (km) | Dominant Nearest General Facility | Facility Governorate | Dominant Pop Share (%) |",
            "| :--- | :--- | ---: | ---: | :--- | :--- | ---: |",
        ]
    )
    for _, r in zero_local.iterrows():
        lines.append(
            f"| {r['governorate_en']} (`{r['gov_pcode']}`) | {r['region_en']} | "
            f"{r['worldpop_2025_pop']:,.0f} | {r['pop_weighted_mean_dist_km']:.2f} | "
            f"{r['dominant_nearest_facility_en']} (`{r['dominant_nearest_facility_id']}`) | "
            f"{r['dominant_nearest_facility_gov_en']} | {r['dominant_facility_pop_share_pct']:.1f}% |"
        )

    extra_cross = cross_gov_all.loc[cross_gov_all["centers_general_count"] > 0]
    if len(extra_cross) > 0:
        lines.append("")
        lines.append(
            f"*Additional governorate(s) with >=1 local center whose largest resident share is still geographically closer to a neighboring governorate's facility:* "
            + ", ".join(
                f"{r['governorate_en']} -> {r['dominant_nearest_facility_en']} ({r['dominant_nearest_facility_gov_en']}, {r['dominant_facility_pop_share_pct']:.1f}%)"
                for _, r in extra_cross.iterrows()
            )
            + "."
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Facility Cohort Sensitivity Comparison",
            "",
            "| Cohort | Inclusion Rule | Active Facilities | National Pop-Weighted Mean Distance (km) | Delta vs. Primary (km) |",
            "| :--- | :--- | :---: | ---: | ---: |",
            f"| **Primary (`general_adult`)** | `patient_scope IN ('All', 'Adults')` | {int(nat['active_centers_general_adult'])} | **{nat['pop_weighted_mean_dist_km']:.2f}** | `0.00` |",
            f"| Sensitivity 1 (`public_ngo_general`) | `general_adult` AND `affiliation != 'Private'` | {int(nat['active_centers_public_ngo_general'])} | {nat['pop_weighted_mean_dist_public_ngo_km']:.2f} | `+{nat['pop_weighted_mean_dist_public_ngo_km'] - nat['pop_weighted_mean_dist_km']:.2f}` |",
            f"| Sensitivity 2 (`breast_care`) | `patient_scope IN ('All', 'Adults', 'Women_Breast')` | {int(nat['active_centers_breast_care'])} | {nat['pop_weighted_mean_dist_breast_km']:.2f} | `{nat['pop_weighted_mean_dist_breast_km'] - nat['pop_weighted_mean_dist_km']:.2f}` |",
            "",
        ]
    )
    if len(sens_impacted) > 0:
        lines.extend(
            [
                "Governorates with non-zero sensitivity shift (`>= 0.01 km`):",
                "",
                "| Governorate | Primary Mean (km) | Public/NGO Mean (km) | Delta (Public/NGO - Primary) | Breast Care Mean (km) | Delta (Breast - Primary) |",
                "| :--- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for _, r in sens_impacted.iterrows():
            lines.append(
                f"| {r['governorate_en']} (`{r['gov_pcode']}`) | {r['pop_weighted_mean_dist_km']:.2f} | "
                f"{r['pop_weighted_mean_dist_public_ngo_km']:.2f} | `+{r['delta_pub_minus_gen_km']:.2f}` | "
                f"{r['pop_weighted_mean_dist_breast_km']:.2f} | `-{r['delta_gen_minus_breast_km']:.2f}` |"
            )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Complete 27-Governorate Spatial Accessibility Summary",
            "",
            "| P-Code | Governorate | Region | WorldPop 2025 | Centers (Tot / Gen) | Mean (km) | Median (km) | P90 (km) | <=30km | >60km | >100km | Dominant Nearest Center |",
            "| :--- | :--- | :--- | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
        ]
    )
    for _, r in gov_df.sort_values("pop_weighted_mean_dist_km", ascending=False).iterrows():
        lines.append(
            f"| `{r['gov_pcode']}` | {r['governorate_en']} | {r['region_en']} | {r['worldpop_2025_pop']:,.0f} | "
            f"{int(r['centers_total_count'])} / {int(r['centers_general_count'])} | "
            f"{r['pop_weighted_mean_dist_km']:.2f} | {r['pop_weighted_median_dist_km']:.2f} | "
            f"{r['pop_weighted_p90_dist_km']:.2f} | {r['pct_pop_within_30km']:.1f}% | "
            f"{r['pct_pop_over_60km']:.1f}% | {r['pct_pop_over_100km']:.1f}% | "
            f"{r['dominant_nearest_facility_en']} ({r['dominant_facility_pop_share_pct']:.0f}%) |"
        )
    lines.append("")

    OUT_REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"[Task 04 / Step 4] Generated {OUT_REPORT_MD.relative_to(PROJECT_ROOT).as_posix()}")


def run() -> dict[str, Any]:
    peak_ram = get_rss_mb()
    print("=" * 84)
    print("TASK 04: SPATIAL ACCESSIBILITY GIS ANALYSIS — EGYPT CANCER INTELLIGENCE (R1)")
    print("=" * 84)

    ensure_worldpop_source_registered()
    cohorts = build_facility_cohorts()
    peak_ram = max(peak_ram, get_rss_mb())

    cells_df, reconcile = stream_worldpop_and_compute_distances(cohorts)
    peak_ram = max(peak_ram, get_rss_mb())

    gov_df, nat_df = aggregate_metrics(cells_df, cohorts, reconcile)
    write_parquet_zstd_duckdb(gov_df, OUT_FACT_ACCESS_PARQUET)
    write_parquet_zstd_duckdb(nat_df, OUT_NATIONAL_ACCESS_PARQUET)
    export_interactive_map_geojson(gov_df)
    peak_ram = max(peak_ram, get_rss_mb())

    generate_spatial_report(gov_df, nat_df, reconcile, peak_ram)
    peak_ram = max(peak_ram, get_rss_mb())

    nat = nat_df.iloc[0]
    top5_dist = gov_df.sort_values("pop_weighted_mean_dist_km", ascending=False).head(5)
    top5_pop60 = gov_df.sort_values("pop_over_60km", ascending=False).head(5)

    print("\n" + "=" * 84)
    print("TASK 04 VERIFICATION SUMMARY")
    print("=" * 84)
    print("\n1. WorldPop 2025 Reconciliation (Streamed via rasterio.block_windows):")
    print(
        f"   - Total Raster Pop   : {reconcile['total_raster_pop']:,.0f} ({reconcile['total_populated_cells']:,} cells)\n"
        f"   - Direct Assigned    : {reconcile['direct_assigned_pop']:,.0f} ({reconcile['direct_assigned_pop_pct']:.3f}%)\n"
        f"   - Coastal Snapped    : {reconcile['coastal_snapped_pop']:,.0f} ({reconcile['coastal_snapped_pop_pct']:.3f}%, {reconcile['coastal_snapped_cells']:,} cells <= 2.5 km)\n"
        f"   - Unassigned (>2.5km): {reconcile['unassigned_pop']:,.0f} ({reconcile['unassigned_pop_pct']:.3f}%, {reconcile['unassigned_cells']:,} cells)"
    )

    print("\n2. National Straight-Line Accessibility KPIs (Primary general_adult Cohort):")
    print(
        f"   - Pop-Weighted Mean  : {nat['pop_weighted_mean_dist_km']:.2f} km "
        f"(Median={nat['pop_weighted_median_dist_km']:.2f} km, P90={nat['pop_weighted_p90_dist_km']:.2f} km)\n"
        f"   - Within <= 30 km    : {nat['pct_pop_within_30km']:.2f}% | Over > 30 km: {nat['pct_pop_over_30km']:.2f}%\n"
        f"   - Over > 60 km       : {nat['pct_pop_over_60km']:.2f}% ({nat['pop_over_60km']:,.0f} residents)\n"
        f"   - Over > 100 km      : {nat['pct_pop_over_100km']:.2f}% ({nat['pop_over_100km']:,.0f} residents)\n"
        f"   - Sensitivity Means  : Public/NGO={nat['pop_weighted_mean_dist_public_ngo_km']:.2f} km | "
        f"Breast Care={nat['pop_weighted_mean_dist_breast_km']:.2f} km"
    )

    print("\n3. Top 5 Most Underserved Governorates (by Pop-Weighted Mean Distance):")
    for idx, (_, r) in enumerate(top5_dist.iterrows(), start=1):
        print(
            f"   #{idx} {r['governorate_en']:<16} ({r['region_en']:<11}): mean={r['pop_weighted_mean_dist_km']:>6.2f} km | "
            f"median={r['pop_weighted_median_dist_km']:>6.2f} km | >60km={r['pct_pop_over_60km']:>5.1f}% | "
            f"local_gen={int(r['centers_general_count'])}"
        )

    print("\n   Top 5 by Absolute Residents > 60 km:")
    for idx, (_, r) in enumerate(top5_pop60.iterrows(), start=1):
        print(
            f"   #{idx} {r['governorate_en']:<16} ({r['region_en']:<11}): {r['pop_over_60km']:>10,.0f} residents "
            f"({r['pct_pop_over_60km']:>5.1f}%) | mean={r['pop_weighted_mean_dist_km']:>6.2f} km"
        )

    print("\n4. Deliverables & Peak RAM Usage:")
    print(f"   - Fact Table         : {OUT_FACT_ACCESS_PARQUET.relative_to(PROJECT_ROOT).as_posix()} (27 rows, ZSTD)")
    print(f"   - National Summary   : {OUT_NATIONAL_ACCESS_PARQUET.relative_to(PROJECT_ROOT).as_posix()} (1 row, ZSTD)")
    print(f"   - Map GeoJSON        : {OUT_MAP_GEOJSON.relative_to(PROJECT_ROOT).as_posix()} (27 features, EPSG:4326)")
    print(f"   - Analytical Report  : {OUT_REPORT_MD.relative_to(PROJECT_ROOT).as_posix()}")
    print(f"   - Peak RAM Usage     : {peak_ram:.2f} MB (Ceiling <= 6,144 MB)")
    print("=" * 84)

    return {"reconcile": reconcile, "peak_ram_mb": peak_ram}


def main() -> int:
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
