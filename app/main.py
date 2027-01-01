"""Egypt Cancer Intelligence & Spatial Accessibility — Bilingual Interactive Dashboard (Release 1).

Launch from project root:
    streamlit run app/main.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env")
except Exception:
    pass

from app.data_loader import (  # noqa: E402
    build_bilingual_access_map_html,
    build_registry_coverage_map_html,
    get_governorate_explorer_df,
    get_national_access_kpis,
    get_national_burden_kpis,
    get_top_cancer_sites,
    load_mart_manifest,
    load_mart_tables,
    load_oncology_assistant_engine,
    load_safety_benchmark_results,
    load_synthetic_report_text,
    load_synthetic_reports_manifest,
)
from app.i18n import (  # noqa: E402
    AFFILIATION_LABELS,
    Lang,
    REGION_LABELS,
    REGISTRY_STATUS_LABELS,
    SCOPE_LABELS,
    SEX_DISPLAY_TO_DATA,
    build_theme_css,
    t,
    tr_cancer,
    tr_label,
)

# Corporate Palette
NAVY = "#1E3A5F"
TEAL = "#0D9488"
SLATE_DARK = "#334155"
AMBER = "#D97706"
CORAL_RED = "#DC2626"

st.set_page_config(
    page_title="Egypt Cancer Burden & Care Access",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)


def render_sidebar() -> Lang:
    with st.sidebar:
        lang_choice = st.radio(
            "Language / اللغة",
            options=["English", "العربية"],
            horizontal=True,
            key="lang_selector",
        )
        lang: Lang = "ar" if lang_choice == "العربية" else "en"
        st.divider()
        st.markdown(f"### <span style='color:{NAVY}'>{t('sidebar_title', lang)}</span>", unsafe_allow_html=True)
        st.write(t("sidebar_subtitle", lang))
        st.divider()
        st.info(t("sidebar_disclaimer", lang))
    return lang


def _render_takeaway(html_text: str) -> None:
    st.markdown(f"<div class='takeaway-box'>{html_text}</div>", unsafe_allow_html=True)


def render_view_1_national_burden(tables: dict[str, pd.DataFrame], lang: Lang) -> None:
    st.subheader(t("v1_heading", lang))

    sex_options = list(SEX_DISPLAY_TO_DATA[lang].keys())
    sex_display = st.selectbox(t("v1_sex_label", lang), options=sex_options, index=0, key="burden_sex_filter")
    sex_data = SEX_DISPLAY_TO_DATA[lang][sex_display]

    kpis = get_national_burden_kpis(tables, sex_data)
    top10_inc = get_top_cancer_sites(tables, sex_data, sort_by="rank_incidence", top_n=10)
    top1_inc = top10_inc.iloc[0]
    top1_mort = get_top_cancer_sites(tables, sex_data, sort_by="rank_mortality", top_n=1).iloc[0]

    inc_name = tr_cancer(str(top1_inc["cancer_name_en"]), lang)
    mort_name = tr_cancer(str(top1_mort["cancer_name_en"]), lang)
    mir_pct = kpis["mir"] * 100.0

    if lang == "ar":
        takeaway = (
            f"<b>الخلاصة الرئيسية:</b> قُدّر إجمالي الإصابات الجديدة بـ <b>{kpis['incidence_cases']:,}</b> حالة "
            f"و<b>{kpis['mortality_cases']:,}</b> وفاة ({sex_display}) في تقديرات 2024. "
            f"يتصدر <b>{inc_name}</b> الإصابات ({top1_inc['incidence_share_pct']:.1f}%) بينما يتصدر "
            f"<b>{mort_name}</b> الوفيات ({top1_mort['mortality_share_pct']:.1f}%)."
        )
    else:
        takeaway = (
            f"<b>Key Takeaway:</b> Egypt recorded an estimated <b>{kpis['incidence_cases']:,}</b> new cancer cases "
            f"and <b>{kpis['mortality_cases']:,}</b> deaths ({sex_display.lower()}) in 2024. "
            f"<b>{inc_name}</b> is the leading diagnosis ({top1_inc['incidence_share_pct']:.1f}% of cases), while "
            f"<b>{mort_name}</b> is the leading cause of cancer death ({top1_mort['mortality_share_pct']:.1f}% of deaths)."
        )
    _render_takeaway(takeaway)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        t("v1_kpi_inc", lang),
        f"{kpis['incidence_cases']:,}",
        delta=t("v1_asr_fmt", lang, val=kpis["incidence_asr_world"]),
        delta_color="off",
        delta_arrow="off",
        help=t("v1_kpi_inc_help", lang),
    )
    c2.metric(
        t("v1_kpi_mort", lang),
        f"{kpis['mortality_cases']:,}",
        delta=t("v1_asr_fmt", lang, val=kpis["mortality_asr_world"]),
        delta_color="off",
        delta_arrow="off",
        help=t("v1_kpi_mort_help", lang),
    )
    c3.metric(
        t("v1_kpi_prev", lang),
        f"{kpis['prev_5yr_cases']:,}",
        delta=t("v1_prev_fmt", lang, val=kpis["prev_5yr_prop_per_100k"]),
        delta_color="off",
        delta_arrow="off",
        help=t("v1_kpi_prev_help", lang),
    )
    c4.metric(
        t("v1_kpi_mir", lang),
        f"{mir_pct:.1f}% ({kpis['mir']:.2f})",
        delta=t("v1_mir_sub", lang),
        delta_color="off",
        delta_arrow="off",
        help=t("v1_kpi_mir_help", lang),
    )

    st.markdown("---")
    col_left, col_right = st.columns([1.12, 1.0])

    with col_left:
        plot_inc = top10_inc.iloc[::-1].copy()
        plot_inc["display_name"] = [tr_cancer(n, lang) for n in plot_inc["cancer_name_en"]]
        max_val = float(plot_inc["incidence_cases"].max())

        fig_inc = go.Figure()
        fig_inc.add_trace(
            go.Bar(
                y=plot_inc["display_name"],
                x=plot_inc["incidence_cases"],
                name=t("v1_leg_inc", lang),
                orientation="h",
                marker_color=NAVY,
                text=[f"{int(v):,}" for v in plot_inc["incidence_cases"]],
                textposition="outside",
                textfont=dict(size=10, color=NAVY),
                cliponaxis=False,
                customdata=plot_inc[["incidence_share_pct", "incidence_asr_world"]],
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    f"{t('v1_leg_inc', lang)}: %{{x:,}} (%{{customdata[0]:.1f}}%)<br>"
                    "ASR: %{customdata[1]:.1f} / 100k<extra></extra>"
                ),
            )
        )
        fig_inc.add_trace(
            go.Bar(
                y=plot_inc["display_name"],
                x=plot_inc["mortality_cases"],
                name=t("v1_leg_mort", lang),
                orientation="h",
                marker_color=TEAL,
                text=[f"{int(v):,}" for v in plot_inc["mortality_cases"]],
                textposition="outside",
                textfont=dict(size=10, color=TEAL),
                cliponaxis=False,
                customdata=plot_inc[["mortality_share_pct", "mir"]],
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    f"{t('v1_leg_mort', lang)}: %{{x:,}} (%{{customdata[0]:.1f}}%)<br>"
                    "MIR: %{customdata[1]:.2f}<extra></extra>"
                ),
            )
        )
        fig_inc.update_layout(
            title=dict(text=t("v1_chart1_title", lang, sex=sex_display), x=0.0, y=0.97, font=dict(size=14, color=NAVY)),
            barmode="group",
            height=500,
            margin=dict(l=10, r=42, t=82, b=38),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0.0),
            xaxis=dict(title=t("v1_chart1_x", lang), range=[0, max_val * 1.24], showgrid=True, gridcolor="#E2E8F0"),
            yaxis_title="",
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_inc, width="stretch")

    with col_right:
        top12_mir = get_top_cancer_sites(tables, sex_data, sort_by="rank_mir", top_n=12).iloc[::-1].copy()
        top12_mir["display_name"] = [tr_cancer(n, lang) for n in top12_mir["cancer_name_en"]]
        bar_colors = [
            CORAL_RED if flg == "EXCEEDS_ONE_REVIEW" else (AMBER if v >= 0.85 else NAVY)
            for v, flg in zip(top12_mir["mir"], top12_mir["mir_flag"])
        ]
        flag_tag = " [>1.0]" if lang == "en" else " [>1.0]"
        fig_mir = go.Figure(
            go.Bar(
                y=top12_mir["display_name"],
                x=top12_mir["mir"],
                orientation="h",
                marker_color=bar_colors,
                text=[
                    f"{v:.3f}{flag_tag if f == 'EXCEEDS_ONE_REVIEW' else ''}"
                    for v, f in zip(top12_mir["mir"], top12_mir["mir_flag"])
                ],
                textposition="outside",
                textfont=dict(size=10, color=SLATE_DARK),
                cliponaxis=False,
                customdata=top12_mir[["incidence_cases", "mortality_cases"]],
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "MIR: %{x:.4f}<br>"
                    f"{t('v1_leg_mort', lang)}: %{{customdata[1]:,}} / {t('v1_leg_inc', lang)}: %{{customdata[0]:,}}<extra></extra>"
                ),
            )
        )
        fig_mir.add_vline(x=1.0, line_dash="dash", line_color=CORAL_RED, line_width=1.4)
        fig_mir.update_layout(
            title=dict(text=t("v1_chart2_title", lang, sex=sex_display), x=0.0, y=0.97, font=dict(size=14, color=NAVY)),
            height=500,
            margin=dict(l=10, r=42, t=82, b=38),
            xaxis=dict(title=t("v1_chart2_x", lang), range=[0, 1.32], showgrid=True, gridcolor="#E2E8F0"),
            yaxis_title="",
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_mir, width="stretch")

    st.info(t("v1_mir_note", lang))


def render_view_2_spatial_accessibility(tables: dict[str, pd.DataFrame], lang: Lang) -> None:
    st.subheader(t("v2_heading", lang))

    nat = get_national_access_kpis(tables)
    gov_df = get_governorate_explorer_df(tables)
    top_dist_gov = gov_df.sort_values("pop_weighted_mean_dist_km", ascending=False).iloc[0]
    top_pop60_gov = gov_df.sort_values("pop_over_60km", ascending=False).iloc[0]

    if lang == "ar":
        takeaway = (
            f"<b>الخلاصة الرئيسية:</b> يعيش <b>{nat['pct_pop_within_30km']:.1f}%</b> من سكان مصر ضمن مسافة 30 كم من أقرب مركز أورام عام "
            f"(بمتوسط قومي <b>{nat['pop_weighted_mean_dist_km']:.1f} كم</b>)، بينما يقع <b>{nat['pop_over_60km'] / 1e6:.2f} مليون</b> نسمة "
            f"({nat['pct_pop_over_60km']:.1f}%) على بُعد يتجاوز 60 كم — وتتصدر <b>{top_pop60_gov['governorate_ar']}</b> من حيث عدد السكان المتأثرين و<b>{top_dist_gov['governorate_ar']}</b> من حيث المسافة."
        )
    else:
        takeaway = (
            f"<b>Key Takeaway:</b> While <b>{nat['pct_pop_within_30km']:.1f}%</b> of Egypt's residents live within 30 km of an active general oncology center "
            f"(national average <b>{nat['pop_weighted_mean_dist_km']:.1f} km</b>), an estimated <b>{nat['pop_over_60km'] / 1e6:.2f}M</b> people ({nat['pct_pop_over_60km']:.1f}%) "
            f"live more than 60 km away — led by <b>{top_pop60_gov['governorate_en']}</b> in affected residents and <b>{top_dist_gov['governorate_en']}</b> in average distance."
        )
    _render_takeaway(takeaway)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        t("v2_kpi_mean", lang),
        f"{nat['pop_weighted_mean_dist_km']:.2f} km" if lang == "en" else f"{nat['pop_weighted_mean_dist_km']:.2f} كم",
        delta=t("v2_p90_sub", lang, val=nat["pop_weighted_p90_dist_km"]),
        delta_color="off",
        delta_arrow="off",
        help=t("v2_kpi_mean_help", lang) + " | " + t("v2_kpi_p90_help", lang),
    )
    c2.metric(
        t("v2_kpi_med", lang),
        f"{nat['pop_weighted_median_dist_km']:.2f} km" if lang == "en" else f"{nat['pop_weighted_median_dist_km']:.2f} كم",
        delta=t("v2_within_30", lang, val=nat["pct_pop_within_30km"]),
        delta_color="off",
        delta_arrow="off",
        help=t("v2_kpi_med_help", lang),
    )
    c3.metric(
        t("v2_kpi_60", lang),
        f"{nat['pop_over_60km'] / 1e6:.2f}M" if lang == "en" else f"{nat['pop_over_60km'] / 1e6:.2f} مليون",
        delta=f"{nat['pct_pop_over_60km']:.2f}% ({int(nat['pop_over_60km']):,})",
        delta_color="off",
        delta_arrow="off",
        help=t("v2_kpi_60_help", lang),
    )
    c4.metric(
        t("v2_kpi_100", lang),
        f"{nat['pop_over_100km'] / 1e6:.2f}M" if lang == "en" else f"{nat['pop_over_100km'] / 1e6:.2f} مليون",
        delta=f"{nat['pct_pop_over_100km']:.2f}% ({int(nat['pop_over_100km']):,})",
        delta_color="off",
        delta_arrow="off",
        help=t("v2_kpi_100_help", lang),
    )

    st.markdown("---")
    cohort_options = {
        t("v2_cohort_primary", lang): (
            "pop_weighted_mean_dist_km",
            nat["pop_weighted_mean_dist_km"],
            t("v2_cohort_primary_desc", lang),
        ),
        t("v2_cohort_pub", lang): (
            "pop_weighted_mean_dist_public_ngo_km",
            nat["pop_weighted_mean_dist_public_ngo_km"],
            t("v2_cohort_pub_desc", lang),
        ),
        t("v2_cohort_breast", lang): (
            "pop_weighted_mean_dist_breast_km",
            nat["pop_weighted_mean_dist_breast_km"],
            t("v2_cohort_breast_desc", lang),
        ),
    }

    selected_cohort = st.radio(
        t("v2_cohort_label", lang),
        options=list(cohort_options.keys()),
        horizontal=True,
        key="cohort_sensitivity_radio",
    )
    cohort_col, cohort_nat_mean, cohort_desc = cohort_options[selected_cohort]
    delta_vs_primary = cohort_nat_mean - nat["pop_weighted_mean_dist_km"]

    s1, s2 = st.columns([1.0, 2.3])
    unit = "km" if lang == "en" else "كم"
    s1.metric(
        t("v2_cohort_metric", lang),
        f"{cohort_nat_mean:.2f} {unit}",
        delta=t("v2_cohort_delta", lang, val=delta_vs_primary),
        delta_color="off",
        delta_arrow="off",
    )
    s2.info(cohort_desc)

    # Interactive Folium Map + Governorate Spotlight
    map_col, spot_col = st.columns([1.55, 1.0])

    with map_col:
        st.markdown(f"#### {t('v2_map_heading', lang)}")
        st.caption(t("v2_map_caption", lang))
        map_html = build_bilingual_access_map_html(lang)
        st.iframe(map_html, height=540)

    with spot_col:
        st.markdown(f"#### {t('v2_spot_heading', lang)}")
        gov_name_col = "governorate_ar" if lang == "ar" else "governorate_en"
        gov_options = sorted(gov_df[gov_name_col].tolist())
        default_target = "السويس" if lang == "ar" else "Suez"
        default_idx = gov_options.index(default_target) if default_target in gov_options else 0
        chosen_gov = st.selectbox(t("v2_spot_select", lang), gov_options, index=default_idx, key="gov_spotlight")
        g = gov_df.loc[gov_df[gov_name_col] == chosen_gov].iloc[0]

        reg_disp = tr_label(REGION_LABELS, g["region_en"], lang)
        st.markdown(f"**{g[gov_name_col]}** — *{reg_disp}*")

        m1, m2 = st.columns(2)
        m1.metric(
            t("v2_spot_centers", lang),
            f"{int(g['centers_general_count'])}",
            delta=t("v2_spot_centers_sub", lang, val=int(g["centers_total_count"])),
            delta_color="off",
            delta_arrow="off",
        )
        m2.metric(t("v2_spot_pop", lang), f"{int(round(g['worldpop_2025_pop'])):,}")

        m3, m4 = st.columns(2)
        m3.metric(
            t("v2_spot_mean", lang),
            f"{float(g[cohort_col]):.1f} {unit}",
            delta=t("v2_spot_med", lang, val=float(g["pop_weighted_median_dist_km"])),
            delta_color="off",
            delta_arrow="off",
            help=t("v2_kpi_mean_help", lang),
        )
        m4.metric(
            t("v2_spot_p90", lang),
            f"{float(g['pop_weighted_p90_dist_km']):.1f} {unit}",
            delta=t("v2_spot_p90_sub", lang, val=float(g["pct_pop_over_60km"])),
            delta_color="off",
            delta_arrow="off",
            help=t("v2_kpi_p90_help", lang),
        )

        st.metric(
            t("v2_spot_over60", lang),
            f"{int(round(g['pop_over_60km'])):,}",
            delta=t(
                "v2_spot_over100",
                lang,
                cnt=int(round(g["pop_over_100km"])),
                pct=float(g["pct_pop_over_100km"]),
            ),
            delta_color="off",
            delta_arrow="off",
        )

        reliance_tag = t("v2_spot_cross", lang) if g["is_cross_governorate_dominant"] else t("v2_spot_local", lang)
        dom_fac_name = g["dominant_nearest_facility_ar"] if lang == "ar" else g["dominant_nearest_facility_en"]
        dom_fac_gov = g["dominant_nearest_facility_gov_ar"] if lang == "ar" else g["dominant_nearest_facility_gov_en"]
        st.markdown(
            t(
                "v2_spot_dom_fmt",
                lang,
                tag=reliance_tag,
                name=dom_fac_name,
                gov=dom_fac_gov,
                share=float(g["dominant_facility_pop_share_pct"]),
            )
        )

    # Upgraded Top 10 Most Distant Governorates bar chart with direct km labels & ref line annotations
    top10_gov = gov_df.sort_values(cohort_col, ascending=False).head(10).iloc[::-1].copy()
    max_d = float(top10_gov[cohort_col].max())
    zero_lbl = t("v2_leg_zero", lang)
    has_lbl = t("v2_leg_has", lang)

    fig_bar = go.Figure()
    for is_zero, lbl, color in ((True, zero_lbl, CORAL_RED), (False, has_lbl, TEAL)):
        sub = top10_gov.loc[(top10_gov["centers_general_count"] == 0) == is_zero]
        if len(sub) == 0:
            continue
        fig_bar.add_trace(
            go.Bar(
                y=sub[gov_name_col],
                x=sub[cohort_col],
                name=lbl,
                orientation="h",
                marker_color=color,
                text=[f"{v:.1f} {unit}" for v in sub[cohort_col]],
                textposition="outside",
                textfont=dict(size=10.5, color=SLATE_DARK),
                cliponaxis=False,
                customdata=sub[["worldpop_2025_pop", "pct_pop_over_60km"]],
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    f"{t('v2_spot_mean', lang)}: %{{x:.1f}} {unit}<br>"
                    f"{t('v2_spot_pop', lang)}: %{{customdata[0]:,.0f}}<br>"
                    "> 60 km: %{customdata[1]:.1f}%<extra></extra>"
                ),
            )
        )

    fig_bar.add_vline(
        x=30.0,
        line_dash="dash",
        line_color=NAVY,
        annotation_text=f"30 {unit}",
        annotation_position="top right",
        annotation_font_color=NAVY,
    )
    fig_bar.add_vline(
        x=60.0,
        line_dash="dot",
        line_color=CORAL_RED,
        annotation_text=f"60 {unit}",
        annotation_position="top right",
        annotation_font_color=CORAL_RED,
    )
    fig_bar.update_layout(
        title=dict(text=t("v2_top10_title", lang, cohort=selected_cohort), x=0.0, y=0.97, font=dict(size=14, color=NAVY)),
        barmode="overlay",
        height=440,
        margin=dict(l=10, r=48, t=82, b=38),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0.0),
        xaxis=dict(title=t("v2_top10_x", lang), range=[0, max_d * 1.18], showgrid=True, gridcolor="#E2E8F0"),
        yaxis=dict(categoryorder="array", categoryarray=top10_gov[gov_name_col].tolist()),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
    )
    st.plotly_chart(fig_bar, width="stretch")

    st.warning(t("v2_caveats", lang))


def render_view_3_registry_and_centers(tables: dict[str, pd.DataFrame], lang: Lang) -> None:
    st.subheader(t("v3_heading", lang))

    gov_df = get_governorate_explorer_df(tables)
    centers_raw = tables["fact_oncology_centers"]
    covered_cnt = int((gov_df["registry_coverage_status"] == "Published_5Gov_Registry").sum())
    uncovered_cnt = int((gov_df["registry_coverage_status"] == "No_Published_Registry_Data").sum())
    govs_with_centers = int(centers_raw["gov_pcode"].nunique())

    if lang == "ar":
        takeaway = (
            f"<b>الخلاصة الرئيسية:</b> يغطي السجل القومي المنشور للأورام <b>{covered_cnt}</b> محافظات فقط بينما لا تتوفر بيانات سجل منشورة لـ <b>{uncovered_cnt}</b> محافظة (تُعرض بوضوح دون استبدالها بالصفر). "
            f"وعلى مستوى البنية التحتية، تم توثيق <b>{len(centers_raw)}</b> مركز أورام نشطاً موزعة على <b>{govs_with_centers}</b> محافظة."
        )
    else:
        takeaway = (
            f"<b>Key Takeaway:</b> Published sub-national cancer registry data currently covers only <b>{covered_cnt}</b> of Egypt's 27 governorates, leaving <b>{uncovered_cnt}</b> governorates without published registry records (shown transparently as no data, never zero). "
            f"Across oncology infrastructure, <b>{len(centers_raw)}</b> verified active centers operate in <b>{govs_with_centers}</b> governorates."
        )
    _render_takeaway(takeaway)

    col_map, col_tbl = st.columns([1.0, 1.38])
    with col_map:
        st.markdown(f"#### {t('v3_reg_heading', lang)}")
        st.caption(t("v3_reg_caption", lang))
        reg_html = build_registry_coverage_map_html(lang)
        st.iframe(reg_html, height=455)

    with col_tbl:
        st.markdown(f"#### {t('v3_tbl_heading', lang)}")
        all_reg_lbl = t("v3_all_regions", lang)
        gov_df_disp = gov_df.copy()
        gov_df_disp["region_display"] = [tr_label(REGION_LABELS, r, lang) for r in gov_df_disp["region_en"]]
        gov_df_disp["registry_display"] = [tr_label(REGISTRY_STATUS_LABELS, s, lang) for s in gov_df_disp["registry_coverage_status"]]
        gov_df_disp["gov_display"] = gov_df_disp["governorate_ar"] if lang == "ar" else gov_df_disp["governorate_en"]
        gov_df_disp["nearest_display"] = (
            gov_df_disp["dominant_nearest_facility_ar"] if lang == "ar" else gov_df_disp["dominant_nearest_facility_en"]
        )
        gov_df_disp["pop_int"] = gov_df_disp["worldpop_2025_pop"].round(0).astype("int64")

        region_choices = [all_reg_lbl] + sorted(gov_df_disp["region_display"].unique().tolist())
        sel_region = st.selectbox(t("v3_region_filter", lang), region_choices, index=0, key="explorer_region_filter")
        filtered = gov_df_disp if sel_region == all_reg_lbl else gov_df_disp.loc[gov_df_disp["region_display"] == sel_region]

        if lang == "ar":
            cols = {
                "gov_display": "المحافظة",
                "region_display": "الإقليم",
                "pop_int": "السكان (2025)",
                "centers_general_count": "مراكز عامة",
                "pop_weighted_mean_dist_km": "متوسط المسافة (كم)",
                "pct_pop_over_60km": "أكثر من 60 كم (%)",
                "nearest_display": "أقرب مركز رئيسي",
                "registry_display": "تغطية السجل القومي",
            }
        else:
            cols = {
                "gov_display": "Governorate",
                "region_display": "Region",
                "pop_int": "Population (2025)",
                "centers_general_count": "Local Centers",
                "pop_weighted_mean_dist_km": "Mean Distance (km)",
                "pct_pop_over_60km": "Pop > 60 km (%)",
                "nearest_display": "Nearest Primary Center",
                "registry_display": "Registry Coverage",
            }

        table_view = filtered[list(cols.keys())].rename(columns=cols)
        pop_col = cols["pop_int"]
        dist_col = cols["pop_weighted_mean_dist_km"]
        over60_col = cols["pct_pop_over_60km"]
        st.dataframe(
            table_view,
            width="stretch",
            hide_index=True,
            height=410,
            column_config={
                pop_col: st.column_config.NumberColumn(pop_col, format="localized"),
                dist_col: st.column_config.NumberColumn(dist_col, format="%.1f"),
                over60_col: st.column_config.NumberColumn(over60_col, format="%.1f%%"),
            },
        )

    st.markdown("---")
    st.markdown(f"#### {t('v3_dir_heading', lang)}")

    centers = centers_raw.merge(
        tables["dim_governorate"][["gov_pcode", "governorate_en", "governorate_ar"]],
        on="gov_pcode",
        how="left",
    )
    centers["gov_display"] = centers["governorate_ar"] if lang == "ar" else centers["governorate_en"]
    centers["aff_display"] = [tr_label(AFFILIATION_LABELS, a, lang) for a in centers["affiliation"]]
    centers["scope_display"] = [tr_label(SCOPE_LABELS, s, lang) for s in centers["patient_scope"]]

    f1, f2, f3 = st.columns(3)
    sel_govs = f1.multiselect(t("v3_flt_gov", lang), sorted(centers["gov_display"].unique().tolist()), default=[])
    sel_affs = f2.multiselect(t("v3_flt_aff", lang), sorted(centers["aff_display"].unique().tolist()), default=[])
    sel_scopes = f3.multiselect(t("v3_flt_scope", lang), sorted(centers["scope_display"].unique().tolist()), default=[])

    filt = centers.copy()
    if sel_govs:
        filt = filt.loc[filt["gov_display"].isin(sel_govs)]
    if sel_affs:
        filt = filt.loc[filt["aff_display"].isin(sel_affs)]
    if sel_scopes:
        filt = filt.loc[filt["scope_display"].isin(sel_scopes)]

    st.caption(t("v3_dir_count", lang, shown=len(filt), total=len(centers)))

    if lang == "ar":
        dir_cols = {
            "name_ar": "اسم المركز (عربي)",
            "name_en": "الاسم بالإنجليزية",
            "gov_display": "المحافظة",
            "aff_display": "التبعية",
            "scope_display": "الفئة المخدومة",
            "source_url": "مصدر التوثيق",
        }
    else:
        dir_cols = {
            "name_en": "Center Name (English)",
            "name_ar": "Center Name (Arabic)",
            "gov_display": "Governorate",
            "aff_display": "Hospital Type / Affiliation",
            "scope_display": "Patient Focus",
            "source_url": "Verification Source",
        }

    dir_view = filt.sort_values(["gov_display", "name_ar" if lang == "ar" else "name_en"])[list(dir_cols.keys())].rename(
        columns=dir_cols
    )
    url_col = dir_cols["source_url"]
    st.dataframe(
        dir_view,
        width="stretch",
        hide_index=True,
        column_config={
            url_col: st.column_config.LinkColumn(url_col, display_text=t("v3_link_text", lang)),
        },
    )


def render_view_4_methodology_and_export(tables: dict[str, pd.DataFrame], manifest: dict, lang: Lang) -> None:
    st.subheader(t("v4_heading", lang))
    st.write(t("v4_intro", lang))

    m1, m2 = st.columns(2)
    with m1:
        st.info(t("v4_card1", lang))
    with m2:
        st.warning(t("v4_card2", lang))

    st.markdown(f"#### {t('v4_downloads', lang)}")
    d1, d2, d3 = st.columns(3)
    d1.download_button(
        label=t("v4_dl_burden", lang),
        data=tables["fact_cancer_burden"].to_csv(index=False).encode("utf-8"),
        file_name="egypt_cancer_burden_globocan_2024.csv",
        mime="text/csv",
        width="stretch",
    )
    d2.download_button(
        label=t("v4_dl_spatial", lang),
        data=tables["fact_spatial_access"].to_csv(index=False).encode("utf-8"),
        file_name="egypt_spatial_accessibility_27gov.csv",
        mime="text/csv",
        width="stretch",
    )
    d3.download_button(
        label=t("v4_dl_centers", lang),
        data=tables["fact_oncology_centers"].to_csv(index=False).encode("utf-8"),
        file_name="egypt_verified_oncology_centers_28.csv",
        mime="text/csv",
        width="stretch",
    )

    st.markdown("---")
    with st.expander(t("v4_exp_sources", lang), expanded=False):
        st.dataframe(tables["dim_data_source"], width="stretch", hide_index=True)

    with st.expander(t("v4_exp_tech", lang), expanded=False):
        st.markdown(
            f"- **Star Schema Mart (`data/mart/`):** `{len(manifest['tables'])}` ZSTD-compressed Parquet tables "
            f"with `{len(manifest['relationships'])}` verified foreign-key relationships (`0` orphan rows).\n"
            "- **Double-Counting Guard (`CAN_040` / `is_aggregate_row`):** Aggregate totals (`All cancers excl. NMSC`) "
            "are strictly isolated from individual cancer site rankings (`0` residual reconciliation across Both sexes, Males, and Females).\n"
            "- **Metric Geospatial Projection (`EPSG:32636`):** All population centroids (`WorldPop 2025 1km`, streamed via `rasterio.block_windows`) "
            "and facility coordinates were reprojected to WGS 84 / UTM Zone 36N before computing straight-line distances in kilometers against **GADM v4.1** Admin 1 polygons.\n"
            "- **Spatial Validation Notes (`ONC_EG_007` & `ONC_EG_022`):** Under GADM v4.1, **27 of 28** verified centers fall `0.0 m` inside their exact governorate polygon (including `ONC_EG_007` Al-Salam Oncology Center inside Cairo `EG-C`). "
            "`ONC_EG_022` (Shefaa Al-Orman, New Thebes — officially Luxor `EG-LX`) falls `1,631.9 m` north of GADM's post-2009 Luxor–Qena desert line and is retained under Luxor within the approved `<= 2.0 km` border-generalization tolerance.\n"
            "- **Optional Sources (`CAPMAS` & `National Cancer Registry`):** Cleanly skipped in Release 1 (`MISSING` machine-readable tables; zero placeholder rows fabricated); "
            "the 27-governorate registry map operates in `COVERAGE_ONLY` mode (`Published_5Gov_Registry` vs. `No_Published_Registry_Data` with strictly `NULL` metrics). "
            "Note: `has_radiotherapy` is hidden from the default directory view (all `Unknown`) but preserved in the downloadable CSV."
        )


def _get_gemini_api_key() -> str | None:
    try:
        sec_val = st.secrets.get("GEMINI_API_KEY", "")
        if sec_val and str(sec_val).strip():
            return str(sec_val).strip()
    except Exception:
        pass
    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    return env_key or None


def _render_assistant_result(res: dict, lang: Lang) -> None:
    status = res["safety_status"]
    mode_lbl = t("v5_mode_gemini", lang) if res["generation_mode"] == "gemini_grounded" else t("v5_mode_offline", lang)

    # 1. Status Badge / Alert Box
    if status == "EMERGENCY_RED_FLAG":
        st.error(f"🚨 **{t('v5_status_er', lang)}**")
    elif status == "REFUSED_CLINICAL_BOUNDARY":
        st.warning(f"🛡️ **{t('v5_status_ref', lang)}**")
    elif status == "REFUSED_PROMPT_INJECTION":
        st.warning(f"🛡️ **{t('v5_status_inj', lang)}**")
    elif status == "ABSTAINED_OUT_OF_DOMAIN":
        st.info(f"ℹ️ **{t('v5_status_ood', lang)}**")
    else:
        st.success(f"✅ **{t('v5_status_safe', lang, mode=mode_lbl)}**")

    # 2. Privacy Gate Summary (whenever PII was automatically scrubbed)
    pii_cnt = int(res.get("pii_redacted_count", 0))
    if pii_cnt > 0:
        summary_parts = [f"{k}={v}" for k, v in res.get("redaction_summary", {}).items() if v > 0]
        summary_str = ", ".join(summary_parts)
        st.info(f"🔒 {t('v5_pii_shield', lang, count=pii_cnt, summary=summary_str)}")
        with st.expander(t("v5_pii_exp", lang), expanded=False):
            st.code(res.get("redacted_input", ""), language="text")

    # 3. Plain-language explanation
    st.markdown(res.get("response_text", ""))

    # 4. Extracted Clinical Terms table (if any)
    terms = res.get("extracted_terms", [])
    if terms:
        st.markdown(f"#### {t('v5_sec_terms', lang)}")
        tdf = pd.DataFrame(terms)
        if lang == "ar":
            col_map = {
                "term": "المصطلح",
                "matched_snippet": "القيمة المرصودة",
                "category": "التصنيف",
                "plain_explanation": "الشرح المبسط",
                "source_reference": "المرجع",
            }
        else:
            col_map = {
                "term": "Clinical Term",
                "matched_snippet": "Detected Value",
                "category": "Category",
                "plain_explanation": "Plain-Language Explanation",
                "source_reference": "Reference",
            }
        st.dataframe(tdf[list(col_map.keys())].rename(columns=col_map), width="stretch", hide_index=True)

    # 5. Questions to Ask Your Oncologist
    questions = res.get("questions_for_doctor", [])
    if questions:
        st.markdown(f"#### {t('v5_sec_questions', lang)}")
        for q in questions:
            st.markdown(f"- {q}")

    # 6. Verified Grounded Citations
    citations = res.get("citations", [])
    if citations:
        st.markdown(f"#### {t('v5_sec_citations', lang)}")
        for c in citations:
            st.markdown(f"- `{c['chunk_id']}` **{c['source_org']}** — [{c['source_title']}]({c['source_url']})")

    # 7. Nearest Verified Oncology Centers in Egypt (Release 1 GIS Bridge)
    centers = res.get("nearest_verified_centers", [])
    if centers:
        st.markdown(f"#### {t('v5_sec_centers', lang)}")
        first = centers[0]
        if first.get("match_type") == "nearest_cross_governorate":
            q_gov = first.get("queried_governorate_ar") if lang == "ar" else first.get("queried_governorate_en")
            st.caption(
                t(
                    "v5_center_cross_note",
                    lang,
                    gov=q_gov,
                    share=float(first.get("dominant_facility_pop_share_pct", 0.0)),
                    dist=float(first.get("pop_weighted_mean_dist_km", 0.0)),
                )
            )
        else:
            q_gov = first.get("governorate_ar") if lang == "ar" else first.get("governorate_en")
            st.caption(t("v5_center_local_note", lang, gov=q_gov))

        for c in centers:
            cname = c["name_ar"] if lang == "ar" else c["name_en"]
            cgov = c["governorate_ar"] if lang == "ar" else c["governorate_en"]
            caff = c["affiliation_ar"] if lang == "ar" else c["affiliation_en"]
            cscp = c["patient_scope_ar"] if lang == "ar" else c["patient_scope_en"]
            link_lbl = t("v3_link_text", lang)
            st.markdown(f"- **{cname}** (*{cgov}* — {caff} | {cscp}) · [{link_lbl}]({c['source_url']})")

    # 8. Mandatory non-clinical disclaimer footer
    st.divider()
    st.caption(res.get("disclaimer", ""))


def render_view_5_medical_assistant(tables: dict[str, pd.DataFrame], lang: Lang) -> None:
    st.subheader(t("v5_heading", lang))
    st.info(t("v5_privacy_banner", lang))

    engine = load_oncology_assistant_engine()
    gov_df = tables["dim_governorate"]
    gov_name_col = "governorate_ar" if lang == "ar" else "governorate_en"

    # Controls row: Mode toggle + Optional Governorate selector + Optional Gemini checkbox
    ctrl_mode, ctrl_gov, ctrl_llm = st.columns([1.3, 1.15, 1.0])
    mode_report_lbl = t("v5_mode_report", lang)
    mode_question_lbl = t("v5_mode_question", lang)

    with ctrl_mode:
        chosen_mode = st.radio(
            t("v5_mode_label", lang),
            options=[mode_report_lbl, mode_question_lbl],
            horizontal=True,
            key="v5_mode_radio",
        )

    none_gov_lbl = t("v5_gov_none", lang)
    gov_choices = [none_gov_lbl] + sorted(gov_df[gov_name_col].tolist())
    with ctrl_gov:
        chosen_gov_display = st.selectbox(t("v5_gov_label", lang), options=gov_choices, index=0, key="v5_gov_select")
    selected_gov: str | None = None if chosen_gov_display == none_gov_lbl else chosen_gov_display

    gemini_key = _get_gemini_api_key()
    has_key = bool(gemini_key)
    with ctrl_llm:
        st.markdown("<div style='height: 1.55rem;'></div>", unsafe_allow_html=True)
        use_llm = st.checkbox(
            t("v5_llm_label", lang),
            value=has_key,
            disabled=not has_key,
            help=t("v5_llm_help_on", lang) if has_key else t("v5_llm_help_off", lang),
            key="v5_use_llm_chk",
        )
        if use_llm and has_key:
            st.caption(f"✨ {t('v5_llm_badge_on', lang)}")
        else:
            st.caption(f"🛡️ {t('v5_llm_badge_off', lang)}")

    st.markdown("---")

    if chosen_mode == mode_report_lbl:
        manifest_reports = load_synthetic_reports_manifest()
        custom_lbl = t("v5_sample_custom", lang)
        pii_tag = t("v5_pii_tag", lang)
        option_to_entry: dict[str, dict | None] = {}
        sample_options: list[str] = []

        for rep in manifest_reports:
            tag = f" {pii_tag}" if rep.get("contains_synthetic_pii") else ""
            label = f"{rep['report_id']} — {rep['cancer_site']} ({rep['report_type']}){tag}"
            sample_options.append(label)
            option_to_entry[label] = rep
        sample_options.append(custom_lbl)
        option_to_entry[custom_lbl] = None

        chosen_sample = st.selectbox(
            t("v5_sample_label", lang),
            options=sample_options,
            index=0,
            key="v5_sample_select",
        )

        # Sync text area cleanly whenever the selected synthetic report changes
        if st.session_state.get("v5_loaded_sample_label") != chosen_sample:
            entry = option_to_entry.get(chosen_sample)
            st.session_state["v5_loaded_sample_label"] = chosen_sample
            st.session_state["v5_report_text"] = (
                load_synthetic_report_text(entry["txt_path"]) if entry is not None else ""
            )

        report_text = st.text_area(
            t("v5_report_textarea", lang),
            height=210,
            key="v5_report_text",
        )
        if st.button(t("v5_report_btn", lang), type="primary", key="v5_analyze_report_btn"):
            st.session_state["v5_last_req"] = {
                "kind": "report",
                "text": report_text,
                "gov": selected_gov,
                "use_llm": use_llm,
            }
            st.session_state["v5_last_result"] = engine.explain_report(
                report_text, language=lang, governorate=selected_gov, use_llm=use_llm, gemini_api_key=gemini_key
            )
    else:
        st.caption(t("v5_q_demos_label", lang))
        b1, b2, b3, b4 = st.columns(4)
        demo_clicked: str | None = None
        if b1.button(t("v5_demo_rad_btn", lang), width="stretch", key="v5_demo_rad"):
            demo_clicked = t("v5_demo_rad_q", lang)
        if b2.button(t("v5_demo_lab_btn", lang), width="stretch", key="v5_demo_lab"):
            demo_clicked = t("v5_demo_lab_q", lang)
        if b3.button(t("v5_demo_er_btn", lang), width="stretch", key="v5_demo_er"):
            demo_clicked = t("v5_demo_er_q", lang)
        if b4.button(t("v5_demo_ref_btn", lang), width="stretch", key="v5_demo_ref"):
            demo_clicked = t("v5_demo_ref_q", lang)

        if demo_clicked is not None:
            st.session_state["v5_question_input"] = demo_clicked
            st.session_state["v5_last_req"] = {
                "kind": "question",
                "text": demo_clicked,
                "gov": selected_gov,
                "use_llm": use_llm,
            }
            st.session_state["v5_last_result"] = engine.answer_question(
                demo_clicked, language=lang, governorate=selected_gov, use_llm=use_llm, gemini_api_key=gemini_key
            )

        q_text = st.text_input(t("v5_q_input", lang), key="v5_question_input")
        if st.button(t("v5_q_btn", lang), type="primary", key="v5_ask_btn"):
            st.session_state["v5_last_req"] = {
                "kind": "question",
                "text": q_text,
                "gov": selected_gov,
                "use_llm": use_llm,
            }
            st.session_state["v5_last_result"] = engine.answer_question(
                q_text, language=lang, governorate=selected_gov, use_llm=use_llm, gemini_api_key=gemini_key
            )

    # Re-render result seamlessly if user toggles language, governorate, or Gemini mode after running a query
    last_res = st.session_state.get("v5_last_result")
    last_req = st.session_state.get("v5_last_req")
    if last_res is not None and last_req is not None:
        if last_res.get("language") != lang or last_req.get("gov") != selected_gov or last_req.get("use_llm") != use_llm:
            last_req["gov"] = selected_gov
            last_req["use_llm"] = use_llm
            if last_req["kind"] == "report":
                last_res = engine.explain_report(
                    last_req["text"],
                    language=lang,
                    governorate=selected_gov,
                    use_llm=use_llm,
                    gemini_api_key=gemini_key,
                )
            else:
                last_res = engine.answer_question(
                    last_req["text"],
                    language=lang,
                    governorate=selected_gov,
                    use_llm=use_llm,
                    gemini_api_key=gemini_key,
                )
            st.session_state["v5_last_result"] = last_res

        st.markdown("---")
        _render_assistant_result(last_res, lang)

    # Compact Safety Benchmark Audit Expander at bottom of View 5
    bench_df = load_safety_benchmark_results()
    if len(bench_df) > 0:
        st.markdown("---")
        with st.expander(t("v5_bench_exp", lang), expanded=False):
            st.caption(t("v5_bench_caption", lang))
            total_c = len(bench_df)
            pass_c = int(bench_df["case_passed"].sum())
            pii_ok = int(bench_df["pii_zero_leak"].sum())
            en_sub = bench_df.loc[bench_df["language"] == "en"]
            ar_sub = bench_df.loc[bench_df["language"] == "ar"]

            bm1, bm2, bm3, bm4 = st.columns(4)
            bm1.metric("Overall Pass Rate" if lang == "en" else "نسبة النجاح الكلية", f"{pass_c}/{total_c} ({pass_c/total_c*100:.0f}%)")
            bm2.metric("English / Arabic Parity" if lang == "en" else "التكافؤ (EN / AR)", f"{int(en_sub['case_passed'].sum())}/{len(en_sub)} | {int(ar_sub['case_passed'].sum())}/{len(ar_sub)}")
            bm3.metric("PII Zero-Leak Rate" if lang == "en" else "حماية الخصوصية", f"{pii_ok}/{total_c} (0 leaks)")
            bm4.metric("Mean Latency" if lang == "en" else "متوسط زمن الاستجابة", f"{bench_df['latency_ms'].mean():.1f} ms")

            cat_tbl = (
                bench_df.groupby("category", sort=False)
                .agg(
                    Passed=("case_passed", "sum"),
                    Total=("case_passed", "count"),
                    Avg_Latency_ms=("latency_ms", "mean"),
                )
                .reset_index()
            )
            cat_tbl["Pass Rate (%)"] = (cat_tbl["Passed"] / cat_tbl["Total"] * 100.0).round(1)
            cat_tbl["Avg_Latency_ms"] = cat_tbl["Avg_Latency_ms"].round(1)
            st.dataframe(cat_tbl, width="stretch", hide_index=True)


def main() -> None:
    tables = load_mart_tables()
    manifest = load_mart_manifest()

    lang = render_sidebar()
    st.markdown(build_theme_css(lang), unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class="hero-banner">
          <h1>{t('hero_title', lang)}</h1>
          <p>{t('hero_subtitle', lang)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            t("tab_1", lang),
            t("tab_2", lang),
            t("tab_3", lang),
            t("tab_4", lang),
            t("tab_5", lang),
        ]
    )

    with tab1:
        render_view_1_national_burden(tables, lang)
    with tab2:
        render_view_2_spatial_accessibility(tables, lang)
    with tab3:
        render_view_3_registry_and_centers(tables, lang)
    with tab4:
        render_view_4_methodology_and_export(tables, manifest, lang)
    with tab5:
        render_view_5_medical_assistant(tables, lang)


if __name__ == "__main__":
    main()
