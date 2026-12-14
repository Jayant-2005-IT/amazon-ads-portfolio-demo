from __future__ import annotations

import sys
from pathlib import Path


def _add_src_to_path() -> None:
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        if (parent / "src" / "eco_dashboard").is_dir():
            sys.path.insert(0, str(parent / "src"))
            return
    raise RuntimeError(f"Could not locate src/eco_dashboard above {here}")


_add_src_to_path()

import plotly.express as px  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from eco_dashboard.dashboard_common import load_orders_hourly, sidebar_data_controls  # noqa: E402

st.set_page_config(page_title="Hourly Patterns", page_icon="🕒", layout="wide")
sidebar_data_controls()
st.title("🕒 Hourly Order Patterns — Amazon.co.uk (UK local time)")
st.caption("Portfolio demo ? Synthetic data")
st.caption("Built from the raw order reports; purchase times are converted from UTC to Europe/London (auto GMT/BST).")

hourly = load_orders_hourly()
hourly["date"] = hourly["date"].dt.normalize()

min_d, max_d = hourly["date"].min().date(), hourly["date"].max().date()
date_range = st.sidebar.date_input("Date range", value=(min_d, max_d), min_value=min_d, max_value=max_d)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
else:
    start, end = min_d, max_d
view = hourly.loc[(hourly["date"].dt.date >= start) & (hourly["date"].dt.date <= end)].copy()

metric = st.sidebar.radio("Metric", ["sales", "orders", "units"], format_func=str.title)

st.subheader(f"Average {metric} by hour of day")
avg_by_hour = view.groupby("hour", as_index=False)[metric].mean()
fig = px.bar(avg_by_hour, x="hour", y=metric)
fig.update_layout(height=380, xaxis=dict(title="Hour (local)", dtick=1))
st.plotly_chart(fig, width="stretch")

st.subheader(f"{metric.title()} heatmap — date × hour")
pivot = view.pivot(index="date", columns="hour", values=metric).sort_index()
fig2 = go.Figure(
    data=go.Heatmap(z=pivot.values, x=pivot.columns, y=pivot.index.strftime("%Y-%m-%d"), colorscale="Blues")
)
fig2.update_layout(height=max(400, 18 * len(pivot)), xaxis_title="Hour (local)", yaxis_title="Date")
st.plotly_chart(fig2, width="stretch")

st.subheader("Pick a single day")
day = st.selectbox("Day", sorted(view["date"].dt.date.unique(), reverse=True))
day_view = view.loc[view["date"].dt.date == day].sort_values("hour")
fig3 = go.Figure()
fig3.add_trace(go.Bar(x=day_view["hour"], y=day_view["sales"], name="Sales (£)", yaxis="y1"))
fig3.add_trace(go.Scatter(x=day_view["hour"], y=day_view["orders"], name="Orders", mode="lines+markers", yaxis="y2"))
fig3.update_layout(
    height=420,
    xaxis=dict(title="Hour (local)", dtick=1),
    yaxis=dict(title="Sales (£)"),
    yaxis2=dict(title="Orders", overlaying="y", side="right"),
    legend=dict(orientation="h", y=1.08),
)
st.plotly_chart(fig3, width="stretch")

st.subheader("Underlying hourly data")
st.dataframe(view.sort_values(["date", "hour"]), width="stretch", height=300)
