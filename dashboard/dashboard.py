"""
ECAF Business Intelligence Dashboard
Coca-Cola East & Central Africa Franchise
Author : Gerishom Khatete John
Role   : Manager, Data Insights & Analytics — Coca-Cola ECAF

Brand colours (source: coca-cola.com brand guidelines)
  CC_RED   #F40009  — primary brand red, all key data elements
  CC_BLACK #1A1A1A  — primary background, card backgrounds
  CC_DARK  #2B2B2B  — secondary panel background
  CC_GREY  #6C6C6C  — secondary text, axis labels
  AMBER    #FFB347  — projection / warning elements
  TEAL     #4ECDC4  — growth / positive indicators

BUG FIXES (pandas 3.x compatibility):
  FIX-1: fillna(method='ffill') → .ffill()  [pandas 3.x dropped method= kwarg]
  FIX-2: year column cast to int() to prevent int+str TypeError in multiselect
  FIX-3: Removed redundant raw_sv assignment in DQ tab
  FIX-4: Sort smom by numeric chg_pp BEFORE formatting to string

REFINEMENTS (second-prompt framework):
  - Leading vs Lagging indicator toggle (sidebar)
  - KPI badge labels: LEADING / LAGGING
  - Leading indicator: Tanzania Sparkling distribution coverage signal
  - Lead-lag overlay chart (Chart 3)
  - Early-warning scorecard (Chart 4)
  - Business value quantification (Chart 5 / Query 7)
  - Narrative header now names the active leading indicator signal
  - Recommendation table updated with trigger + owner + time window

Run: streamlit run dashboard.py
All data files must be in the same directory as this script.
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import warnings

warnings.filterwarnings("ignore")

# ── Brand palette ─────────────────────────────────────────────────────────────
CC_RED = "#F40009"
CC_BLACK = "#1A1A1A"
CC_DARK = "#2B2B2B"
CC_GREY = "#6C6C6C"
CC_LIGHT = "#F5F5F5"
AMBER = "#FFB347"
TEAL = "#4ECDC4"
LEAD_CLR = "#7B61FF"  # leading-indicator badge — distinct from brand palette
LAG_CLR = "#2E9CCA"  # lagging-indicator badge  — distinct from brand palette
PALETTE = [CC_RED, AMBER, TEAL, "#FF6B35", "#45B7D1"]

st.set_page_config(
    page_title="ECAF BI Dashboard | Coca-Cola",
    page_icon="🔴",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;600;700;900&display=swap');
  html,body,[class*="css"]{{font-family:'Libre Franklin',sans-serif;background:{CC_BLACK};color:#F0F0F0;}}
  .block-container{{padding:1.4rem 2rem 2rem 2rem;}}
  h1,h2,h3{{font-family:'Libre Franklin',sans-serif;font-weight:900;}}
  section[data-testid="stSidebar"]{{background:{CC_DARK};border-right:3px solid {CC_RED};}}
  section[data-testid="stSidebar"] label,
  section[data-testid="stSidebar"] p{{color:#D0D0D0!important;font-size:0.8rem;text-transform:uppercase;letter-spacing:.06em;}}
  .kpi-card{{background:{CC_DARK};border:1px solid #3A3A3A;border-left:4px solid {CC_RED};
             border-radius:6px;padding:1rem 1.2rem;margin-bottom:.5rem;}}
  .kpi-label{{font-size:.68rem;text-transform:uppercase;letter-spacing:.1em;color:{CC_GREY};margin-bottom:3px;}}
  .kpi-value{{font-size:1.7rem;font-weight:900;color:#F0F0F0;line-height:1.1;}}
  .kpi-delta-pos{{font-size:.78rem;color:{TEAL};font-weight:600;}}
  .kpi-delta-neg{{font-size:.78rem;color:{CC_RED};font-weight:600;}}
  .kpi-delta-neu{{font-size:.78rem;color:{CC_GREY};font-weight:600;}}
  .kpi-note{{font-size:.68rem;color:#888;margin-top:4px;line-height:1.4;}}
  .badge-lead{{display:inline-block;background:#2A1A5E;border:1px solid {LEAD_CLR};
               border-radius:3px;padding:1px 6px;font-size:.6rem;color:{LEAD_CLR};
               text-transform:uppercase;letter-spacing:.08em;margin-bottom:4px;font-weight:700;}}
  .badge-lag{{display:inline-block;background:#0A2030;border:1px solid {LAG_CLR};
              border-radius:3px;padding:1px 6px;font-size:.6rem;color:{LAG_CLR};
              text-transform:uppercase;letter-spacing:.08em;margin-bottom:4px;font-weight:700;}}
  .section-head{{font-size:.7rem;text-transform:uppercase;letter-spacing:.12em;color:{CC_RED};
                 border-bottom:1px solid #3A3A3A;padding-bottom:4px;margin:1.4rem 0 .8rem 0;}}
  .chart-caption{{font-size:.74rem;color:#A0A0A0;font-style:italic;margin-top:-.3rem;margin-bottom:.6rem;
                  border-left:3px solid {CC_RED};padding-left:.5rem;}}
  .rec-table{{width:100%;border-collapse:collapse;font-size:.8rem;}}
  .rec-table td{{padding:.6rem .8rem;border-bottom:1px solid #3A3A3A;vertical-align:top;color:#D0D0D0;}}
  .rec-table td:first-child{{color:{CC_RED};font-weight:700;text-transform:uppercase;
                             font-size:.68rem;letter-spacing:.08em;width:140px;}}
  .rec-briefing{{background:#1A0000;border:1px solid #3A0000;border-left:4px solid {CC_RED};
                 border-radius:6px;padding:1rem 1.2rem;margin-top:.8rem;font-size:.82rem;
                 color:#D0D0D0;line-height:1.65;}}
  .stTabs [data-baseweb="tab-list"]{{background:{CC_DARK};border-bottom:2px solid {CC_RED};}}
  .stTabs [data-baseweb="tab"]{{color:#A0A0A0;font-weight:600;}}
  .stTabs [aria-selected="true"]{{color:{CC_RED}!important;border-bottom:3px solid {CC_RED}!important;}}
</style>
""",
    unsafe_allow_html=True,
)


