"""Task 02 Pipeline Runner: Executes Steps 1-4 in order with memory & output telemetry.

Run from project root:
    python src/etl/run_etl.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import geopandas as gpd
import psutil
import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.etl import (  # noqa: E402
    build_dimensions,
    clean_admin_boundaries,
    clean_oncology_centers,
    clean_tabular_sources,
)

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def get_rss_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)


def inspect_processed_outputs() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for fp in sorted(PROCESSED_DIR.iterdir()):
        if not fp.is_file():
            continue
        size_kb = round(fp.stat().st_size / 1024.0, 2)
        rel = fp.relative_to(PROJECT_ROOT).as_posix()
        if fp.suffix.lower() == ".parquet":
            pf = pq.ParquetFile(fp)
            codecs = sorted(
                {
                    pf.metadata.row_group(rg).column(c).compression
                    for rg in range(pf.num_row_groups)
                    for c in range(pf.metadata.num_columns)
                }
            )
            rows.append(
                {
                    "file": rel,
                    "format": f"Parquet ({','.join(codecs)})",
                    "count": pf.metadata.num_rows,
                    "size_kb": size_kb,
                }
            )
        elif fp.suffix.lower() == ".gpkg":
            gdf = gpd.read_file(fp)
            crs_str = gdf.crs.to_string() if gdf.crs else "MISSING"
            rows.append(
                {
                    "file": rel,
                    "format": f"GeoPackage ({crs_str})",
                    "count": len(gdf),
                    "size_kb": size_kb,
                }
            )
    return rows


def run_pipeline() -> dict[str, Any]:
    peak_ram = get_rss_mb()
    print("=" * 82)
    print("TASK 02 ETL PIPELINE — EGYPT CANCER INTELLIGENCE & SPATIAL ACCESSIBILITY (R1)")
    print("=" * 82)

    step1 = build_dimensions.run()
    peak_ram = max(peak_ram, get_rss_mb())

    step2 = clean_admin_boundaries.run()
    peak_ram = max(peak_ram, get_rss_mb())

    step3 = clean_oncology_centers.run()
    peak_ram = max(peak_ram, get_rss_mb())

    step4 = clean_tabular_sources.run()
    peak_ram = max(peak_ram, get_rss_mb())

    outputs = inspect_processed_outputs()
    peak_ram = max(peak_ram, get_rss_mb())

    print("\n" + "=" * 82)
    print("TASK 02 VERIFICATION SUMMARY")
    print("=" * 82)

    print("\n1. Generated Processed Outputs (data/processed/):")
    print(f"   {'Relative Path':<52} {'Format':<24} {'Rows':>7} {'Size (KB)':>10}")
    print("   " + "-" * 96)
    for o in outputs:
        print(f"   {o['file']:<52} {o['format']:<24} {o['count']:>7,} {o['size_kb']:>10.2f}")

    print("\n2. Oncology Centers Spatial Validation Results:")
    print(f"   - Validated facilities : {step3['row_count']} across {step3['governorates_covered']} / 27 governorates")
    print(f"   - Hard spatial errors  : {step3['hard_errors']} (Checks 1, 2, 3 >1.5km, 5)")
    print(f"   - Warnings logged      : {step3['warnings']}")
    if step3.get("min_pairwise_distance_m") is not None:
        p_a, p_b = step3["min_pairwise_pair"]
        print(f"   - Min pairwise spacing : {step3['min_pairwise_distance_m']:.1f} m ({p_a} <-> {p_b}, threshold >= 50 m)")
    for w in step3.get("warning_details", []):
        print(f"   - WARNING [{w['check']}] {w['facility_id']} ({w['name_en']}): {w['detail']}")
    print("   - Validation report    : reports/oncology_centers_validation.md")
    if step3["warnings"] > 0:
        print("   - Issues log CSV       : reports/oncology_centers_issues.csv")

    print("\n3. Resource Telemetry & Optional Buckets:")
    print(f"   - Peak RAM Usage       : {peak_ram:.2f} MB (Ceiling <= 6,144 MB)")
    print(f"   - CAPMAS bucket        : {step4['capmas']['status']}")
    print(f"   - National Registry    : {step4['national_registry']['status']}")
    print("=" * 82)

    return {
        "step1": step1,
        "step2": step2,
        "step3": step3,
        "step4": step4,
        "outputs": outputs,
        "peak_ram_mb": peak_ram,
    }


def main() -> int:
    run_pipeline()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
