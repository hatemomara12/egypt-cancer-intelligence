"""Step 3 & Step 4 of Task 05: Generate 6 Publication-Ready Static Charts (300 DPI) & Interactive HTML Map.

Outputs in `reports/figures/`:
  1. 01_globocan_top10_incidence_mortality.png
  2. 02_globocan_sex_and_mir.png
  3. 03_spatial_access_distance_by_gov.png
  4. 04_spatial_access_headcount_over60km.png
  5. 05_registry_coverage_map.png
  6. 06_egypt_oncology_access_choropleth.png
  7. egypt_oncology_access_interactive.html
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Any

import folium
from folium.features import GeoJsonTooltip
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MART_DIR = PROJECT_ROOT / "data" / "mart"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

# Corporate Palette
NAVY = "#1E3A5F"
TEAL = "#0D9488"
SLATE_DARK = "#334155"
SLATE_MID = "#64748B"
SLATE_LIGHT = "#E2E8F0"
NO_DATA_GRAY = "#CBD5E1"
AMBER = "#D97706"
CORAL_RED = "#DC2626"
BG_WHITE = "#FFFFFF"

DPI = 300


def _apply_corporate_rc() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.8,
            "axes.titlesize": 13,
            "axes.labelsize": 10,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "figure.facecolor": BG_WHITE,
            "axes.facecolor": BG_WHITE,
            "savefig.facecolor": BG_WHITE,
            "savefig.dpi": DPI,
        }
    )


def _add_footer(fig: plt.Figure, text: str, wrap_width: int = 128) -> None:
    wrapped = textwrap.fill(text, width=wrap_width)
    fig.text(
        0.015,
        0.010,
        wrapped,
        ha="left",
        va="bottom",
        fontsize=7.6,
        color=SLATE_MID,
        style="italic",
        linespacing=1.25,
    )


def _short_cancer_name(name: str) -> str:
    mapping = {
        "Liver and intrahepatic bile ducts": "Liver & intrahepatic bile ducts",
        "Trachea, bronchus and lung": "Trachea, bronchus & lung",
        "Brain, central nervous system": "Brain & central nervous system",
        "All cancers excl. non-melanoma skin cancer": "All cancers (excl. NMSC)",
    }
    return mapping.get(name, name)


def plot_01_top10_incidence_mortality(burden: pd.DataFrame, cancer: pd.DataFrame) -> Path:
    df = burden.merge(cancer[["cancer_id", "cancer_name_en", "icd10_code"]], on="cancer_id", how="inner")
    top10 = (
        df.loc[(df["sex_code"] == 0) & (~df["is_aggregate_row"])]
        .sort_values("rank_incidence", ascending=True)
        .head(10)
        .iloc[::-1]
        .copy()
    )
    labels = [_short_cancer_name(n) for n in top10["cancer_name_en"]]
    y = np.arange(len(top10))
    h = 0.38

    fig, ax = plt.subplots(figsize=(11.5, 6.8))
    bars_inc = ax.barh(y + h / 2, top10["incidence_cases"], height=h, color=NAVY, label="New Cases (Incidence)")
    bars_mort = ax.barh(y - h / 2, top10["mortality_cases"], height=h, color=TEAL, label="Deaths (Mortality)")

    max_x = float(top10["incidence_cases"].max())
    ax.set_xlim(0, max_x * 1.24)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, color=SLATE_DARK, fontweight="normal")
    ax.set_xlabel("Estimated Annual Cases / Deaths (Count)", color=SLATE_DARK, fontweight="bold")
    ax.xaxis.grid(True, linestyle="--", alpha=0.45, color="#CBD5E1")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for b, share in zip(bars_inc, top10["incidence_share_pct"]):
        w = b.get_width()
        ax.text(w + max_x * 0.012, b.get_y() + b.get_height() / 2, f"{int(w):,} ({share:.1f}%)",
                va="center", ha="left", fontsize=8.3, color=NAVY, fontweight="bold")
    for b in bars_mort:
        w = b.get_width()
        ax.text(w + max_x * 0.012, b.get_y() + b.get_height() / 2, f"{int(w):,}",
                va="center", ha="left", fontsize=8.0, color=TEAL)

    ax.legend(frameon=False, loc="lower right", fontsize=9.5)
    fig.suptitle("Egypt Top 10 Cancer Sites: Estimated Incidence vs. Mortality (Both Sexes)",
                 x=0.015, y=0.965, ha="left", fontsize=14, fontweight="bold", color=NAVY)
    ax.set_title(
        "Individual cancer sites only (aggregate row CAN_040 excluded; national total = 135,938 incidence / 80,244 mortality)",
        loc="left", fontsize=9.5, color=SLATE_MID, pad=10,
    )
    _add_footer(
        fig,
        "Source: IARC Global Cancer Observatory (GLOBOCAN 2024 v1.0, Egypt — National statistical estimates only; never disaggregated to governorates).",
    )
    fig.tight_layout(rect=[0.0, 0.04, 1.0, 0.92])
    out = FIGURES_DIR / "01_globocan_top10_incidence_mortality.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def plot_02_sex_and_mir(burden: pd.DataFrame, cancer: pd.DataFrame) -> Path:
    df = burden.merge(cancer[["cancer_id", "cancer_name_en", "icd10_code"]], on="cancer_id", how="inner")
    top5_m = df.loc[(df["sex_code"] == 1) & (~df["is_aggregate_row"])].sort_values("rank_incidence").head(5).iloc[::-1]
    top5_f = df.loc[(df["sex_code"] == 2) & (~df["is_aggregate_row"])].sort_values("rank_incidence").head(5).iloc[::-1]
    top10_mir = (
        df.loc[(df["sex_code"] == 0) & (~df["is_aggregate_row"]) & df["mir"].notna()]
        .sort_values("rank_mir")
        .head(10)
        .iloc[::-1]
    )

    fig = plt.figure(figsize=(14.0, 7.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.0, 1.15], hspace=0.45, wspace=0.38)
    ax_m = fig.add_subplot(gs[0, 0])
    ax_f = fig.add_subplot(gs[1, 0])
    ax_mir = fig.add_subplot(gs[:, 1])

    # Panel A1: Top 5 Males
    max_mf = max(float(top5_m["incidence_cases"].max()), float(top5_f["incidence_cases"].max()))
    bm = ax_m.barh([_short_cancer_name(n) for n in top5_m["cancer_name_en"]], top5_m["incidence_cases"], color=NAVY, height=0.6)
    ax_m.set_xlim(0, max_mf * 1.28)
    ax_m.set_title("A1. Top 5 Male Cancers — Incidence (Total: 66,699)", loc="left", fontsize=10.5, fontweight="bold", color=NAVY)
    ax_m.xaxis.grid(True, linestyle="--", alpha=0.4, color="#CBD5E1")
    ax_m.set_axisbelow(True)
    ax_m.spines["top"].set_visible(False)
    ax_m.spines["right"].set_visible(False)
    for b, sh in zip(bm, top5_m["incidence_share_pct"]):
        ax_m.text(b.get_width() + max_mf * 0.015, b.get_y() + b.get_height() / 2, f"{int(b.get_width()):,} ({sh:.1f}%)",
                  va="center", fontsize=8.2, color=NAVY, fontweight="bold")

    # Panel A2: Top 5 Females
    bf = ax_f.barh([_short_cancer_name(n) for n in top5_f["cancer_name_en"]], top5_f["incidence_cases"], color=TEAL, height=0.6)
    ax_f.set_xlim(0, max_mf * 1.28)
    ax_f.set_title("A2. Top 5 Female Cancers — Incidence (Total: 69,239)", loc="left", fontsize=10.5, fontweight="bold", color=TEAL)
    ax_f.set_xlabel("Estimated Annual New Cases (Count)", color=SLATE_DARK, fontweight="bold")
    ax_f.xaxis.grid(True, linestyle="--", alpha=0.4, color="#CBD5E1")
    ax_f.set_axisbelow(True)
    ax_f.spines["top"].set_visible(False)
    ax_f.spines["right"].set_visible(False)
    for b, sh in zip(bf, top5_f["incidence_share_pct"]):
        ax_f.text(b.get_width() + max_mf * 0.015, b.get_y() + b.get_height() / 2, f"{int(b.get_width()):,} ({sh:.1f}%)",
                  va="center", fontsize=8.2, color=TEAL, fontweight="bold")

    # Panel B: Top 10 Exploratory MIR (Both Sexes)
    mir_colors = [CORAL_RED if flg == "EXCEEDS_ONE_REVIEW" else (AMBER if v >= 0.85 else NAVY)
                  for v, flg in zip(top10_mir["mir"], top10_mir["mir_flag"])]
    bmir = ax_mir.barh([_short_cancer_name(n) for n in top10_mir["cancer_name_en"]], top10_mir["mir"], color=mir_colors, height=0.62)
    ax_mir.axvline(1.0, color=CORAL_RED, linestyle="--", linewidth=1.2, alpha=0.85)
    ax_mir.set_xlim(0, 1.56)
    ax_mir.set_title("B. Top 10 Sites by Exploratory MIR (Both Sexes)",
                     loc="left", fontsize=10.5, fontweight="bold", color=SLATE_DARK)
    ax_mir.set_xlabel("Exploratory Mortality-to-Incidence Ratio (MIR)", color=SLATE_DARK, fontweight="bold")
    ax_mir.xaxis.grid(True, linestyle="--", alpha=0.4, color="#CBD5E1")
    ax_mir.set_axisbelow(True)
    ax_mir.spines["top"].set_visible(False)
    ax_mir.spines["right"].set_visible(False)
    for b, (_, r) in zip(bmir, top10_mir.iterrows()):
        suffix = " [EXCEEDS_ONE_REVIEW]" if r["mir_flag"] == "EXCEEDS_ONE_REVIEW" else ""
        clr = CORAL_RED if r["mir_flag"] == "EXCEEDS_ONE_REVIEW" else SLATE_DARK
        ax_mir.text(b.get_width() + 0.015, b.get_y() + b.get_height() / 2, f"{r['mir']:.4f}{suffix}",
                    va="center", fontsize=8.0, color=clr, fontweight="bold" if suffix else "normal")

    legend_handles = [
        mpatches.Patch(color=CORAL_RED, label="MIR > 1.0 (EXCEEDS_ONE_REVIEW)"),
        mpatches.Patch(color=AMBER, label="High Exploratory MIR (>= 0.85)"),
        mpatches.Patch(color=NAVY, label="Other Top-10 MIR Sites"),
    ]
    ax_mir.legend(
        handles=legend_handles,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        loc="lower right",
        fontsize=7.8,
    )

    fig.suptitle("Sex-Disaggregated Incidence Profile & Exploratory Mortality-to-Incidence Ratio (Egypt, 2024)",
                 x=0.015, y=0.968, ha="left", fontsize=13.5, fontweight="bold", color=NAVY)
    _add_footer(
        fig,
        "Source: IARC GLOBOCAN 2024 v1.0 (Egypt, National). Caveat: MIR is an exploratory descriptive proxy ONLY — NOT direct patient survival or care quality (Rule 5). "
        "CAN_038 (Unspecified sites) exceeds 1.0 in modeled estimates due to ill-defined vital-registration deaths.",
        wrap_width=155,
    )
    fig.subplots_adjust(left=0.19, right=0.98, top=0.88, bottom=0.125)
    out = FIGURES_DIR / "02_globocan_sex_and_mir.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def plot_03_distance_by_gov(spatial: pd.DataFrame, gov: pd.DataFrame) -> Path:
    df = spatial.merge(gov[["gov_pcode", "governorate_en", "region_en"]], on="gov_pcode", how="inner")
    df = df.sort_values("pop_weighted_mean_dist_km", ascending=True).reset_index(drop=True)

    colors = [CORAL_RED if c == 0 else (AMBER if d > 30.0 else TEAL)
              for c, d in zip(df["centers_general_count"], df["pop_weighted_mean_dist_km"])]

    fig, ax = plt.subplots(figsize=(11.8, 8.8))
    labels = [
        f"{r['governorate_en']} ({int(r['centers_general_count'])} gen)"
        for _, r in df.iterrows()
    ]
    bars = ax.barh(labels, df["pop_weighted_mean_dist_km"], color=colors, height=0.72)

    ax.axvline(30.0, color=NAVY, linestyle="--", linewidth=1.1, alpha=0.8)
    ax.axvline(60.0, color=CORAL_RED, linestyle=":", linewidth=1.3, alpha=0.85)
    ax.text(31.5, 0.7, "30 km ref.", color=NAVY, fontsize=8.3, fontweight="bold")
    ax.text(61.5, 0.7, "60 km ref.", color=CORAL_RED, fontsize=8.3, fontweight="bold")

    max_x = float(df["pop_weighted_mean_dist_km"].max())
    nat_mean = float((df["worldpop_2025_pop"] * df["pop_weighted_mean_dist_km"]).sum() / df["worldpop_2025_pop"].sum())
    ax.set_xlim(0, max_x * 1.18)
    ax.set_xlabel("Population-Weighted Mean Straight-Line Distance to Nearest Active General Oncology Center (km)",
                  color=SLATE_DARK, fontweight="bold")
    ax.xaxis.grid(True, linestyle="--", alpha=0.4, color="#CBD5E1")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for b, (_, r) in zip(bars, df.iterrows()):
        w = b.get_width()
        ax.text(w + 2.5, b.get_y() + b.get_height() / 2,
                f"{w:.1f} km  (med {r['pop_weighted_median_dist_km']:.1f})",
                va="center", fontsize=8.0, color=SLATE_DARK)

    legend_handles = [
        mpatches.Patch(color=CORAL_RED, label="0 Local General Oncology Centers (7 governorates)"),
        mpatches.Patch(color=AMBER, label=">=1 Local Center, Mean Distance > 30 km"),
        mpatches.Patch(color=TEAL, label=">=1 Local Center, Mean Distance <= 30 km"),
    ]
    ax.legend(handles=legend_handles, frameon=False, loc="lower right", fontsize=8.8)

    fig.suptitle("Approximate Geographic Accessibility to General Adult Oncology Centers Across Egypt's 27 Governorates",
                 x=0.015, y=0.972, ha="left", fontsize=13.5, fontweight="bold", color=NAVY)
    ax.set_title(
        f"Primary general_adult cohort (25 active centers, EPSG:32636 Euclidean distance; national pop-weighted mean = {nat_mean:.2f} km)",
        loc="left", fontsize=9.3, color=SLATE_MID, pad=8,
    )
    _add_footer(
        fig,
        "Sources: WorldPop 2025 (1km Constrained), GADM v4.1 Admin 1, Curated Oncology Centers (2026). Straight-line distance is a lower-bound geographic accessibility proxy ONLY (NOT road travel time, wait time, or clinical quality).",
    )
    fig.tight_layout(rect=[0.0, 0.045, 1.0, 0.94])
    out = FIGURES_DIR / "03_spatial_access_distance_by_gov.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def plot_04_headcount_over60km(spatial: pd.DataFrame, gov: pd.DataFrame, centers: pd.DataFrame) -> Path:
    df = (
        spatial.merge(gov[["gov_pcode", "governorate_en", "region_en"]], on="gov_pcode", how="inner")
        .merge(
            centers[["facility_id", "name_en", "gov_pcode"]].rename(
                columns={"facility_id": "dominant_nearest_facility_id", "name_en": "dom_fac_name", "gov_pcode": "dom_fac_gov"}
            ),
            on="dominant_nearest_facility_id",
            how="left",
        )
        .merge(
            gov[["gov_pcode", "governorate_en"]].rename(
                columns={"gov_pcode": "dom_fac_gov", "governorate_en": "dom_fac_gov_en"}
            ),
            on="dom_fac_gov",
            how="left",
        )
    )
    top10 = df.sort_values("pop_over_60km", ascending=False).head(10).iloc[::-1].copy()

    colors = [CORAL_RED if c == 0 else NAVY for c in top10["centers_general_count"]]
    fig, ax = plt.subplots(figsize=(12.2, 6.8))
    labels = [
        f"{r['governorate_en']} ({r['region_en']})"
        for _, r in top10.iterrows()
    ]
    bars = ax.barh(labels, top10["pop_over_60km"] / 1000.0, color=colors, height=0.65)

    max_x = float((top10["pop_over_60km"] / 1000.0).max())
    nat_over60 = float(df["pop_over_60km"].sum())
    nat_over60_pct = (nat_over60 / float(df["worldpop_2025_pop"].sum())) * 100.0
    ax.set_xlim(0, max_x * 1.48)
    ax.set_xlabel("Estimated Residents Living > 60 km Straight-Line from Nearest General Oncology Center (Thousands)",
                  color=SLATE_DARK, fontweight="bold")
    ax.xaxis.grid(True, linestyle="--", alpha=0.4, color="#CBD5E1")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for b, (_, r) in zip(bars, top10.iterrows()):
        w = b.get_width()
        rel_tag = (
            f"Nearest: {r['dominant_nearest_facility_id']} ({r['dom_fac_gov_en']})"
            if r["is_cross_governorate_dominant"]
            else f"Local: {r['dominant_nearest_facility_id']}"
        )
        ax.text(
            w + max_x * 0.015,
            b.get_y() + b.get_height() / 2,
            f"{int(round(r['pop_over_60km'])):,} ({r['pct_pop_over_60km']:.1f}%) — {rel_tag}",
            va="center",
            fontsize=8.2,
            color=SLATE_DARK,
        )

    legend_handles = [
        mpatches.Patch(color=CORAL_RED, label="0 Local General Oncology Centers (Cross-Governorate Reliance)"),
        mpatches.Patch(color=NAVY, label=">=1 Local General Center (Large Geographic Footprint)"),
    ]
    ax.legend(handles=legend_handles, frameon=False, loc="lower right", fontsize=8.8)

    fig.suptitle("Top 10 Governorates by Estimated Residents Living > 60 km from Nearest General Oncology Center",
                 x=0.015, y=0.965, ha="left", fontsize=13.4, fontweight="bold", color=NAVY)
    ax.set_title(
        f"National total > 60 km = {int(round(nat_over60)):,} residents ({nat_over60_pct:.2f}%); annotations highlight dominant nearest facility & cross-governorate reliance",
        loc="left", fontsize=9.3, color=SLATE_MID, pad=10,
    )
    _add_footer(
        fig,
        "Sources: WorldPop 2025 (1km Constrained), GADM v4.1 Admin 1, Curated Oncology Centers (EPSG:32636 Euclidean distance — approximate geographic proximity proxy ONLY, not road travel time or clinical quality).",
    )
    fig.tight_layout(rect=[0.0, 0.055, 1.0, 0.93])
    out = FIGURES_DIR / "04_spatial_access_headcount_over60km.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def plot_05_registry_coverage_map(gov: pd.DataFrame) -> Path:
    utm = gpd.read_file(PROCESSED_DIR / "egypt_governorates_utm36n.gpkg")[["gov_pcode", "geometry"]]
    gdf = utm.merge(gov[["gov_pcode", "governorate_en", "registry_coverage_status"]], on="gov_pcode", how="inner")

    fig, ax = plt.subplots(figsize=(9.5, 9.2))
    uncovered = gdf.loc[gdf["registry_coverage_status"] == "No_Published_Registry_Data"]
    covered = gdf.loc[gdf["registry_coverage_status"] == "Published_5Gov_Registry"]

    uncovered.plot(ax=ax, color=NO_DATA_GRAY, edgecolor="#FFFFFF", linewidth=0.9)
    covered.plot(ax=ax, color=TEAL, edgecolor=NAVY, linewidth=1.2)

    # Label the 5 covered governorates cleanly using representative points
    label_offsets = {
        "EG-BH": (-65000, 10000),
        "EG-DT": (35000, 38000),
        "EG-MN": (-120000, 0),
        "EG-SHG": (55000, -15000),
        "EG-LX": (65000, 10000),
    }
    for _, r in covered.iterrows():
        pt = r.geometry.representative_point()
        dx, dy = label_offsets.get(r["gov_pcode"], (0, 0))
        ax.annotate(
            r["governorate_en"],
            xy=(pt.x, pt.y),
            xytext=(pt.x + dx, pt.y + dy),
            fontsize=9.2,
            fontweight="bold",
            color=NAVY,
            ha="center",
            bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFFFFF", edgecolor=TEAL, alpha=0.92),
            arrowprops=dict(arrowstyle="-", color=NAVY, lw=0.8),
        )

    ax.set_axis_off()
    legend_handles = [
        mpatches.Patch(facecolor=TEAL, edgecolor=NAVY, label="Published 5-Governorate Registry Scope (2022–2024: Beheira, Damietta, Minya, Sohag, Luxor)"),
        mpatches.Patch(facecolor=NO_DATA_GRAY, edgecolor="#94A3B8", label="No Published Registry Data (22 Governorates — Strictly NULL, Never 0)"),
    ]
    ax.legend(handles=legend_handles, loc="lower left", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=8.6)

    fig.suptitle("Egypt National Cancer Registry Geographic Coverage (2022–2024 Scope)",
                 x=0.02, y=0.965, ha="left", fontsize=14, fontweight="bold", color=NAVY)
    ax.set_title(
        "COVERAGE_ONLY mode: 5 published-scope governorates vs. 22 uncovered governorates (zero extrapolation across borders)",
        loc="left", fontsize=9.4, color=SLATE_MID, pad=8,
    )
    _add_footer(
        fig,
        "Sources: Egypt National Cancer Registry Program (5-governorate published scope), GADM v4.1 Admin 1 (EPSG:32636). "
        "Strict Rule 2 separation: uncovered governorates are labeled 'No Published Registry Data' (NULL), never 0, and national GLOBOCAN estimates are never disaggregated here.",
        wrap_width=105,
    )
    fig.tight_layout(rect=[0.0, 0.06, 1.0, 0.93])
    out = FIGURES_DIR / "05_registry_coverage_map.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def plot_06_oncology_access_choropleth(spatial: pd.DataFrame, gov: pd.DataFrame, centers: pd.DataFrame) -> Path:
    utm = gpd.read_file(PROCESSED_DIR / "egypt_governorates_utm36n.gpkg")[["gov_pcode", "geometry"]]
    gdf = utm.merge(gov[["gov_pcode", "governorate_en"]], on="gov_pcode", how="inner").merge(
        spatial[["gov_pcode", "pop_weighted_mean_dist_km", "centers_general_count"]], on="gov_pcode", how="inner"
    )

    # Custom sequential palette: light mint/teal (close) -> slate/navy -> amber -> coral red (very far)
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "egypt_access",
        ["#CCFBF1", "#5EEAD4", "#0D9488", "#1E3A5F", "#D97706", "#DC2626"],
    )
    norm = mcolors.Normalize(vmin=0, vmax=260)

    fig, ax = plt.subplots(figsize=(10.5, 9.5))
    gdf.plot(
        column="pop_weighted_mean_dist_km",
        cmap=cmap,
        norm=norm,
        linewidth=0.8,
        edgecolor="#FFFFFF",
        ax=ax,
    )

    # Overlay 28 verified oncology centers styled by patient_scope
    gen_pts = centers.loc[centers["patient_scope"].isin(["All", "Adults"])]
    brs_pts = centers.loc[centers["patient_scope"] == "Women_Breast"]
    ped_pts = centers.loc[centers["patient_scope"] == "Pediatric"]

    ax.scatter(gen_pts["x_utm36n"], gen_pts["y_utm36n"], s=58, c=NAVY, edgecolors="#FFFFFF", linewidths=1.1, zorder=5)
    ax.scatter(brs_pts["x_utm36n"], brs_pts["y_utm36n"], s=72, marker="D", c="#EC4899", edgecolors="#FFFFFF", linewidths=1.0, zorder=6)
    ax.scatter(ped_pts["x_utm36n"], ped_pts["y_utm36n"], s=110, marker="*", c="#FACC15", edgecolors=NAVY, linewidths=0.8, zorder=7)

    # Annotate key underserved Frontier/Canal governorates
    callout_codes = ["EG-JS", "EG-MT", "EG-BA", "EG-SIN", "EG-SUZ", "EG-WAD"]
    for _, r in gdf.loc[gdf["gov_pcode"].isin(callout_codes)].iterrows():
        pt = r.geometry.representative_point()
        ax.text(
            pt.x,
            pt.y,
            f"{r['governorate_en']}\n{r['pop_weighted_mean_dist_km']:.0f} km",
            fontsize=7.8,
            fontweight="bold",
            color="#0F172A",
            ha="center",
            va="center",
            bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFFFFF", edgecolor="#CBD5E1", alpha=0.85),
            zorder=8,
        )

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=ax, fraction=0.032, pad=0.02, shrink=0.72)
    cbar.set_label("Pop-Weighted Mean Straight-Line Distance (km — General Adult Cohort)", fontsize=9.2, color=SLATE_DARK)

    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=NAVY, markeredgecolor="#FFFFFF", markersize=8,
               label=f"General / Adult Oncology Centers ({len(gen_pts)})"),
        Line2D([0], [0], marker="D", color="w", markerfacecolor="#EC4899", markeredgecolor="#FFFFFF", markersize=7.5,
               label=f"Women / Breast Oncology Centers ({len(brs_pts)} — Baheya)"),
        Line2D([0], [0], marker="*", color="w", markerfacecolor="#FACC15", markeredgecolor=NAVY, markersize=11,
               label=f"Pediatric Oncology Center ({len(ped_pts)} — 57357)"),
    ]
    ax.legend(handles=legend_handles, loc="lower left", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=8.5)
    ax.set_axis_off()

    nat_mean = float((spatial["worldpop_2025_pop"] * spatial["pop_weighted_mean_dist_km"]).sum() / spatial["worldpop_2025_pop"].sum())
    fig.suptitle("Egypt Oncology Center Spatial Accessibility Map (27 Governorates & 28 Verified Facilities)",
                 x=0.02, y=0.968, ha="left", fontsize=13.8, fontweight="bold", color=NAVY)
    ax.set_title(
        f"Shaded by population-weighted mean Euclidean distance (EPSG:32636) to nearest General/Adult center; national mean = {nat_mean:.2f} km",
        loc="left", fontsize=9.3, color=SLATE_MID, pad=8,
    )
    _add_footer(
        fig,
        "Sources: WorldPop 2025 (1km Constrained), GADM v4.1 Admin 1, Curated Oncology Centers (OSM/Wikidata/Google Maps). "
        "Straight-line distance is a lower-bound geographic accessibility proxy ONLY (not road travel time, wait time, or clinical quality).",
        wrap_width=116,
    )
    fig.tight_layout(rect=[0.0, 0.06, 1.0, 0.935])
    out = FIGURES_DIR / "06_egypt_oncology_access_choropleth.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def build_interactive_html_map(centers: pd.DataFrame) -> Path:
    geojson_path = PROCESSED_DIR / "egypt_spatial_access_map.geojson"
    if not geojson_path.is_file():
        raise FileNotFoundError(f"FAIL LOUD: Missing {geojson_path}")

    gj = json.loads(geojson_path.read_text(encoding="utf-8"))
    # Enrich formatted strings cleanly for crisp Folium hover tooltips
    for feat in gj["features"]:
        props = feat["properties"]
        pop_val = float(props.get("worldpop_2025_pop") or 0)
        props["worldpop_2025_pop_fmt"] = f"{pop_val:,.0f}"
        props["mean_dist_fmt"] = f"{float(props.get('pop_weighted_mean_dist_km') or 0):.2f} km"
        props["pct_over_60_fmt"] = f"{float(props.get('pct_pop_over_60km') or 0):.1f}%"

    # Clean CartoDB Positron light basemap via direct tile URL (zero API-key warning, sharp choropleth contrast)
    m = folium.Map(location=[26.8, 30.8], zoom_start=6, tiles=None, control_scale=True)
    folium.TileLayer(
        tiles="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
        attr=(
            "&copy; OpenStreetMap contributors &copy; CARTO | "
            "Approximate geographic accessibility (EPSG:32636 Euclidean lower bound)"
        ),
        name="CartoDB Positron (Light)",
        control=False,
    ).add_to(m)

    # Compact colormap legend with short title so nothing clips on the right edge
    cmap = folium.LinearColormap(
        colors=["#CCFBF1", "#0D9488", "#1E3A5F", "#D97706", "#DC2626"],
        vmin=0,
        vmax=260,
        caption="Mean Distance to Center (km)",
    )
    cmap.width = 290
    cmap.add_to(m)

    def _style_fn(feature: dict[str, Any]) -> dict[str, Any]:
        val = float(feature["properties"].get("pop_weighted_mean_dist_km") or 0)
        return {
            "fillColor": cmap(min(val, 260.0)),
            "color": "#FFFFFF",
            "weight": 1.3,
            "fillOpacity": 0.76,
        }

    def _highlight_fn(_: dict[str, Any]) -> dict[str, Any]:
        return {"weight": 2.6, "color": NAVY, "fillOpacity": 0.88}

    folium.GeoJson(
        gj,
        name="Governorate Accessibility Choropleth (27 Governorates)",
        style_function=_style_fn,
        highlight_function=_highlight_fn,
        tooltip=GeoJsonTooltip(
            fields=[
                "governorate_en",
                "governorate_ar",
                "worldpop_2025_pop_fmt",
                "centers_general_count",
                "mean_dist_fmt",
                "pct_over_60_fmt",
                "dominant_nearest_facility_en",
            ],
            aliases=[
                "Governorate:",
                "المحافظة:",
                "Population (2025):",
                "Local General Centers:",
                "Mean Distance:",
                "Residents > 60 km:",
                "Nearest Primary Center:",
            ],
            localize=True,
            sticky=False,
        ),
    ).add_to(m)

    # Toggleable marker layers by patient_scope with high-contrast circular markers & clean popups
    gen_df = centers.loc[centers["patient_scope"].isin(["All", "Adults"])]
    brs_df = centers.loc[centers["patient_scope"] == "Women_Breast"]
    ped_df = centers.loc[centers["patient_scope"] == "Pediatric"]

    fg_gen = folium.FeatureGroup(name=f"General/Adult Centers ({len(gen_df)})", show=True)
    fg_brs = folium.FeatureGroup(name=f"Women_Breast Centers ({len(brs_df)})", show=True)
    fg_ped = folium.FeatureGroup(name=f"Pediatric Center ({len(ped_df)})", show=True)

    aff_clean = {
        "MOHP_SMC": "MOHP Specialized Centers",
        "University": "University Hospital",
        "NGO": "Non-Profit / Charity",
        "MOHP_GOTHI": "Teaching Hospitals (GOTHI)",
        "UHI": "Universal Health Insurance",
        "Private": "Private Center",
    }
    scope_clean = {
        "All": "All Patients (General)",
        "Adults": "Adults Oncology",
        "Women_Breast": "Women's Breast Cancer",
        "Pediatric": "Pediatric Oncology",
    }

    def _add_markers(df_sub: pd.DataFrame, fg: folium.FeatureGroup, fill_color: str, radius: int) -> None:
        for _, r in df_sub.iterrows():
            aff_lbl = aff_clean.get(str(r["affiliation"]), str(r["affiliation"]))
            scp_lbl = scope_clean.get(str(r["patient_scope"]), str(r["patient_scope"]))
            popup_html = (
                "<div style='font-family:Segoe UI,Arial,sans-serif;font-size:12px;line-height:1.45;color:#1E293B;'>"
                f"<div style='font-weight:700;color:{NAVY};font-size:13px;'>{r['name_en']}</div>"
                f"<div style='color:#475569;margin-bottom:4px;'>{r['name_ar']}</div>"
                f"<div><b>Type:</b> {aff_lbl}</div>"
                f"<div><b>Focus:</b> {scp_lbl}</div>"
                f"<div><a href='{r['source_url']}' target='_blank' style='color:{TEAL};'>Verify Source Pin</a></div>"
                "</div>"
            )
            folium.CircleMarker(
                location=[float(r["latitude"]), float(r["longitude"])],
                radius=radius,
                color="#FFFFFF",
                weight=1.8,
                fill=True,
                fill_color=fill_color,
                fill_opacity=0.96,
                popup=folium.Popup(popup_html, max_width=290),
                tooltip=f"{r['name_en']} ({scp_lbl})",
            ).add_to(fg)

    _add_markers(gen_df, fg_gen, NAVY, 6)
    _add_markers(brs_df, fg_brs, "#DB2777", 7)
    _add_markers(ped_df, fg_ped, AMBER, 8)

    fg_gen.add_to(m)
    fg_brs.add_to(m)
    fg_ped.add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)

    # Tighten viewport cleanly around Egypt's bounding box (zero floating box overlapping scale bar)
    m.fit_bounds([[22.0, 24.7], [31.7, 36.9]])

    out = FIGURES_DIR / "egypt_oncology_access_interactive.html"
    m.save(str(out))
    return out


def run() -> dict[str, Any]:
    _apply_corporate_rc()
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    gov = pd.read_parquet(MART_DIR / "dim_governorate.parquet")
    cancer = pd.read_parquet(MART_DIR / "dim_cancer_type.parquet")
    burden = pd.read_parquet(MART_DIR / "fact_cancer_burden.parquet")
    spatial = pd.read_parquet(MART_DIR / "fact_spatial_access.parquet")
    centers = pd.read_parquet(MART_DIR / "fact_oncology_centers.parquet")

    generated: list[Path] = [
        plot_01_top10_incidence_mortality(burden, cancer),
        plot_02_sex_and_mir(burden, cancer),
        plot_03_distance_by_gov(spatial, gov),
        plot_04_headcount_over60km(spatial, gov, centers),
        plot_05_registry_coverage_map(gov),
        plot_06_oncology_access_choropleth(spatial, gov, centers),
        build_interactive_html_map(centers),
    ]

    summary = [
        {
            "file": p.relative_to(PROJECT_ROOT).as_posix(),
            "size_kb": round(p.stat().st_size / 1024.0, 2),
        }
        for p in generated
    ]
    print(f"[Task 05 / Visuals] Generated {len(generated)} deliverables in {FIGURES_DIR.relative_to(PROJECT_ROOT).as_posix()}/")
    return {"files": summary}


if __name__ == "__main__":
    run()