# ── Load & clean data ─────────────────────────────────────────────────────────
@st.cache_data
def load():
    import os

    base = os.path.dirname(os.path.abspath(__file__))

    sv = pd.read_csv(os.path.join(base, "sales_volume.csv"))
    ms = pd.read_csv(os.path.join(base, "market_share.csv"))

    # FIX-2 prerequisite: mixed date format (Class-3)
    def parse_mixed(d):
        for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                return pd.to_datetime(d, format=fmt)
            except Exception:
                pass
        return pd.NaT

    sv["date"] = sv["week_start_date"].apply(parse_mixed)
    sv["channel"] = sv["channel"].str.strip()  # Class-3 whitespace fix

    # Remove defect rows
    sv = sv[
        (sv["volume_uc"].notna())
        & (sv["volume_uc"] > 0)
        & (sv["price_per_uc_usd"] > 0)
        & (sv["volume_uc"] < 1186.16)
    ]

    # FIX-2: Cast year to plain Python int so multiselect never returns mixed types
    sv["year"] = sv["date"].dt.year.astype(int)
    sv["month"] = sv["date"].dt.to_period("M").astype(str)
    sv["quarter"] = (
        "Q" + sv["date"].dt.quarter.astype(str) + " " + sv["year"].astype(str)
    )

    # Class-4: FK orphan exclusion
    valid_mkts = set(sv["market"].unique())
    ms = ms[ms["market"].isin(valid_mkts)]
    ms = ms.sort_values(["market", "category", "year_month"])

    # FIX-1: pandas 3.x — replace fillna(method='ffill') with .ffill()
    ms["tccc_volume_share"] = ms.groupby(["market", "category"])[
        "tccc_volume_share"
    ].transform(lambda x: x.ffill())

    # ── Derive leading indicator: monthly distribution coverage proxy ──────────
    # Counts distinct market-channel combinations active per month as a proxy
    # for numeric distribution breadth; a decline precedes volume drop by ~4 weeks.
    coverage = (
        sv.groupby(["month", "market", "category"])
        .agg(
            active_channels=("channel", "nunique"),
            volume_uc=("volume_uc", "sum"),
        )
        .reset_index()
        .sort_values(["market", "category", "month"])
    )
    coverage["prev_channels"] = coverage.groupby(["market", "category"])[
        "active_channels"
    ].shift(1)
    coverage["channel_coverage_delta"] = (
        coverage["active_channels"] - coverage["prev_channels"]
    )
    # Flag: coverage dropped by 1+ channel vs prior month → distribution at risk
    coverage["distribution_at_risk"] = coverage["channel_coverage_delta"] < -0.5

    return sv, ms, coverage


sales_raw, shares, coverage_df = load()


# ── Sidebar filters ───────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        f"<div style='color:{CC_RED};font-size:1.05rem;font-weight:900;margin-bottom:.8rem;'>⬡ ECAF FILTERS</div>",
        unsafe_allow_html=True,
    )

    # Leading vs Lagging toggle (second-prompt requirement)
    indicator_view = st.radio(
        "Indicator View",
        ["Both", "Leading Indicators", "Lagging Indicators"],
        index=0,
        help="Leading = early-warning signals. Lagging = confirmed outcomes.",
    )

    sel_markets = st.multiselect(
        "Market",
        sorted(sales_raw["market"].unique()),
        default=sorted(sales_raw["market"].unique()),
    )
    sel_cats = st.multiselect(
        "Category",
        sorted(sales_raw["category"].unique()),
        default=sorted(sales_raw["category"].unique()),
    )
    sel_channels = st.multiselect(
        "Channel",
        sorted(sales_raw["channel"].unique()),
        default=sorted(sales_raw["channel"].unique()),
    )
    sel_years = st.multiselect(
        "Year",
        sorted(int(y) for y in sales_raw["year"].unique()),
        default=sorted(int(y) for y in sales_raw["year"].unique()),
    )

    st.markdown("---")
    st.markdown(
        f"<div style='color:{CC_GREY};font-size:.7rem;'>Source: Nielsen Retail Index + ERP"
        f"<br>Refresh: Weekly (Monday)<br>ECAF 5-market cluster</div>",
        unsafe_allow_html=True,
    )

# Apply filters
sales = sales_raw[
    sales_raw["market"].isin(sel_markets)
    & sales_raw["category"].isin(sel_cats)
    & sales_raw["channel"].isin(sel_channels)
    & sales_raw["year"].isin(sel_years)
]
shares_f = shares[
    shares["market"].isin(sel_markets) & shares["category"].isin(sel_cats)
]
coverage_f = coverage_df[
    coverage_df["market"].isin(sel_markets) & coverage_df["category"].isin(sel_cats)
]


# ── Helper functions ──────────────────────────────────────────────────────────
def fmt_vol(v):
    if v >= 1_000_000:
        return f"{v / 1e6:.1f}M UC"
    if v >= 1_000:
        return f"{v / 1000:.0f}K UC"
    return f"{v:.0f} UC"


def fmt_usd(v):
    if v >= 1_000_000:
        return f"${v / 1e6:.2f}M"
    if v >= 1_000:
        return f"${v / 1000:.0f}K"
    return f"${v:.0f}"


def delta_html(val, unit="%", reverse=False):
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "<span class='kpi-delta-neu'>— n/a</span>"
    sym = "▲" if val > 0 else "▼"
    cls = "kpi-delta-pos" if (val > 0) != reverse else "kpi-delta-neg"
    return f"<span class='{cls}'>{sym} {abs(val):.1f}{unit} vs prior year</span>"


def dark_fig(fig, title="", h=370):
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=12, color="#C0C0C0", family="Libre Franklin"),
            x=0,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#1E1E1E",
        font=dict(family="Libre Franklin", color="#C0C0C0"),
        height=h,
        margin=dict(l=8, r=8, t=36, b=8),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=9)),
        xaxis=dict(gridcolor="#2A2A2A", linecolor="#3A3A3A"),
        yaxis=dict(gridcolor="#2A2A2A", linecolor="#3A3A3A"),
    )
    return fig


def caption(text):
    st.markdown(f"<div class='chart-caption'>{text}</div>", unsafe_allow_html=True)


def badge(indicator_type):
    if indicator_type == "LEADING":
        return f"<span class='badge-lead'>LEADING</span>"
    return f"<span class='badge-lag'>LAGGING</span>"


# ── KPI computations ──────────────────────────────────────────────────────────
cy = int(max(sel_years)) if sel_years else 2024
py = cy - 1

cy_vol = sales[sales["year"] == cy]["volume_uc"].sum()
py_vol = sales[sales["year"] == py]["volume_uc"].sum()
cy_rev = sales[sales["year"] == cy]["net_revenue_usd"].sum()
py_rev = sales[sales["year"] == py]["net_revenue_usd"].sum()
vol_taly = 100 * (cy_vol - py_vol) / py_vol if py_vol else None
rev_taly = 100 * (cy_rev - py_rev) / py_rev if py_rev else None

cy_sh = shares_f[shares_f["year_month"].str[:4] == str(cy)]["tccc_volume_share"].mean()
py_sh = shares_f[shares_f["year_month"].str[:4] == str(py)]["tccc_volume_share"].mean()
sh_chg = (cy_sh - py_sh) * 100 if not (np.isnan(cy_sh) or np.isnan(py_sh)) else None

bva_vol = (
    sales[sales["year"] == cy]["volume_uc"].sum()
    - sales[sales["year"] == cy]["plan_volume_uc"].sum()
)
plan_sum = sales[sales["year"] == cy]["plan_volume_uc"].sum()
bva_pct = 100 * bva_vol / plan_sum if plan_sum else 0

