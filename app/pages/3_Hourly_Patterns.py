from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from eco_dashboard.dashboard_common import load_orders_hourly, sidebar_data_controls
from eco_dashboard.dashboard_ui import GREEN, HEATMAP, ORANGE, POUND, date_window, gbp, page_header, show_chart

st.set_page_config(page_title="Hourly Patterns | Amazon UK", layout="wide")
page_header("Hourly order demand", "Find the busiest times to shop across the week. All hours are shown in UK local time.", "Order patterns")

hourly = load_orders_hourly()
if hourly.empty:
    st.info("No hourly order data is available.")
    st.stop()
with st.sidebar:
    st.subheader("Filters")
    start, end = date_window(hourly["date"], "order_dates")
    metric = st.radio("Chart metric", ("sales", "orders", "units"), format_func=str.title)
sidebar_data_controls()

view = hourly.loc[hourly["date"].between(pd.Timestamp(start), pd.Timestamp(end))]
if view.empty:
    st.info("No orders match the selected dates.")
    st.stop()

by_hour = view.groupby("hour")[["sales", "orders", "units"]].mean().reindex(range(24))
sales_card, orders_card, peak_card = st.columns(3, gap="small")
sales_card.metric("Order sales", gbp(view["sales"].sum()), border=True)
orders_card.metric("Orders", f"{view['orders'].sum():,}", border=True)
peak_card.metric(
    "Peak order hour", f"{by_hour['orders'].idxmax():02d}:00" if view["orders"].sum() > 0 else "N/A",
    border=True, help="Hour with the highest average order count across the selected dates.",
)

tab_profile, tab_heatmap, tab_day = st.tabs(["Average by hour", "Date heatmap", "Single day"])
hours = [f"{hour:02d}:00" for hour in range(24)]
axis_prefix = POUND if metric == "sales" else ""
tick_values = hours[::3]
hover = f"{axis_prefix}%{{y:,.1f}}"
with tab_profile, st.container(border=True, key="panel-hourly-average"):
    st.subheader(f"Average {metric} by hour")
    peak = by_hour[metric].idxmax()
    bars = go.Figure(go.Bar(
        x=hours, y=by_hour[metric],
        marker_color=[GREEN if hour == peak else "#A9CDBD" for hour in range(24)],
        hovertemplate=f"%{{x}}<br>{hover}<extra></extra>",
    ))
    bars.update_layout(xaxis=dict(tickvals=tick_values, title="UK local time"), yaxis_tickprefix=axis_prefix)
    show_chart(bars, height=350)

with tab_heatmap, st.container(border=True, key="panel-order-heatmap"):
    st.subheader(f"{metric.title()} by date and hour")
    grid = view.pivot(index="date", columns="hour", values=metric).reindex(columns=range(24))
    heatmap = go.Figure(go.Heatmap(
        z=grid, x=hours, y=grid.index,
        colorscale=HEATMAP, xgap=1, ygap=1, colorbar=dict(tickprefix=axis_prefix),
        hovertemplate=f"%{{y|%d %b}} at %{{x}}<br>{axis_prefix}%{{z:,.0f}}<extra></extra>",
    ))
    heatmap.update_layout(xaxis=dict(tickvals=tick_values, title="UK local time"), yaxis_tickformat="%d %b")
    show_chart(heatmap, height=465)

with tab_day, st.container(border=True, key="panel-single-day"):
    day = st.selectbox("Day", sorted(view["date"].dt.date.unique(), reverse=True), format_func=lambda d: d.strftime("%d %b %Y"))
    day_view = view.loc[view["date"].dt.date == day].set_index("hour").reindex(range(24))
    daily = go.Figure()
    daily.add_trace(go.Bar(x=hours, y=day_view["sales"], name="Sales", marker_color=GREEN))
    daily.add_trace(go.Scatter(x=hours, y=day_view["orders"], name="Orders", yaxis="y2", line_color=ORANGE))
    daily.update_layout(
        xaxis=dict(tickvals=tick_values, title="UK local time"),
        yaxis=dict(tickprefix=POUND, title="Sales"),
        yaxis2=dict(overlaying="y", side="right", title="Orders", showgrid=False),
        hovermode="x unified",
    )
    show_chart(daily, height=345)

with st.expander("Hourly order data"):
    st.dataframe(view, hide_index=True, width="stretch")
