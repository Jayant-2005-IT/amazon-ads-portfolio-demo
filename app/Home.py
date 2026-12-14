from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from eco_dashboard.dashboard_common import load_dsr_daily, sidebar_data_controls
from eco_dashboard.dashboard_ui import GREEN, ORANGE, POUND, gbp, page_header, ratio_percent, show_chart

st.set_page_config(page_title="Amazon UK | Sales & PPC", layout="wide")
dsr = load_dsr_daily().sort_values("date")
if dsr.empty:
    st.info("No daily sales data is available.")
    st.stop()

end_date = dsr["date"].max()
page_header(
    "Amazon UK Sales & PPC",
    "Track sales and ad spend, compare the paid and organic mix, and see how performance varies by hour.",
    "Performance overview",
    f"{dsr['date'].min():%d %b} to {end_date:%d %b %Y}",
)
sidebar_data_controls()

period_options = {"All dates": None, "Last 28 days": 28, "Last 7 days": 7}
period = st.segmented_control(
    "Reporting period", list(period_options), default="All dates", required=True,
    label_visibility="collapsed",
)
days = period_options[period]
view = dsr if days is None else dsr.loc[dsr["date"] >= end_date - pd.Timedelta(days=days - 1)]
st.caption(f"Showing {view['date'].min():%d %b} to {view['date'].max():%d %b %Y}")

total_sales = view["total_sales"].sum()
ad_spend = view["ads_spend"].sum()
organic_sales = view["organic_sales"].sum()
paid_sales = view["ads_sales"].sum()
cards = st.columns(4, gap="small")
cards[0].metric("Total sales", gbp(total_sales), border=True)
cards[1].metric("Ad spend", gbp(ad_spend), border=True)
cards[2].metric("TACOS", ratio_percent(ad_spend, total_sales), border=True, help="Ad spend divided by total sales for the selected period.")
cards[3].metric("Organic share", ratio_percent(organic_sales, total_sales), border=True, help="Organic sales divided by total sales for the selected period.")

trend_col, mix_col = st.columns([1.8, 1], gap="medium")
with trend_col, st.container(border=True, key="panel-sales-trend"):
    st.subheader("Sales and ad spend")
    trend = go.Figure()
    for column, label, color in (
        ("total_sales", "Total sales", GREEN),
        ("ads_spend", "Ad spend", ORANGE),
    ):
        trend.add_trace(go.Scatter(
            x=view["date"], y=view[column], name=label, mode="lines",
            line=dict(color=color, width=2.5),
            hovertemplate=f"{POUND}%{{y:,.0f}}",
        ))
    trend.update_layout(hovermode="x unified", yaxis_tickprefix=POUND)
    show_chart(trend, height=310)

with mix_col, st.container(border=True, key="panel-sales-mix"):
    st.subheader("Sales mix")
    if paid_sales > 0 or organic_sales > 0:
        mix = go.Figure(go.Pie(
            labels=["Organic", "Ad-attributed"],
            values=[organic_sales, paid_sales],
            hole=0.66, sort=False, textinfo="percent",
            marker=dict(colors=[GREEN, ORANGE]),
            hovertemplate=f"%{{label}}: {POUND}%{{value:,.0f}}<extra></extra>",
        ))
        show_chart(mix, height=310)
    else:
        st.info("No sales in this period.")

st.subheader("Explore the dashboard")
links = st.columns(3, gap="medium")
for slot, (path, title, description) in zip(links, (
    ("pages/1_Day_on_Day.py", "Daily trends", "Compare sales, spend, and efficiency."),
    ("pages/3_Hourly_Patterns.py", "Hourly order demand", "Find the busiest hours in UK local time."),
    ("pages/4_Hourly_PPC_Analysis.py", "Hourly PPC analysis", "Compare campaign efficiency by weekday and hour."),
)):
    with slot, st.container(border=True):
        st.page_link(path, label=title)
        st.caption(description)