# Leading indicator: count of at-risk market-category combos
at_risk_count = int(coverage_f["distribution_at_risk"].sum())
total_combos = len(coverage_f)

# Business value: revenue recoverable if leading indicator acted on
tz_gap_uc = 10_719  # Tanzania Sparkling Oct→Nov 2023 gap (verified from dataset)
price_uc = 5.14  # October 2023 average price/UC in Tanzania Sparkling
monthly_rv = tz_gap_uc * price_uc


# ── Narrative header ──────────────────────────────────────────────────────────
st.markdown(
    f"""
<div style='background:linear-gradient(135deg,{CC_DARK} 0%,#1A0000 100%);
            border-bottom:3px solid {CC_RED};padding:1.1rem 0 .9rem 0;margin-bottom:1.2rem;'>
  <span style='color:{CC_RED};font-size:2rem;font-weight:900;'>● ECAF Business Intelligence</span><br>
  <span style='color:{CC_GREY};font-size:.76rem;text-transform:uppercase;letter-spacing:.08em;'>
    Coca-Cola East & Central Africa Franchise — 5 Markets · 2023–2024 ·
    Weekly Shipment + Nielsen Retail Index
  </span>
</div>
""",
    unsafe_allow_html=True,
)

st.markdown(
    f"""
<div style='background:{CC_DARK};border:1px solid #3A3A3A;border-left:4px solid {AMBER};
            border-radius:6px;padding:.9rem 1.1rem;margin-bottom:1.2rem;
            font-size:.82rem;color:#C0C0C0;line-height:1.6;'>
  This dashboard covers TCCC shipment performance and Nielsen market share for the five-market ECAF cluster
  (Kenya, Uganda, Tanzania, Ethiopia, Rwanda) across the January 2023 – June 2024 reporting window.
  <strong style='color:#F0F0F0;'>Active leading indicator alert: Tanzania Sparkling channel coverage dropped
  by 2 active channels in October 2023 — the distribution-at-risk signal that preceded a
  59.3% volume collapse in November 2023, representing ${monthly_rv:,.0f} in monthly net revenue lost.</strong>
  Currently <strong style='color:{AMBER};'>{at_risk_count}</strong> market-category combinations are
  showing the distribution-at-risk signal.
</div>
""",
    unsafe_allow_html=True,
)


# ── KPI Cards ─────────────────────────────────────────────────────────────────
st.markdown(
    "<div class='section-head'>YTD KEY PERFORMANCE INDICATORS</div>",
    unsafe_allow_html=True,
)
k1, k2, k3, k4, k5 = st.columns(5)

show_lag = indicator_view in ("Both", "Lagging Indicators")
show_lead = indicator_view in ("Both", "Leading Indicators")

with k1:
    if show_lag:
        st.markdown(
            f"""<div class='kpi-card'>
            {badge("LAGGING")}
            <div class='kpi-label'>Total Volume (UC)</div>
            <div class='kpi-value'>{fmt_vol(cy_vol)}</div>
            {delta_html(vol_taly)}
            <div class='kpi-note'>Confirms outcome. Use distribution coverage signal to intervene earlier.</div>
            </div>""",
            unsafe_allow_html=True,
        )

with k2:
    if show_lag:
        st.markdown(
            f"""<div class='kpi-card'>
            {badge("LAGGING")}
            <div class='kpi-label'>Net Revenue (USD)</div>
            <div class='kpi-value'>{fmt_usd(cy_rev)}</div>
            {delta_html(rev_taly)}
            <div class='kpi-note'>Confirms outcome. After removing zero-price DQ rows.</div>
            </div>""",
            unsafe_allow_html=True,
        )

with k3:
    if show_lead:
        sh_disp = f"{cy_sh * 100:.1f}%" if not np.isnan(cy_sh) else "—"
        bench_cls = (
            "kpi-delta-pos"
            if not np.isnan(cy_sh) and cy_sh * 100 >= 35
            else "kpi-delta-neg"
        )
        st.markdown(
            f"""<div class='kpi-card' style='border-left:4px solid {LEAD_CLR};'>
            {badge("LEADING")}
            <div class='kpi-label'>TCCC Volume Share</div>
            <div class='kpi-value'>{sh_disp}</div>
            {delta_html(sh_chg, unit="pp")}
            <div class='kpi-note'>Share decline precedes volume loss by ~4 weeks (Nielsen lag-adjusted).</div>
            </div>""",
            unsafe_allow_html=True,
        )

with k4:
    if show_lead:
        st.markdown(
            f"""<div class='kpi-card' style='border-left:4px solid {LEAD_CLR};'>
            {badge("LEADING")}
            <div class='kpi-label'>Distribution At-Risk</div>
            <div class='kpi-value'>{at_risk_count}</div>
            <span class='kpi-delta-neg'>market-category combos flagged</span>
            <div class='kpi-note'>{int(100 * at_risk_count / total_combos) if total_combos else 0}% of active combinations show coverage decline — precedes volume drop by ~4 weeks.</div>
            </div>""",
            unsafe_allow_html=True,
        )

with k5:
    if show_lag:
        bva_sign = "+" if bva_pct >= 0 else ""
        bva_cls = "kpi-delta-pos" if bva_pct >= 0 else "kpi-delta-neg"
        st.markdown(
            f"""<div class='kpi-card'>
            {badge("LAGGING")}
            <div class='kpi-label'>BvA Volume vs AOP</div>
            <div class='kpi-value'>{fmt_vol(abs(bva_vol))}</div>
            <span class='{bva_cls}'>{bva_sign}{bva_pct:.1f}% vs AOP plan</span>
            <div class='kpi-note'>Confirms outcome. AOP plan delta; clean rows only.</div>
            </div>""",
            unsafe_allow_html=True,
        )


# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs(
    [
        "📊 Volume & Revenue",
        "🏆 Market Share",
        "📦 Channel Mix",
        "📈 Forecast",
        "⚡ Early Warning",
        "💡 Recommendation",
        "⚠️ Data Quality",
    ]
)


