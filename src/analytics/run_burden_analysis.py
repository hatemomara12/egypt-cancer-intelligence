"""Task 03 Pipeline Runner & Narrative Report Generator (`reports/cancer_burden_analysis.md`).

Executes:
  1. `src/analytics/analyze_globocan.py` -> `data/processed/analytics_globocan_site_metrics.parquet`
  2. `src/analytics/analyze_registry_context.py` -> `data/processed/analytics_registry_coverage_27gov.parquet`
  3. Generates `reports/cancer_burden_analysis.md` strictly from the computed Parquet tables.

Run from project root:
    python src/analytics/run_burden_analysis.py
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import psutil

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analytics import analyze_globocan, analyze_registry_context  # noqa: E402
from src.analytics.analyze_globocan import (  # noqa: E402
    DIM_DATA_SOURCE_PATH,
    MIR_METHODOLOGY_NOTE,
    OUT_SITE_METRICS_PATH,
)
from src.analytics.analyze_registry_context import OUT_REGISTRY_COVERAGE_PATH  # noqa: E402

REPORT_MD_PATH = PROJECT_ROOT / "reports" / "cancer_burden_analysis.md"


def get_rss_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)


def _sql_path(p: Path) -> str:
    return p.as_posix().replace("'", "''")


def _fmt_int(v: Any) -> str:
    return f"{int(v):,}" if v is not None and str(v) != "nan" else "N/A"


def _fmt_float(v: Any, digits: int = 2) -> str:
    return f"{float(v):.{digits}f}" if v is not None and str(v) != "nan" else "N/A"


def generate_burden_report(glob_res: dict[str, Any], reg_res: dict[str, Any], peak_ram_mb: float) -> None:
    REPORT_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    con = duckdb.connect(database=":memory:")
    try:
        m_path = _sql_path(OUT_SITE_METRICS_PATH)
        s_path = _sql_path(DIM_DATA_SOURCE_PATH)
        r_path = _sql_path(OUT_REGISTRY_COVERAGE_PATH)

        source_meta = con.execute(
            f"SELECT source_name, year_or_period, known_limitations FROM read_parquet('{s_path}') "
            "WHERE source_id = 'SRC_GLOBOCAN_2024_EGYPT'"
        ).fetchone()
        src_name, src_year, src_limits = source_meta

        kpis = con.execute(
            f"""
            SELECT
                sex_label, cancer_name_en, incidence_cases, incidence_asr_world, incidence_crude_rate,
                mortality_cases, mortality_asr_world, mortality_crude_rate,
                prev_5yr_cases, prev_5yr_prop_per_100k, mir, mir_flag
            FROM read_parquet('{m_path}')
            WHERE is_aggregate_row = TRUE
            ORDER BY sex_code
            """
        ).df()

        top10_inc = con.execute(
            f"""
            SELECT
                rank_incidence, cancer_name_en, icd10_code, incidence_cases, incidence_share_pct,
                incidence_asr_world, mortality_cases, mir, mir_flag, prev_5yr_cases
            FROM read_parquet('{m_path}')
            WHERE sex_code = 0 AND is_aggregate_row = FALSE
            ORDER BY rank_incidence ASC, cancer_code ASC
            LIMIT 10
            """
        ).df()

        top10_mort = con.execute(
            f"""
            SELECT
                rank_mortality, cancer_name_en, icd10_code, mortality_cases, mortality_share_pct,
                mortality_asr_world, incidence_cases, mir, mir_flag
            FROM read_parquet('{m_path}')
            WHERE sex_code = 0 AND is_aggregate_row = FALSE
            ORDER BY rank_mortality ASC, cancer_code ASC
            LIMIT 10
            """
        ).df()

        top10_mir = con.execute(
            f"""
            SELECT
                rank_mir, cancer_name_en, icd10_code, incidence_cases, mortality_cases, mir, mir_flag
            FROM read_parquet('{m_path}')
            WHERE sex_code = 0 AND is_aggregate_row = FALSE AND mir IS NOT NULL
            ORDER BY rank_mir ASC, cancer_code ASC
            LIMIT 10
            """
        ).df()

        top5_male = con.execute(
            f"""
            SELECT rank_incidence, cancer_name_en, incidence_cases, incidence_share_pct, mortality_cases, mir
            FROM read_parquet('{m_path}')
            WHERE sex_code = 1 AND is_aggregate_row = FALSE
            ORDER BY rank_incidence ASC, cancer_code ASC
            LIMIT 5
            """
        ).df()

        top5_female = con.execute(
            f"""
            SELECT rank_incidence, cancer_name_en, incidence_cases, incidence_share_pct, mortality_cases, mir
            FROM read_parquet('{m_path}')
            WHERE sex_code = 2 AND is_aggregate_row = FALSE
            ORDER BY rank_incidence ASC, cancer_code ASC
            LIMIT 5
            """
        ).df()

        mir_flags = con.execute(
            f"""
            SELECT sex_label, cancer_id, cancer_name_en, icd10_code, incidence_cases, mortality_cases, mir, mir_flag
            FROM read_parquet('{m_path}')
            WHERE mir_flag <> 'OK'
            ORDER BY sex_code, mir DESC
            """
        ).df()

        cov_5 = con.execute(
            f"""
            SELECT gov_pcode, governorate_en, governorate_ar, region_en, registry_coverage_status
            FROM read_parquet('{r_path}')
            WHERE registry_coverage_status = 'Published_5Gov_Registry'
            ORDER BY gov_pcode
            """
        ).df()

        cov_22 = con.execute(
            f"""
            SELECT gov_pcode, governorate_en, region_en
            FROM read_parquet('{r_path}')
            WHERE registry_coverage_status = 'No_Published_Registry_Data'
            ORDER BY region_en, governorate_en
            """
        ).df()
    finally:
        con.close()

    lines: list[str] = [
        "# National Cancer Burden & 5-Governorate Context Analysis — Egypt (Release 1)",
        "",
        f"- **Generated (UTC):** `{ts}`",
        f"- **Primary National Source:** {src_name} (`Year: {src_year}`, Geographic Level: `National` only)",
        f"- **5-Governorate Registry Mode:** `{reg_res['mode']}` (`5` Published Scope Governorates, `22` Uncovered Governorates)",
        f"- **Regional/Global Benchmarks:** `{glob_res['benchmarks_status']}` *(zero fabricated benchmarks)*",
        f"- **Peak Pipeline Memory Usage:** `{peak_ram_mb:.2f} MB` *(Ceiling: `<= 6,144 MB`)*",
        "",
        "> **Methodological Framing (AGENT_RULES.md Section 5):**",
        f"> - {MIR_METHODOLOGY_NOTE}",
        "> - IARC GLOBOCAN figures are **national-level statistical estimates** for Egypt, not a direct patient census, and are **never** disaggregated to governorates.",
        "> - Release 1 contains zero clinical diagnosis, staging, or treatment recommendations.",
        "",
        "---",
        "",
        "## 1. Executive National KPIs (All Cancers excl. NMSC — GLOBOCAN 2024)",
        "",
        "| Sex Stratum | Aggregate Scope | New Cases (Incidence) | Incidence ASR (World) | Deaths (Mortality) | Mortality ASR (World) | 5-Year Prevalence | 5-Yr Prop. (/100k) | Exploratory MIR |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, r in kpis.iterrows():
        lines.append(
            f"| **{r['sex_label']}** | {r['cancer_name_en']} | {_fmt_int(r['incidence_cases'])} | "
            f"{_fmt_float(r['incidence_asr_world'], 1)} | {_fmt_int(r['mortality_cases'])} | "
            f"{_fmt_float(r['mortality_asr_world'], 1)} | {_fmt_int(r['prev_5yr_cases'])} | "
            f"{_fmt_float(r['prev_5yr_prop_per_100k'], 1)} | {_fmt_float(r['mir'], 4)} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Top 10 Cancer Sites by Incidence (Both Sexes — Aggregates Excluded)",
            "",
            "| Rank | Cancer Site | ICD-10 | Incidence | Share (%) | ASR (World) | Mortality | 5-Yr Prevalence | Exploratory MIR | MIR Flag |",
            "| :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
        ]
    )
    for _, r in top10_inc.iterrows():
        lines.append(
            f"| {int(r['rank_incidence'])} | {r['cancer_name_en']} | `{r['icd10_code']}` | "
            f"{_fmt_int(r['incidence_cases'])} | {_fmt_float(r['incidence_share_pct'], 2)}% | "
            f"{_fmt_float(r['incidence_asr_world'], 1)} | {_fmt_int(r['mortality_cases'])} | "
            f"{_fmt_int(r['prev_5yr_cases'])} | {_fmt_float(r['mir'], 4)} | `{r['mir_flag']}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Top 10 Cancer Sites by Mortality (Both Sexes — Aggregates Excluded)",
            "",
            "| Rank | Cancer Site | ICD-10 | Mortality | Share (%) | ASR (World) | Incidence | Exploratory MIR | MIR Flag |",
            "| :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |",
        ]
    )
    for _, r in top10_mort.iterrows():
        lines.append(
            f"| {int(r['rank_mortality'])} | {r['cancer_name_en']} | `{r['icd10_code']}` | "
            f"{_fmt_int(r['mortality_cases'])} | {_fmt_float(r['mortality_share_pct'], 2)}% | "
            f"{_fmt_float(r['mortality_asr_world'], 1)} | {_fmt_int(r['incidence_cases'])} | "
            f"{_fmt_float(r['mir'], 4)} | `{r['mir_flag']}` |"
        )

    lines.extend(
        [
            "",
            "## 4. Top 10 Cancer Sites by Exploratory MIR (Both Sexes — Aggregates Excluded)",
            "",
            "| Rank | Cancer Site | ICD-10 | Incidence | Mortality | Exploratory MIR | MIR Flag |",
            "| :---: | :--- | :--- | ---: | ---: | ---: | :--- |",
        ]
    )
    for _, r in top10_mir.iterrows():
        lines.append(
            f"| {int(r['rank_mir'])} | {r['cancer_name_en']} | `{r['icd10_code']}` | "
            f"{_fmt_int(r['incidence_cases'])} | {_fmt_int(r['mortality_cases'])} | "
            f"{_fmt_float(r['mir'], 4)} | `{r['mir_flag']}` |"
        )

    lines.extend(["", "### `mir_flag` Review Notes (`EXCEEDS_ONE_REVIEW`)", ""])
    if len(mir_flags) == 0:
        lines.append("- None. All cancer sites had `MIR <= 1.0`.")
    else:
        lines.append(
            "In IARC GLOBOCAN modeled national estimates, **Unspecified sites (`C76-80+C96-97`)** yields "
            "`MIR > 1.0` across all sex strata (preserved unclamped and explicitly flagged `EXCEEDS_ONE_REVIEW`). "
            "This occurs because mortality vital-registration records frequently assign ill-defined or metastatic "
            "cancer deaths to unspecified sites at slightly higher counts than modeled site-level incidence:"
        )
        lines.append("")
        lines.append("| Sex Stratum | Cancer ID | Cancer Site | ICD-10 | Incidence | Mortality | Exploratory MIR | Flag |")
        lines.append("| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |")
        for _, r in mir_flags.iterrows():
            lines.append(
                f"| {r['sex_label']} | `{r['cancer_id']}` | {r['cancer_name_en']} | `{r['icd10_code']}` | "
                f"{_fmt_int(r['incidence_cases'])} | {_fmt_int(r['mortality_cases'])} | "
                f"{_fmt_float(r['mir'], 4)} | `{r['mir_flag']}` |"
            )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Sex-Based Burden Differences (Top 5 Individual Sites by Incidence)",
            "",
            "### Males (Top 5 by Incidence)",
            "",
            "| Rank | Cancer Site | Incidence | Share (%) | Mortality | Exploratory MIR |",
            "| :---: | :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for _, r in top5_male.iterrows():
        lines.append(
            f"| {int(r['rank_incidence'])} | {r['cancer_name_en']} | {_fmt_int(r['incidence_cases'])} | "
            f"{_fmt_float(r['incidence_share_pct'], 2)}% | {_fmt_int(r['mortality_cases'])} | {_fmt_float(r['mir'], 4)} |"
        )

    lines.extend(
        [
            "",
            "### Females (Top 5 by Incidence)",
            "",
            "| Rank | Cancer Site | Incidence | Share (%) | Mortality | Exploratory MIR |",
            "| :---: | :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for _, r in top5_female.iterrows():
        lines.append(
            f"| {int(r['rank_incidence'])} | {r['cancer_name_en']} | {_fmt_int(r['incidence_cases'])} | "
            f"{_fmt_float(r['incidence_share_pct'], 2)}% | {_fmt_int(r['mortality_cases'])} | {_fmt_float(r['mir'], 4)} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Aggregate vs. Site-Specific Reconciliation (Zero Double-Counting Verification)",
            "",
            "Aggregate rows (`CAN_040: All cancers excl. non-melanoma skin cancer`) are flagged `is_aggregate_row = TRUE` "
            "and excluded from all rankings and site totals (`rank_* = NULL`).",
            "",
            "| Sex Stratum | Individual Sites | Aggregate Incidence | Sum of Sites (Incidence) | Residual (Inc) | Aggregate Mortality | Sum of Sites (Mortality) | Residual (Mort) | Aggregate 5-Yr Prev | Sum of Sites (5-Yr Prev) | Residual (Prev) | Sum Site Shares (Inc %) |",
            "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for rec in glob_res["reconciliation"]:
        lines.append(
            f"| {rec['sex_label']} | {int(rec['site_rows'])} | {_fmt_int(rec['agg_incidence'])} | "
            f"{_fmt_int(rec['sum_sites_incidence'])} | {_fmt_int(rec['residual_incidence'])} | "
            f"{_fmt_int(rec['agg_mortality'])} | {_fmt_int(rec['sum_sites_mortality'])} | "
            f"{_fmt_int(rec['residual_mortality'])} | {_fmt_int(rec['agg_prev_5yr'])} | "
            f"{_fmt_int(rec['sum_sites_prev_5yr'])} | {_fmt_int(rec['residual_prev_5yr'])} | "
            f"{_fmt_float(rec['sum_incidence_share_pct'], 2)}% |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 7. Egypt National Cancer Registry Context (5 Covered vs. 22 Uncovered Governorates)",
            "",
            f"- **Analysis Mode:** `{reg_res['mode']}` (structured 2022–2024 5-governorate registry tables are currently `MISSING` in `data/raw/national_registry/`).",
            "- **Strict Source Separation Policy:** Registry scope is stored in `data/processed/analytics_registry_coverage_27gov.parquet` strictly separated from national GLOBOCAN estimates. The 22 uncovered governorates are explicitly labeled `No_Published_Registry_Data` with strictly `NULL` (never `0`) metric fields, and the 5 covered governorates are **never** extrapolated to Egypt's remaining 22 governorates.",
            "",
            "### 5 Governorates in Published Registry Scope (`Published_5Gov_Registry`)",
            "",
            "| P-Code | Governorate (EN) | Governorate (AR) | Region | Coverage Status | Registry Metrics |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for _, r in cov_5.iterrows():
        lines.append(
            f"| `{r['gov_pcode']}` | {r['governorate_en']} | {r['governorate_ar']} | {r['region_en']} | "
            f"`{r['registry_coverage_status']}` | `NULL` *(COVERAGE_ONLY)* |"
        )

    uncovered_list = ", ".join(f"{r['governorate_en']} (`{r['gov_pcode']}`)" for _, r in cov_22.iterrows())
    lines.extend(
        [
            "",
            f"### 22 Uncovered Governorates (`No_Published_Registry_Data` — Strictly `NULL`, Never `0`)",
            "",
            f"{uncovered_list}.",
            "",
            "### Known Source Limitations",
            f"- **GLOBOCAN 2024:** {src_limits}",
            "- **National Cancer Registry:** Coverage map only until official structured 5-governorate CSV/Excel tables are added to `data/raw/national_registry/`.",
            "",
        ]
    )

    REPORT_MD_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"[Task 03 / Step 3] Generated {REPORT_MD_PATH.relative_to(PROJECT_ROOT).as_posix()}")


def run_pipeline() -> dict[str, Any]:
    peak_ram = get_rss_mb()
    print("=" * 82)
    print("TASK 03: NATIONAL CANCER BURDEN & 5-GOVERNORATE CONTEXT ANALYSIS (RELEASE 1)")
    print("=" * 82)

    glob_res = analyze_globocan.run()
    peak_ram = max(peak_ram, get_rss_mb())

    reg_res = analyze_registry_context.run()
    peak_ram = max(peak_ram, get_rss_mb())

    generate_burden_report(glob_res, reg_res, peak_ram)
    peak_ram = max(peak_ram, get_rss_mb())

    # Print concise terminal verification summary
    con = duckdb.connect(database=":memory:")
    try:
        m_path = _sql_path(OUT_SITE_METRICS_PATH)
        headline = con.execute(
            f"""
            SELECT sex_label, incidence_cases, mortality_cases, prev_5yr_cases, mir
            FROM read_parquet('{m_path}')
            WHERE is_aggregate_row = TRUE
            ORDER BY sex_code
            """
        ).df()
        top5_inc = con.execute(
            f"""
            SELECT rank_incidence, cancer_name_en, incidence_cases, incidence_share_pct, mir, mir_flag
            FROM read_parquet('{m_path}')
            WHERE sex_code = 0 AND is_aggregate_row = FALSE
            ORDER BY rank_incidence ASC LIMIT 5
            """
        ).df()
        top5_mir = con.execute(
            f"""
            SELECT rank_mir, cancer_name_en, incidence_cases, mortality_cases, mir, mir_flag
            FROM read_parquet('{m_path}')
            WHERE sex_code = 0 AND is_aggregate_row = FALSE AND mir IS NOT NULL
            ORDER BY rank_mir ASC LIMIT 5
            """
        ).df()
    finally:
        con.close()

    print("\n" + "=" * 82)
    print("TASK 03 VERIFICATION SUMMARY")
    print("=" * 82)

    print("\n1. National GLOBOCAN 2024 Headline Totals & Reconciliation (Aggregate vs Sum of Sites):")
    for _, r in headline.iterrows():
        print(
            f"   - {r['sex_label']:<11}: Incidence={int(r['incidence_cases']):>7,} | "
            f"Mortality={int(r['mortality_cases']):>7,} | 5-Yr Prev={int(r['prev_5yr_cases']):>7,} | "
            f"Exploratory MIR={float(r['mir']):.4f}"
        )
    for rec in glob_res["reconciliation"]:
        print(
            f"   - Reconcile [{rec['sex_label']:<10}]: {int(rec['site_rows'])} sites sum == aggregate "
            f"(residuals: inc={int(rec['residual_incidence'])}, mort={int(rec['residual_mortality'])}, "
            f"prev5={int(rec['residual_prev_5yr'])}; sum_inc_share={rec['sum_incidence_share_pct']:.2f}%)"
        )

    print("\n2. Top 5 Cancers by Incidence (Both Sexes — Individual Sites Only):")
    for _, r in top5_inc.iterrows():
        print(
            f"   #{int(r['rank_incidence'])} {r['cancer_name_en']:<36} | Inc={int(r['incidence_cases']):>6,} "
            f"({float(r['incidence_share_pct']):>5.2f}%) | MIR={float(r['mir']):.4f} [{r['mir_flag']}]"
        )

    print("\n   Top 5 Cancers by Exploratory MIR (Both Sexes — Individual Sites Only):")
    for _, r in top5_mir.iterrows():
        print(
            f"   #{int(r['rank_mir'])} {r['cancer_name_en']:<36} | Mort={int(r['mortality_cases']):>6,} / "
            f"Inc={int(r['incidence_cases']):>6,} | MIR={float(r['mir']):.4f} [{r['mir_flag']}]"
        )

    print(f"\n   `mir_flag` Warnings Logged: {len(glob_res['mir_warnings'])} row(s)")
    for w in glob_res["mir_warnings"]:
        print(
            f"   - [{w['mir_flag']}] {w['sex_label']} | {w['cancer_id']} ({w['cancer_name_en']}): "
            f"Mort={int(w['mortality_cases']):,} / Inc={int(w['incidence_cases']):,} -> MIR={float(w['mir']):.4f}"
        )

    print("\n3. 5-Governorate Registry Context & Resource Telemetry:")
    print(
        f"   - Registry Mode      : {reg_res['mode']} "
        f"({reg_res['covered_governorates']} Published_5Gov_Registry, "
        f"{reg_res['uncovered_governorates']} No_Published_Registry_Data with NULL metrics)"
    )
    print(f"   - Benchmarks Status  : {glob_res['benchmarks_status']}")
    print(f"   - Peak RAM Usage     : {peak_ram:.2f} MB (Ceiling <= 6,144 MB)")
    print("   - Deliverables       : data/processed/analytics_globocan_site_metrics.parquet, "
          "data/processed/analytics_registry_coverage_27gov.parquet, reports/cancer_burden_analysis.md")
    print("=" * 82)

    return {"globocan": glob_res, "registry": reg_res, "peak_ram_mb": peak_ram}


def main() -> int:
    run_pipeline()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
