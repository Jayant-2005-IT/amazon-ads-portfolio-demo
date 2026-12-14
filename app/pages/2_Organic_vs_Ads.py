from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from eco_dashboard.dashboard_common import load_dsr_daily, sidebar_data_controls
from eco_dashboard.dashboard_ui import BLUE, GREEN, ORANGE, POUND, date_window, page_header, ratio_percent, show_chart

st.set_page_config(page_title="Organic vs Ads | Amazon UK", layout="wide")
page_header("Organic vs ads", "See how organic traffic and advertising contribute to sales and orders.", "Channel performance")

df = load_dsr_daily().sort_values("date")
if df.empty:
    st.info("No daily sales data is available.")
    st.stop()
with st.sidebar:
    st.subheader("Filters")
    start, end = date_window(df["date"], "organic_dates")
sidebar_data_controls()

view = df.loc[df["date"].between(pd.Timestamp(start), pd.Timestamp(end))]
if view.empty:
    st.info("No data matches the selected dates.")
    st.stop()

for card, metric in zip(st.columns(3, gap="small"), ("sales", "sessions", "orders")):
    card.metric(
        f"Organic {metric} share",
        ratio_percent(view[f"organic_{metric}"].sum(), view[f"total_{metric}"].sum()),
        border=True,
    )

mix_tab, traffic_tab, conversion_tab, explorer_tab = st.tabs(
    ["Organic share", "Traffic", "Order value & conversion", "Explore metrics"]
)
with mix_tab, st.container(border=True, key="panel-organic-mix"):
    st.subheader("Organic share over time")
    mix = go.Figure()
    for metric in ("sales", "sessions", "orders"):
        mix.add_trace(go.Scatter(
            x=view["date"], y=view[f"organic_{metric}_pct"], name=metric.title(),
            mode="lines", hovertemplate="%{y:.1%}",
        ))
    mix.update_layout(yaxis_tickformat=".0%", hovermode="x unified")
    show_chart(mix, height=365)

with traffic_tab, st.container(border=True, key="panel-traffic"):
    st.subheader("Sessions and ad clicks")
    traffic = go.Figure()
    for column, label, color in (
        ("total_sessions", "Total sessions", BLUE),
        ("organic_sessions", "Organic sessions", GREEN),
        ("ads_clicks", "Ad clicks", ORANGE),
    ):
        traffic.add_trace(go.Scatter(
            x=view["date"], y=view[column], name=label, mode="lines", line_color=color,
        ))
    traffic.update_layout(hovermode="x unified", yaxis_tickformat=",")
    show_chart(traffic, height=365)

with conversion_tab:
    charts = st.columns(2)
    for slot, suffix, title, tick, hover in (
        (charts[0], "aov", "Average order value", dict(tickprefix=POUND), f"{POUND}%{{y:,.2f}}"),
        (charts[1], "cvr", "Conversion rate", dict(tickformat=".0%"), "%{y:.1%}"),
    ):
        with slot, st.container(border=True, key=f"panel-{suffix}"):
            st.subheader(title)
            fig = go.Figure()
            for prefix, label, color in (("organic", "Organic", GREEN), ("ads", "Ads", ORANGE)):
                fig.add_trace(go.Scatter(
                    x=view["date"], y=view[f"{prefix}_{suffix}"], name=label,
                    mode="lines", line_color=color, hovertemplate=hover,
                ))
            fig.update_layout(yaxis=tick, hovermode="x unified")
            show_chart(fig, height=330)

with explorer_tab, st.container(border=True, key="panel-organic-explorer"):
    dimensions = {"date", "day_name", "month", "week", "__source_file"}
    metrics = [col for col in view.columns if col not in dimensions]
    labels = {col: col.replace("_", " ").replace(" pct", " share").title() for col in metrics}
    metric = st.selectbox("Metric", metrics, index=metrics.index("total_cvr"), format_func=labels.__getitem__)
    explorer = px.line(view, x="date", y=metric, labels={"date": "", metric: labels[metric]})
    if metric.endswith(("_cvr", "_ctr", "_pct")) or metric in {"acos", "tacos"} or "_share_" in metric:
        explorer.update_yaxes(tickformat=".0%")
    show_chart(explorer, height=340)

with st.expander("Channel report data"):
    st.dataframe(view.drop(columns="__source_file", errors="ignore"), hide_index=True, width="stretch")