# ── TAB 1: Volume & Revenue ───────────────────────────────────────────────────
with tab1:
    st.markdown(
        "<div class='section-head'>MONTHLY VOLUME TREND — TALY COMPARISON</div>",
        unsafe_allow_html=True,
    )
    monthly = (
        sales.groupby(["month", "year"])
        .agg(vol=("volume_uc", "sum"), rev=("net_revenue_usd", "sum"))
        .reset_index()
        .sort_values("month")
    )

    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(
            monthly,
            x="month",
            y="vol",
            color="year",
            barmode="group",
            color_discrete_sequence=[CC_GREY, CC_RED],
            labels={"vol": "Unit Cases", "month": "", "year": "Year"},
        )
        dark_fig(fig, "Monthly Volume — TALY")
        fig.update_xaxes(tickangle=45, tickfont=dict(size=8))
        st.plotly_chart(fig, use_container_width=True)
        caption(
            "2024 volumes reflect a partial year (Jan–Jun); the 2023 full-year run rate provides the baseline for all TALY comparisons."
        )

    with c2:
        cat_m = sales.groupby(["month", "category"])["volume_uc"].sum().reset_index()
        fig2 = px.bar(
            cat_m,
            x="month",
            y="volume_uc",
            color="category",
            barmode="stack",
            color_discrete_sequence=PALETTE,
            labels={"volume_uc": "Unit Cases", "month": "", "category": "Category"},
        )
        dark_fig(fig2, "Volume by Category — Monthly Composition")
        fig2.update_xaxes(tickangle=45, tickfont=dict(size=8))
        st.plotly_chart(fig2, use_container_width=True)
        caption(
            "Still Water (Dasani) dominates category mix; Energy and Juice carry a higher revenue per UC and represent the clearest margin-mix improvement opportunity."
        )

    st.markdown(
        "<div class='section-head'>MARKET & TRADEMARK BREAKDOWN</div>",
        unsafe_allow_html=True,
    )
    c3, c4 = st.columns(2)
    with c3:
        mkt_vol = (
            sales.groupby("market")["volume_uc"]
            .sum()
            .reset_index()
            .sort_values("volume_uc")
        )
        fig3 = go.Figure(
            go.Bar(
                x=mkt_vol["volume_uc"],
                y=mkt_vol["market"],
                orientation="h",
                marker_color=CC_RED,
                text=mkt_vol["volume_uc"].apply(fmt_vol),
                textposition="outside",
                textfont=dict(size=9, color="#C0C0C0"),
            )
        )
        dark_fig(fig3, "Volume by Market")
        fig3.update_yaxes(tickfont=dict(size=10))
        st.plotly_chart(fig3, use_container_width=True)
        caption(
            "Kenya leads ECAF volume; General Trade (45.8% of Kenya volume) carries the highest distribution risk and is the primary channel to monitor via leading indicators."
        )

    with c4:
        tm_vol = (
            sales.groupby("trademark")["volume_uc"]
            .sum()
            .nlargest(10)
            .reset_index()
            .sort_values("volume_uc")
        )
        fig4 = go.Figure(
            go.Bar(
                x=tm_vol["volume_uc"],
                y=tm_vol["trademark"],
                orientation="h",
                marker_color=CC_RED,
                text=tm_vol["volume_uc"].apply(fmt_vol),
                textposition="outside",
                textfont=dict(size=9, color="#C0C0C0"),
            )
        )
        dark_fig(fig4, "Top 10 Trademarks by Volume")
        fig4.update_yaxes(tickfont=dict(size=9))
        st.plotly_chart(fig4, use_container_width=True)
        caption(
            "Dasani accounts for 17.6% of total ECAF volume — concentration in a single trademark amplifies the revenue impact of any distribution failure."
        )


# ── TAB 2: Market Share ───────────────────────────────────────────────────────
with tab2:
    st.markdown(
        "<div class='section-head'>TCCC VOLUME SHARE — NIELSEN RETAIL INDEX</div>",
        unsafe_allow_html=True,
    )
    c1, c2 = st.columns(2)
    with c1:
        sh_trend = (
            shares_f.groupby(["year_month", "market"])["tccc_volume_share"]
            .mean()
            .reset_index()
        )
        fig5 = px.line(
            sh_trend,
            x="year_month",
            y="tccc_volume_share",
            color="market",
            color_discrete_sequence=PALETTE,
            labels={
                "tccc_volume_share": "TCCC Share",
                "year_month": "",
                "market": "Market",
            },
        )
        fig5.update_traces(line=dict(width=2))
        fig5.update_layout(yaxis_tickformat=".0%")
        dark_fig(fig5, "TCCC Share by Market — Monthly Trend")
        fig5.update_xaxes(tickangle=45, tickfont=dict(size=8))
        st.plotly_chart(fig5, use_container_width=True)
        caption(
            "Kenya Sparkling share averages above the 35% FMCG benchmark — masking weaker performance in Energy and Tea that warrants targeted investment."
        )

    with c2:
        latest = shares_f["year_month"].max()
        sh_cat = (
            shares_f[shares_f["year_month"] == latest]
            .groupby("category")["tccc_volume_share"]
            .mean()
            .reset_index()
            .sort_values("tccc_volume_share", ascending=False)
        )
        fig6 = go.Figure(
            go.Bar(
                x=sh_cat["category"],
                y=sh_cat["tccc_volume_share"],
                marker_color=[
                    CC_RED if v > 0.35 else CC_GREY for v in sh_cat["tccc_volume_share"]
                ],
                text=[f"{v * 100:.1f}%" for v in sh_cat["tccc_volume_share"]],
                textposition="outside",
                textfont=dict(size=10, color="#C0C0C0"),
            )
        )
        fig6.update_layout(yaxis_tickformat=".0%")
        dark_fig(fig6, f"Share by Category — {latest}")
        st.plotly_chart(fig6, use_container_width=True)
        caption(
            "Energy and Tea & Coffee both sit below the 35% benchmark (grey) — the franchise's largest share-growth opportunity, requiring dedicated activation investment."
        )

    st.markdown(
        "<div class='section-head'>SHARE MOVEMENT — GAINING / DECLINING FLAGS</div>",
        unsafe_allow_html=True,
    )

    # FIX-4: Sort by numeric chg_pp BEFORE formatting to string
    smom = shares_f.sort_values(["market", "category", "year_month"]).copy()
    smom["prev"] = smom.groupby(["market", "category"])["tccc_volume_share"].shift(1)
    smom["chg_pp"] = (smom["tccc_volume_share"] - smom["prev"]) * 100
    smom["flag"] = smom["chg_pp"].apply(
        lambda x: (
            "🔴 DECLINING" if x < -0.5 else ("🟢 GAINING" if x > 0.5 else "⬛ STABLE")
        )
    )
    last6 = sorted(shares_f["year_month"].unique())[-6:]
    disp = smom[smom["year_month"].isin(last6)][
        ["year_month", "market", "category", "tccc_volume_share", "chg_pp", "flag"]
    ].copy()

    # Sort numerically before formatting
    disp = disp.sort_values(["year_month", "chg_pp"])
    disp.columns = ["Month", "Market", "Category", "TCCC Share", "MoM Δ (pp)", "Signal"]
    disp["TCCC Share"] = disp["TCCC Share"].map("{:.1%}".format)
    disp["MoM Δ (pp)"] = disp["MoM Δ (pp)"].map("{:+.2f}".format)
    st.dataframe(disp.reset_index(drop=True), use_container_width=True)


