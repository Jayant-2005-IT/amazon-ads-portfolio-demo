from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from eco_dashboard.ppc_pipeline import (
    PPC_RAW_SOURCE,
    load_ppc_campaign_hourly,
    render_ppc_sidebar_controls,
)

st.set_page_config(page_title="Hourly PPC Dayparting | Portfolio Demo", layout="wide")
st.title("⚡ Hourly PPC & Weekday Pattern Inspector")
st.caption("Portfolio demo | Synthetic data")

render_ppc_sidebar_controls()
ppc_camp = load_ppc_campaign_hourly()

if ppc_camp.empty:
    st.info(
        f"No hourly PPC data found. Drop your 28-day Amazon Ads Hourly Campaign report "
        f"(`.xlsx` or `.csv`) into `{PPC_RAW_SOURCE}` and click **🔄 Rebuild PPC Hourly Data** in the sidebar."
    )
    st.stop()

# --- Sidebar Filters ---
with st.sidebar:
    st.subheader("Filters")
    min_date = ppc_camp["date"].min().date()
    max_date = ppc_camp["date"].max().date()
    date_range = st.date_input("Date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)

    portfolios = ["All"] + sorted(ppc_camp["portfolio_name"].unique().tolist())
    selected_portfolio = st.selectbox("Portfolio", portfolios)

    if selected_portfolio != "All":
        avail_campaigns = sorted(ppc_camp.loc[ppc_camp["portfolio_name"] == selected_portfolio, "campaign_name"].unique())
    else:
        avail_campaigns = sorted(ppc_camp["campaign_name"].unique())

    selected_campaigns = st.multiselect("Campaigns (optional)", avail_campaigns)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_dt, end_dt = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
else:
    start_dt = end_dt = pd.to_datetime(date_range[0])

mask = ppc_camp["date"].between(start_dt, end_dt)
if selected_portfolio != "All":
    mask &= ppc_camp["portfolio_name"] == selected_portfolio
if selected_campaigns:
    mask &= ppc_camp["campaign_name"].isin(selected_campaigns)

filtered = ppc_camp.loc[mask].copy()
if filtered.empty:
    st.warning("No data matches the current filters.")
    st.stop()

# Aggregate to (date, hour)
grouped = filtered.groupby(["date", "hour"], as_index=False)[
    ["impressions", "clicks", "spend", "ppc_sales", "ppc_orders"]
].sum()

grouped["date_str"] = grouped["date"].dt.strftime("%Y-%m-%d")
grouped["weekday"] = grouped["date"].dt.day_name()
grouped["hour_str"] = grouped["hour"].apply(lambda h: f"{h:02d}:00")

# Compute ratios
grouped["cpc"] = np.where(grouped["clicks"] > 0, grouped["spend"] / grouped["clicks"], 0.0)
grouped["acos_pct"] = np.where(grouped["ppc_sales"] > 0, grouped["spend"] / grouped["ppc_sales"] * 100, 0.0)
grouped["roas"] = np.where(grouped["spend"] > 0, grouped["ppc_sales"] / grouped["spend"], 0.0)

# ==============================================================================
# SECTION 1: Specific Hour Comparison across Selected Date Range
# ==============================================================================
st.subheader("1. Metric Comparison at Particular Hour(s) Across Dates")
col_h1, col_h2 = st.columns([1, 2])
with col_h1:
    selected_hours = st.multiselect(
        "Select Hour(s) of Day (00:00 to 23:00):",
        options=list(range(24)),
        default=[12, 13, 18, 19, 20],
        format_func=lambda h: f"{h:02d}:00",
    )

if not selected_hours:
    st.warning("Please select at least one hour above.")
    st.stop()

sub_hour_df = grouped[grouped["hour"].isin(selected_hours)].copy()
sub_hour_df["Hour Label"] = sub_hour_df["hour"].apply(lambda h: f"{h:02d}:00")

fig_hour_comp = make_subplots(
    rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.03,
    subplot_titles=("Spend (£)", "PPC Sales (£)", "CPC (£)", "ACOS (%)")
)

for idx, (m_col, m_title) in enumerate([
    ("spend", "Spend (£)"),
    ("ppc_sales", "PPC Sales (£)"),
    ("cpc", "CPC (£)"),
    ("acos_pct", "ACOS (%)")
], start=1):
    fig_hour_comp.add_trace(
        go.Scatter(
            x=sub_hour_df["date"], y=sub_hour_df[m_col],
            mode="lines+markers", name=m_title,
            marker=dict(size=4)
        ),
        row=idx, col=1
    )
    fig_hour_comp.update_yaxes(title_text=m_title, row=idx, col=1)

fig_hour_comp.update_layout(height=650, hovermode="x unified", showlegend=False, margin=dict(l=60, r=20, t=30, b=30))
st.plotly_chart(fig_hour_comp, width="stretch")

# ==============================================================================
# SECTION 2: Weekday Pattern Inspector (Single Chart + Specific Date Range Filter)
# ==============================================================================
st.markdown("---")
st.subheader("2. Weekday Aggregated Hourly Pattern (Single Chart)")
st.caption("Filter by date range and select a day of the week to combine all matching occurrences (e.g., all Thursdays) on a single multi-metric chart across 24 hours.")

col_f1, col_f2, col_f3 = st.columns([1.2, 1, 2])

with col_f1:
    sec2_min_date = grouped["date"].min().date()
    sec2_max_date = grouped["date"].max().date()
    sec2_date_range = st.date_input(
        "Filter Date Range:",
        value=(sec2_min_date, sec2_max_date),
        min_value=sec2_min_date,
        max_value=sec2_max_date,
        key="sec2_dates"
    )

with col_f2:
    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    selected_weekday = st.selectbox("Select Day of Week:", options=weekday_order, index=3)

METRICS_MAP = {
    "spend": "Spend (£)",
    "ppc_sales": "PPC Sales (£)",
    "cpc": "CPC (£)",
    "acos_pct": "ACOS (%)",
    "roas": "ROAS",
    "clicks": "Clicks",
    "ppc_orders": "PPC Orders"
}

with col_f3:
    selected_weekday_metrics = st.multiselect(
        "Select Metrics to Compare Together:",
        options=list(METRICS_MAP.keys()),
        default=["spend", "ppc_sales", "acos_pct", "cpc"],
        format_func=lambda m: METRICS_MAP[m],
        key="sec2_metrics"
    )

if not selected_weekday_metrics:
    st.warning("Please select at least one metric above.")
    st.stop()

if isinstance(sec2_date_range, tuple) and len(sec2_date_range) == 2:
    s2_start, s2_end = pd.to_datetime(sec2_date_range[0]), pd.to_datetime(sec2_date_range[1])
else:
    s2_start = s2_end = pd.to_datetime(sec2_date_range[0])

# Filter grouped data by Section 2 date range and weekday
sec2_mask = grouped["date"].between(s2_start, s2_end) & (grouped["weekday"] == selected_weekday)
weekday_df = grouped[sec2_mask].copy()

if weekday_df.empty:
    st.warning(f"No data available for {selected_weekday}s in the selected date range.")
else:
    # Average metrics across all matching weekday dates per hour
    weekday_agg = (
        weekday_df.groupby("hour", as_index=False)[
            ["spend", "ppc_sales", "clicks", "ppc_orders"]
        ]
        .mean()
    )
    weekday_agg["cpc"] = np.where(weekday_agg["clicks"] > 0, weekday_agg["spend"] / weekday_agg["clicks"], 0.0)
    weekday_agg["acos_pct"] = np.where(weekday_agg["ppc_sales"] > 0, weekday_agg["spend"] / weekday_agg["ppc_sales"] * 100, 0.0)
    weekday_agg["roas"] = np.where(weekday_agg["spend"] > 0, weekday_agg["ppc_sales"] / weekday_agg["spend"], 0.0)

    # Build a SINGLE chart comparing all selected metrics across 0..23 hours
    fig_single_chart = go.Figure()
    palette = px.colors.qualitative.Bold

    for idx, m_key in enumerate(selected_weekday_metrics):
        fig_single_chart.add_trace(
            go.Scatter(
                x=weekday_agg["hour"],
                y=weekday_agg[m_key],
                mode="lines+markers",
                name=METRICS_MAP[m_key],
                line=dict(width=2.5, color=palette[idx % len(palette)]),
                marker=dict(size=6)
            )
        )

    fig_single_chart.update_xaxes(tickmode="linear", tick0=0, dtick=1, title_text="Hour of Day (00:00 - 23:00)")
    fig_single_chart.update_yaxes(title_text="Metric Value")
    fig_single_chart.update_layout(
        title=f"Average Hourly Pattern for All {selected_weekday}s ({s2_start.strftime('%Y-%m-%d')} to {s2_end.strftime('%Y-%m-%d')})",
        height=500,
        hovermode="x unified",
        margin=dict(l=60, r=20, t=50, b=40)
    )
    st.plotly_chart(fig_single_chart, width="stretch")

# ==============================================================================
# SECTION 3: Detailed Data Table
# ==============================================================================
with st.expander("View Underlying Hourly Data Table"):
    st.dataframe(
        grouped[["date_str", "weekday", "hour_str", "spend", "cpc", "ppc_sales", "acos_pct", "roas", "clicks", "ppc_orders"]]
        .rename(columns={
            "date_str": "Date", "weekday": "Day", "hour_str": "Hour",
            "spend": "Spend (£)", "cpc": "CPC (£)", "ppc_sales": "Sales (£)",
            "acos_pct": "ACOS (%)", "roas": "ROAS", "clicks": "Clicks", "ppc_orders": "Orders"
        }),
        width="stretch", hide_index=True
    )
