from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from eco_dashboard.dashboard_common import load_dsr_daily, sidebar_data_controls
from eco_dashboard.dashboard_ui import GREEN, PALETTE, POUND, WEEKDAYS, date_window, page_header, show_chart

st.set_page_config(page_title="Day on Day | Amazon UK", layout="wide")
page_header("Daily performance", "Compare sales, ad spend and efficiency over the selected period.", "Sales and spend")

df = load_dsr_daily().sort_values("date")
if df.empty:
    st.info("No daily sales data is available.")
    st.stop()

CURRENCY_METRICS = {
    "total_sales": "Total sales",
    "ads_sales": "Ad-attributed sales",
    "organic_sales": "Organic sales",
    "ads_spend": "Ad spend",
}
PERCENT_METRICS = {
    "tacos": "TACOS",
    "acos": "ACOS",
    "organic_sales_pct": "Organic sales share",
    "total_cvr": "Total conversion rate",
}

with st.sidebar:
    st.subheader("Filters")
    start, end = date_window(df["date"], "daily_dates")
    chosen_currency = st.multiselect(
        f"Currency metrics ({POUND})", list(CURRENCY_METRICS),
        default=["total_sales", "ads_spend"], format_func=CURRENCY_METRICS.__getitem__,
    )
    chosen_percent = st.multiselect(
        "Percentage metrics", list(PERCENT_METRICS),
        default=["tacos"], format_func=PERCENT_METRICS.__getitem__,
    )
    smooth = st.toggle("7-day rolling average")
sidebar_data_controls()

view = df.loc[df["date"].between(pd.Timestamp(start), pd.Timestamp(end))]
if view.empty:
    st.info("No sales data matches the selected dates.")
    st.stop()

with st.container(border=True, key="panel-daily-trend"):
    st.subheader("Daily trend")
    if not chosen_currency and not chosen_percent:
        st.info("Select at least one metric in Filters.")
    else:
        fig = go.Figure()
        for column in chosen_currency + chosen_percent:
            currency = column in CURRENCY_METRICS
            values = view[column] if currency else view[column].mul(100)
            if smooth:
                values = values.rolling(7, min_periods=1).mean()
            fig.add_trace(go.Scatter(
                x=view["date"], y=values,
                name=(CURRENCY_METRICS if currency else PERCENT_METRICS)[column],
                yaxis="y2" if chosen_currency and not currency else "y",
                mode="lines", line=dict(width=2.5, dash="solid" if currency else "dot"),
                hovertemplate=f"{POUND}%{{y:,.0f}}" if currency else "%{y:.1f}%",
            ))
        fig.update_layout(
            hovermode="x unified",
            yaxis=dict(tickprefix=POUND if chosen_currency else "", ticksuffix="" if chosen_currency else "%"),
            yaxis2=dict(overlaying="y", side="right", ticksuffix="%", showgrid=False),
        )
        show_chart(fig, height=415)

with st.container(border=True, key="panel-weekday-bars"):
    st.subheader("Average by weekday")
    weekday = view.groupby("day_name")[["total_sales", "ads_spend"]].mean().reindex(WEEKDAYS)
    bars = go.Figure()
    for index, column in enumerate(("total_sales", "ads_spend")):
        bars.add_trace(go.Bar(
            x=[day[:3] for day in WEEKDAYS], y=weekday[column],
            name=CURRENCY_METRICS[column], marker_color=GREEN if index == 0 else PALETTE[2],
            hovertemplate=f"{POUND}%{{y:,.0f}}",
        ))
    bars.update_layout(barmode="group", hovermode="x unified", yaxis_tickprefix=POUND)
    show_chart(bars, height=305)

with st.expander("Daily report data"):
    st.dataframe(view.drop(columns="__source_file", errors="ignore"), hide_index=True, width="stretch")