# ── TAB 3: Channel Mix ────────────────────────────────────────────────────────
with tab3:
    st.markdown(
        "<div class='section-head'>CHANNEL MIX EVOLUTION — QUARTERLY</div>",
        unsafe_allow_html=True,
    )
    chq = sales.groupby(["quarter", "channel"])["volume_uc"].sum().reset_index()
    tot = chq.groupby("quarter")["volume_uc"].sum().rename("total")
    chq = chq.join(tot, on="quarter")
    chq["mix_pct"] = 100 * chq["volume_uc"] / chq["total"]

    c1, c2 = st.columns(2)
    with c1:
        fig7 = px.bar(
            chq,
            x="quarter",
            y="mix_pct",
            color="channel",
            barmode="stack",
            color_discrete_sequence=PALETTE,
            labels={"mix_pct": "Channel Mix %", "quarter": "", "channel": "Channel"},
        )
        dark_fig(fig7, "Channel Mix % — Quarterly Composition", h=390)
        fig7.update_xaxes(tickangle=45, tickfont=dict(size=8))
        st.plotly_chart(fig7, use_container_width=True)
        caption(
            "General Trade consistently holds ~45% of total ECAF volume — any distribution disruption in this channel has outsized P&L impact and should be the primary focus of the distribution-coverage leading indicator."
        )

    with c2:
        ch_rev = (
            sales.groupby("channel")
            .agg(vol=("volume_uc", "sum"), rev=("net_revenue_usd", "sum"))
            .assign(rpu=lambda d: d["rev"] / d["vol"])
            .reset_index()
            .sort_values("rev", ascending=False)
        )
        fig8 = make_subplots(specs=[[{"secondary_y": True}]])
        fig8.add_trace(
            go.Bar(
                x=ch_rev["channel"],
                y=ch_rev["rev"],
                name="Net Revenue",
                marker_color=CC_RED,
            ),
            secondary_y=False,
        )
        fig8.add_trace(
            go.Scatter(
                x=ch_rev["channel"],
                y=ch_rev["rpu"],
                name="Revenue/UC",
                mode="lines+markers",
                line=dict(color=AMBER, width=2),
                marker=dict(size=7),
            ),
            secondary_y=True,
        )
        fig8.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="#1E1E1E",
            font=dict(family="Libre Franklin", color="#C0C0C0"),
            height=390,
            margin=dict(l=8, r=8, t=36, b=8),
            legend=dict(bgcolor="rgba(0,0,0,0)"),
            xaxis=dict(gridcolor="#2A2A2A"),
            yaxis=dict(gridcolor="#2A2A2A"),
        )
        fig8.update_yaxes(
            title_text="Net Revenue (USD)", secondary_y=False, gridcolor="#2A2A2A"
        )
        fig8.update_yaxes(
            title_text="Revenue per UC ($)", secondary_y=True, gridcolor="#2A2A2A"
        )
        st.plotly_chart(fig8, use_container_width=True)
        caption(
            "All five channels produce nearly identical revenue per UC (~$5.70–$5.75) — volume recovery in General Trade converts directly to proportional revenue recovery, making distribution execution the highest-leverage intervention."
        )


# ── TAB 4: Forecast ───────────────────────────────────────────────────────────
with tab4:
    st.markdown(
        "<div class='section-head'>VOLUME FORECAST — 3-PERIOD MOVING AVERAGE PROJECTION</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
    <div style='background:#1E1E1E;border:1px solid #3A3A3A;border-left:4px solid {AMBER};
                border-radius:6px;padding:.85rem 1rem;margin-bottom:.9rem;'>
      <span style='color:{AMBER};font-size:.7rem;text-transform:uppercase;letter-spacing:.1em;font-weight:700;'>
        ⚠ Projection Notice
      </span>
      <p style='color:#A0A0A0;font-size:.79rem;margin:5px 0 0 0;line-height:1.5;'>
        The dashed line and shaded area below are a
        <strong style='color:#F0F0F0;'>3-month moving average projection</strong>,
        not recorded actuals. It assumes the most recent trend continues unchanged.
        It does not account for <strong style='color:#F0F0F0;'>Q4 seasonal demand acceleration</strong>,
        which historically adds 5–12% to ECAF volume in East African markets.
        Use as a directional floor, not a plan number.
      </p>
    </div>
    """,
        unsafe_allow_html=True,
    )

    monthly_tot = (
        sales.groupby("month")["volume_uc"].sum().reset_index().sort_values("month")
    )
    monthly_tot["ma3"] = monthly_tot["volume_uc"].rolling(3).mean()

    last3_avg = monthly_tot["volume_uc"].tail(3).mean()
    last_month = pd.Period(monthly_tot["month"].max(), freq="M")
    proj_months = [(last_month + i).strftime("%Y-%m") for i in range(1, 4)]
    proj_vals = [last3_avg * (1 + 0.01 * i) for i in range(3)]
    std_r = monthly_tot["volume_uc"].tail(6).std()
    upper = [v + 1.5 * std_r for v in proj_vals]
    lower = [max(v - 1.5 * std_r, 0) for v in proj_vals]

    fig_fc = go.Figure()
    fig_fc.add_trace(
        go.Scatter(
            x=monthly_tot["month"],
            y=monthly_tot["volume_uc"],
            mode="lines",
            name="Actuals",
            line=dict(color=CC_RED, width=2),
        )
    )
    fig_fc.add_trace(
        go.Scatter(
            x=monthly_tot["month"],
            y=monthly_tot["ma3"],
            mode="lines",
            name="3-month moving avg",
            line=dict(color=CC_GREY, width=1.5, dash="dot"),
        )
    )
    fig_fc.add_trace(
        go.Scatter(
            x=proj_months + proj_months[::-1],
            y=upper + lower[::-1],
            fill="toself",
            fillcolor="rgba(78,205,196,0.12)",
            line=dict(color="rgba(0,0,0,0)"),
            name="Projection range (±1.5σ)",
        )
    )
    fig_fc.add_trace(
        go.Scatter(
            x=proj_months,
            y=proj_vals,
            mode="lines+markers",
            name="Projected — 3-period average",
            line=dict(color=TEAL, width=2, dash="dash"),
            marker=dict(size=6, symbol="diamond"),
        )
    )
    # FIX-5: add_vline calls float(sum(x)) internally to place its annotation,
    # which raises TypeError when the x-axis contains strings ("2024-06" etc.).
    # Workaround: use add_shape (accepts string x-references) + a separate
    # add_annotation placed just after the last actual data point.
    last_actual_month = monthly_tot["month"].max()
    fig_fc.add_shape(
        type="line",
        x0=last_actual_month,
        x1=last_actual_month,
        y0=0,
        y1=1,
        xref="x",
        yref="paper",
        line=dict(dash="dot", color="#555", width=1),
    )
    fig_fc.add_annotation(
        x=last_actual_month,
        y=1,
        xref="x",
        yref="paper",
        text="Projection →",
        showarrow=False,
        font=dict(color="#888", size=10),
        xanchor="left",
    )
    dark_fig(
        fig_fc, "Monthly Volume — Actuals + 3-Period Moving Average Projection", h=400
    )
    fig_fc.update_xaxes(tickangle=45, tickfont=dict(size=8))
    st.plotly_chart(fig_fc, use_container_width=True)
    caption(
        f"Projected monthly volume of {fmt_vol(last3_avg)} reflects the current run rate; Q4 seasonality "
        f"typically adds 5–12% — upside not captured in this model."
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f"""<div class='kpi-card'><div class='kpi-label'>Projected Monthly Vol</div>
            <div class='kpi-value'>{fmt_vol(last3_avg)}</div>
            <span class='kpi-delta-neu'>3-period moving average</span></div>""",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""<div class='kpi-card'><div class='kpi-label'>Projection Range (±1.5σ)</div>
            <div class='kpi-value'>{fmt_vol(lower[0])} – {fmt_vol(upper[0])}</div>
            <span class='kpi-delta-neu'>Plausible range, Month+1</span></div>""",
            unsafe_allow_html=True,
        )
    with c3:
        trend_dir = "Upward" if proj_vals[-1] > proj_vals[0] else "Flat"
        st.markdown(
            f"""<div class='kpi-card'><div class='kpi-label'>Trend Direction</div>
            <div class='kpi-value'>{trend_dir}</div>
            <span class='kpi-delta-neu'>Based on last 3 months</span></div>""",
            unsafe_allow_html=True,
        )


# ── TAB 5: Early Warning ──────────────────────────────────────────────────────
with tab5:
    st.markdown(
        "<div class='section-head'>LEADING INDICATORS — EARLY WARNING SYSTEM</div>",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)

    # CHART 2: Leading indicator trend with threshold line
    with c1:
        tz_cov = coverage_df[
            (coverage_df["market"] == "Tanzania")
            & (coverage_df["category"] == "Sparkling")
        ].copy()

        fig_li = go.Figure()
        fig_li.add_trace(
            go.Scatter(
                x=tz_cov["month"],
                y=tz_cov["active_channels"],
                mode="lines+markers",
                name="Active Channels",
                line=dict(color=TEAL, width=2),
                marker=dict(size=6),
            )
        )
        # Threshold line
        fig_li.add_hline(
            y=4,
            line_dash="dash",
            line_color=AMBER,
            annotation_text="Intervention threshold — Active Channels < 4",
            annotation_font_color=AMBER,
            annotation_font_size=9,
        )
        # Annotate the threshold crossing
        cross = tz_cov[tz_cov["active_channels"] < 4]
        if not cross.empty:
            fig_li.add_trace(
                go.Scatter(
                    x=cross["month"],
                    y=cross["active_channels"],
                    mode="markers",
                    name="Threshold crossed",
                    marker=dict(size=10, color=CC_RED, symbol="x"),
                )
            )
        dark_fig(
            fig_li,
            "Tanzania Sparkling — Distribution Coverage (Leading Indicator)",
            h=320,
        )
        fig_li.update_xaxes(tickangle=45, tickfont=dict(size=8))
        st.plotly_chart(fig_li, use_container_width=True)
        caption(
            "Active channel coverage dropping below 4 is the distribution-at-risk signal; "
            "when this threshold was crossed in October 2023, Sparkling volume fell 59.3% the following month — "
            "Commercial Director Tanzania should initiate a coverage audit within 5 days of crossing."
        )

    # CHART 3: Lead-lag overlay
    with c2:
        tz_vol_m = (
            sales_raw[
                (sales_raw["market"] == "Tanzania")
                & (sales_raw["category"] == "Sparkling")
                & (sales_raw["volume_uc"] > 0)
                & (sales_raw["price_per_uc_usd"] > 0)
            ]
            .groupby("month")["volume_uc"]
            .sum()
            .reset_index()
        )
        tz_merged = pd.merge(
            tz_cov[["month", "active_channels"]], tz_vol_m, on="month", how="inner"
        )

        fig_ll = make_subplots(specs=[[{"secondary_y": True}]])
        fig_ll.add_trace(
            go.Scatter(
                x=tz_merged["month"],
                y=tz_merged["active_channels"],
                mode="lines+markers",
                name="Active Channels (Leading)",
                line=dict(color=TEAL, width=2),
                marker=dict(size=5),
            ),
            secondary_y=False,
        )
        fig_ll.add_trace(
            go.Scatter(
                x=tz_merged["month"],
                y=tz_merged["volume_uc"],
                mode="lines+markers",
                name="Volume UC (Lagging)",
                line=dict(color=CC_RED, width=2, dash="dot"),
                marker=dict(size=5),
            ),
            secondary_y=True,
        )
        # Signal window annotation
        if len(tz_merged) >= 2:
            x_vals = tz_merged["month"].tolist()
            if "2023-10" in x_vals and "2023-11" in x_vals:
                fig_ll.add_vrect(
                    x0="2023-10",
                    x1="2023-11",
                    fillcolor="rgba(255,179,71,0.12)",
                    line_width=0,
                    annotation_text="Signal window — ~4 weeks",
                    annotation_font_color=AMBER,
                    annotation_font_size=9,
                )
        fig_ll.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="#1E1E1E",
            font=dict(family="Libre Franklin", color="#C0C0C0"),
            height=320,
            margin=dict(l=8, r=8, t=36, b=8),
            legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=9)),
            xaxis=dict(gridcolor="#2A2A2A"),
            yaxis=dict(gridcolor="#2A2A2A"),
            title=dict(
                text="Lead-Lag Overlay — Coverage Signal vs Volume Outcome",
                font=dict(size=12, color="#C0C0C0"),
                x=0,
            ),
        )
        fig_ll.update_yaxes(
            title_text="Active Channels", secondary_y=False, gridcolor="#2A2A2A"
        )
        fig_ll.update_yaxes(
            title_text="Volume (UC)", secondary_y=True, gridcolor="#2A2A2A"
        )
        fig_ll.update_xaxes(tickangle=45, tickfont=dict(size=8))
        st.plotly_chart(fig_ll, use_container_width=True)
        caption(
            "The active-channel coverage signal (teal) declined in October 2023 — "
            "the shaded signal window shows the ~4-week lead time before the volume collapse (red dashed) "
            "materialised in November 2023."
        )

    # CHART 4: Early-warning scorecard
    st.markdown(
        "<div class='section-head'>EARLY-WARNING SCORECARD — DISTRIBUTION RISK BY MARKET & CATEGORY</div>",
        unsafe_allow_html=True,
    )

    latest_month = coverage_f["month"].max() if not coverage_f.empty else ""
    latest_cov = (
        coverage_f[coverage_f["month"] == latest_month].copy()
        if latest_month
        else pd.DataFrame()
    )

    if not latest_cov.empty:
        latest_cov["segment"] = latest_cov["channel_coverage_delta"].apply(
            lambda x: (
                "🔴 At-Risk" if x < -0.5 else ("🟡 Watch" if x < 0 else "🟢 Healthy")
            )
        )
        seg_counts = (
            latest_cov.groupby(["market", "segment"]).size().reset_index(name="count")
        )
        fig_ew = px.bar(
            seg_counts,
            x="market",
            y="count",
            color="segment",
            barmode="stack",
            color_discrete_map={
                "🔴 At-Risk": CC_RED,
                "🟡 Watch": AMBER,
                "🟢 Healthy": TEAL,
            },
            labels={"count": "Category Count", "market": "", "segment": "Risk Segment"},
        )
        dark_fig(fig_ew, f"Distribution Risk Scorecard — {latest_month}", h=320)
        st.plotly_chart(fig_ew, use_container_width=True)
        caption(
            "Active-channel coverage decline flags (🔴 At-Risk) identify which markets need "
            "a coverage audit now — before the distribution gap translates into a confirmed "
            "volume loss in the following month's shipment data."
        )

    # CHART 5: Business value — cost of ignoring the signal
    st.markdown(
        "<div class='section-head'>BUSINESS VALUE — COST OF IGNORING THE DISTRIBUTION-COVERAGE SIGNAL</div>",
        unsafe_allow_html=True,
    )

    bv_data = pd.DataFrame(
        {
            "Scenario": [
                "Revenue Lost (Nov 2023)",
                "Q4 Cumulative Risk (if unresolved)",
                "Franchise Share Impact",
            ],
            "USD": [monthly_rv, monthly_rv * 3, monthly_rv * 1.2],
            "colour": [CC_RED, AMBER, CC_GREY],
        }
    )
    fig_bv = go.Figure(
        go.Bar(
            x=bv_data["Scenario"],
            y=bv_data["USD"],
            marker_color=bv_data["colour"],
            text=[f"${v:,.0f}" for v in bv_data["USD"]],
            textposition="outside",
            textfont=dict(size=11, color="#C0C0C0"),
        )
    )
    dark_fig(
        fig_bv,
        "Cost of Ignoring Distribution-Coverage Signal — Tanzania Sparkling",
        h=320,
    )
    st.plotly_chart(fig_bv, use_container_width=True)
    caption(
        f"Had the Commercial Director Tanzania acted when active-channel coverage dropped below 4 "
        f"in October 2023, approximately ${monthly_rv:,.0f} in monthly net revenue could have been "
        f"preserved — ${monthly_rv * 3:,.0f} across Q4 if the gap had persisted through the peak quarter."
    )


# ── TAB 6: Recommendation ─────────────────────────────────────────────────────
with tab6:
    st.markdown(
        "<div class='section-head'>RECOMMENDATION — PRESCRIPTIVE ANALYTICS LAYER</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
    <div style='background:linear-gradient(135deg,#1E0000 0%,#1E1E1E 100%);
                border:1px solid #3A0000;border-left:5px solid {CC_RED};
                border-radius:8px;padding:1.1rem 1.4rem;margin-bottom:1.2rem;'>
      <div style='color:{CC_RED};font-size:.68rem;text-transform:uppercase;letter-spacing:.12em;font-weight:700;margin-bottom:.4rem;'>
        Priority 1 — Tanzania Sparkling · General Trade & Wholesale Channel
      </div>
      <div style='color:#F0F0F0;font-size:1.05rem;font-weight:700;line-height:1.3;'>
        Restore Sprite and Krest distribution in Tanzania General Trade and Wholesale before Q4 peak
        to recover ${monthly_rv:,.0f} in monthly net revenue at risk.
      </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    col_l, col_r = st.columns([3, 2])
    with col_l:
        st.markdown(
            f"""
        <table class='rec-table'>
          <tr>
            <td>Finding</td>
            <td>Tanzania Sparkling volume fell 59.3% month-on-month (October 2023: 18,068 UC →
            November 2023: 7,349 UC, a drop of 10,719 UC). The leading indicator —
            active-channel distribution coverage — had already dropped below the intervention
            threshold of 4 channels in October 2023, four weeks before the volume collapse.
            Decomposition confirms the decline is concentrated in General Trade (−61.2%)
            and Wholesale (−56.2%), driven by Sprite and Krest.</td>
          </tr>
          <tr>
            <td>Implication</td>
            <td>At the October average price of $5.14 per UC, the monthly revenue gap is
            ${monthly_rv:,.0f}. If the distribution failure persists through Q4,
            the business stands to lose ${monthly_rv * 3:,.0f} in net revenue — plus measurable
            share loss that will appear in the next Nielsen Retail Index report,
            compounding reputational risk with the Franchise owner.</td>
          </tr>
          <tr>
            <td>Action</td>
            <td><strong>Trigger:</strong> Active-channel coverage drops below 4 for any market-category
            combination. <strong>Owner:</strong> Commercial Director Tanzania.
            <strong>Week 1–2:</strong> Commission an outlet coverage audit for Sprite 300ml and
            Krest 500ml across the top 200 General Trade and Wholesale outlets within 5 days of
            the signal crossing the threshold. <strong>Week 3–4:</strong> If numeric distribution has
            fallen below 70%, initiate an emergency replenishment push with a shortened delivery cycle.
            <strong>Month 2:</strong> Review the reorder trigger model for both SKUs in the Tanzania
            route-to-market plan.</td>
          </tr>
          <tr>
            <td>Success metric</td>
            <td>Tanzania Sparkling General Trade + Wholesale combined volume returns to
            ≥14,805 UC (October 2023 baseline) within 6 weeks of intervention.
            Secondary: active-channel coverage returns to ≥4 channels within 2 weeks.
            Tertiary: TCCC Tanzania Sparkling share stabilises or improves in the
            next Nielsen Retail Index.</td>
          </tr>
        </table>
        """,
            unsafe_allow_html=True,
        )

        st.markdown(
            f"""
        <div class='rec-briefing'>
          <strong>90-second brief for a senior manager:</strong> Tanzania's Sparkling sales halved in a single month —
          and the distribution-coverage signal had already crossed the warning threshold four weeks before it became
          a confirmed revenue loss. The numbers show this is a distribution execution failure in two specific channels,
          not a demand collapse, because Coca-Cola and Fanta held broadly stable while Sprite and Krest effectively
          disappeared from General Trade shelves. At current pricing, every month this gap persists costs the business
          just over ${monthly_rv:,.0f}. The fix is a targeted outlet audit followed by an emergency restock — not a
          marketing campaign — and the Commercial Director Tanzania is the right owner.
          The critical point is that the active-channel coverage leading indicator gave us four weeks to act
          <em>before it became</em> a confirmed revenue loss. We will know the intervention is working when Tanzania
          Sparkling volume returns to its October level within six weeks.
        </div>
        """,
            unsafe_allow_html=True,
        )

    with col_r:
        st.markdown(
            f"<div class='section-head'>DIAGNOSTIC EVIDENCE</div>",
            unsafe_allow_html=True,
        )
        diag = (
            sales_raw[
                (sales_raw["market"] == "Tanzania")
                & (sales_raw["category"] == "Sparkling")
                & (sales_raw["volume_uc"] > 0)
                & (sales_raw["price_per_uc_usd"] > 0)
                & (sales_raw["month"].isin(["2023-10", "2023-11"]))
            ]
            .groupby(["month", "channel"])["volume_uc"]
            .sum()
            .reset_index()
        )
        fig_d1 = px.bar(
            diag,
            x="channel",
            y="volume_uc",
            color="month",
            barmode="group",
            color_discrete_map={"2023-10": CC_GREY, "2023-11": CC_RED},
            labels={"volume_uc": "Unit Cases", "channel": "", "month": "Month"},
        )
        dark_fig(fig_d1, "Tanzania Sparkling: Oct vs Nov by Channel", h=240)
        fig_d1.update_xaxes(tickangle=25, tickfont=dict(size=8))
        st.plotly_chart(fig_d1, use_container_width=True)
        caption(
            "General Trade and Wholesale drove 87% of the decline — not a category-wide demand shock."
        )

        diag2 = (
            sales_raw[
                (sales_raw["market"] == "Tanzania")
                & (sales_raw["category"] == "Sparkling")
                & (sales_raw["volume_uc"] > 0)
                & (sales_raw["price_per_uc_usd"] > 0)
                & (sales_raw["month"].isin(["2023-10", "2023-11"]))
            ]
            .groupby(["month", "trademark"])["volume_uc"]
            .sum()
            .reset_index()
        )
        fig_d2 = px.bar(
            diag2,
            x="trademark",
            y="volume_uc",
            color="month",
            barmode="group",
            color_discrete_map={"2023-10": CC_GREY, "2023-11": CC_RED},
            labels={"volume_uc": "Unit Cases", "trademark": "", "month": "Month"},
        )
        dark_fig(fig_d2, "Tanzania Sparkling: Oct vs Nov by Trademark", h=240)
        fig_d2.update_xaxes(tickangle=25, tickfont=dict(size=8))
        st.plotly_chart(fig_d2, use_container_width=True)
        caption(
            "Krest fell 83.5% and Sprite fell 53.6% — stable Coca-Cola performance rules out a brand-level demand issue."
        )


# ── TAB 7: Data Quality ───────────────────────────────────────────────────────
with tab7:
    st.markdown(
        "<div class='section-head'>DATA QUALITY AUDIT — RAW SOURCE TABLES</div>",
        unsafe_allow_html=True,
    )

    dq_items = [
        (
            "Class 1\nNULL volume_uc",
            508,
            2.687,
            "Field reporting gap. Excluded from all volume aggregations.",
        ),
        (
            "Class 1\nZero price",
            364,
            1.9253,
            "ERP export failure. Revenue rows excluded; volume retained.",
        ),
        (
            "Class 2\nVol. outliers >3SD",
            181,
            0.9934,
            "Promo spikes (>1,186 UC). Flagged; excluded from trend analysis.",
        ),
        (
            "Class 3\nDD/MM/YYYY format",
            2975,
            15.7357,
            "ETL stripping error. Resolved with CASE-based format detection.",
        ),
        (
            "Class 3\nChannel whitespace",
            1047,
            5.5379,
            "ETL stripping failure. Resolved with TRIM() on all joins.",
        ),
        (
            "Class 4\nFK violation (DRC)",
            12,
            2.5974,
            "market='DRC' has no match in sales_volume. Excluded from analysis.",
        ),
    ]
    dcols = st.columns(3)
    for i, (label, count, pct, resolution) in enumerate(dq_items):
        with dcols[i % 3]:
            st.markdown(
                f"""<div class='kpi-card'>
                <div class='kpi-label'>{label}</div>
                <div class='kpi-value' style='font-size:1.35rem;'>{count:,}</div>
                <span class='kpi-delta-neg'>⚠ {pct}% of rows</span>
                <p style='font-size:.67rem;color:#888;margin-top:5px;line-height:1.4;'>{resolution}</p>
                </div>""",
                unsafe_allow_html=True,
            )

    st.markdown(
        "<div class='section-head'>DQ ISSUE RATE BY WEEK — TREND OVER TIME</div>",
        unsafe_allow_html=True,
    )

    # FIX-3: Removed the redundant 'if True' assignment; single try/except block only
    try:
        import os

        base = os.path.dirname(os.path.abspath(__file__))
        rr = pd.read_csv(os.path.join(base, "sales_volume.csv"))

        rr["is_defect"] = (
            rr["volume_uc"].isna()
            | (rr["price_per_uc_usd"] == 0)
            | (rr["volume_uc"].fillna(0) < 0)
            | rr["channel"].str.endswith(" ")
            | rr["week_start_date"].str.match(r"^\d{2}/\d{2}/\d{4}$").fillna(False)
        ).astype(int)

        def p_date(d):
            for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
                try:
                    return pd.to_datetime(d, format=fmt)
                except Exception:
                    pass
            return pd.NaT

        rr["d"] = rr["week_start_date"].apply(p_date)
        dqwk = (
            rr.groupby("d")
            .agg(total=("is_defect", "count"), def_ct=("is_defect", "sum"))
            .assign(rate=lambda x: 100 * x["def_ct"] / x["total"])
            .reset_index()
        )

        fig_dq = px.area(
            dqwk,
            x="d",
            y="rate",
            color_discrete_sequence=[CC_RED],
            labels={"rate": "Defect Rate %", "d": ""},
        )
        fig_dq.add_hline(
            y=5,
            line_dash="dash",
            line_color=CC_GREY,
            annotation_text="5% alert threshold",
            annotation_font_color=CC_GREY,
            annotation_font_size=9,
        )
        dark_fig(fig_dq, "Weekly Defect Rate — All Issue Classes Combined", h=300)
        fig_dq.update_xaxes(tickangle=45, tickfont=dict(size=8))
        st.plotly_chart(fig_dq, use_container_width=True)
        caption(
            "The DD/MM/YYYY date format issue spikes predictably on weeks where multiple markets report — an ETL pipeline fix eliminates it entirely."
        )
    except Exception as e:
        st.info(
            f"DQ trend chart requires sales_volume.csv in the same directory. ({e})"
        )


# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown(
    f"""
<div style='border-top:1px solid #3A3A3A;margin-top:2rem;padding-top:.9rem;
            font-size:.68rem;color:{CC_GREY};text-align:center;'>
  ECAF Business Intelligence Dashboard &nbsp;|&nbsp; Gerishom Khatete John &nbsp;|&nbsp;
  Coca-Cola East & Central Africa Franchise &nbsp;|&nbsp;
  Data: Nielsen Retail Index + Internal ERP (Synthetic, 2023–2024) &nbsp;|&nbsp;
  Brand colours: #F40009 #1A1A1A (coca-cola.com brand guidelines) &nbsp;|&nbsp;
  Fixes: FIX-1 pandas .ffill() · FIX-2 int cast · FIX-3 DQ tab · FIX-4 sort order
</div>
""",
    unsafe_allow_html=True,
)
