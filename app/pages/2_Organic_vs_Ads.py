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

from eco_dashboard.dashboard_common import load_dsr_daily, sidebar_data_controls  # noqa: E402

st.set_page_config(page_title="Organic vs Ads", page_icon="🌱", layout="wide")
sidebar_data_controls()
st.title("🌱 Organic vs Ads")
st.caption("Portfolio demo ? Synthetic data")

df = load_dsr_daily().sort_values("date")
min_d, max_d = df["date"].min().date(), df["date"].max().date()
date_range = st.sidebar.date_input("Date range", value=(min_d, max_d), min_value=min_d, max_value=max_d)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
else:
    start, end = min_d, max_d
view = df.loc[(df["date"].dt.date >= start) & (df["date"].dt.date <= end)].copy()

c1, c2, c3 = st.columns(3)
c1.metric("Avg organic sales %", f"{view['organic_sales_pct'].mean() * 100:.1f}%")
c2.metric("Avg organic sessions %", f"{view['organic_sessions_pct'].mean() * 100:.1f}%")
c3.metric("Avg organic orders %", f"{view['organic_orders_pct'].mean() * 100:.1f}%")

st.subheader("Organic share of sales, sessions & orders over time")
fig = go.Figure()
for col, label in [
    ("organic_sales_pct", "Organic sales %"),
    ("organic_sessions_pct", "Organic sessions %"),
    ("organic_orders_pct", "Organic orders %"),
]:
    fig.add_trace(go.Scatter(x=view["date"], y=view[col] * 100, name=label, mode="lines"))
fig.update_layout(height=420, yaxis_title="%", hovermode="x unified", legend=dict(orientation="h", y=1.08))
st.plotly_chart(fig, width="stretch")

st.subheader("Sessions: total vs organic vs ad clicks")
fig2 = go.Figure()
fig2.add_trace(go.Scatter(x=view["date"], y=view["total_sessions"], name="Total sessions"))
fig2.add_trace(go.Scatter(x=view["date"], y=view["organic_sessions"], name="Organic sessions"))
fig2.add_trace(go.Scatter(x=view["date"], y=view["ads_clicks"], name="Ad clicks"))
fig2.update_layout(height=380, yaxis_title="Sessions", hovermode="x unified", legend=dict(orientation="h", y=1.08))
st.plotly_chart(fig2, width="stretch")

st.subheader("AOV & CVR: organic vs ads")
colA, colB = st.columns(2)
with colA:
    figA = go.Figure()
    figA.add_trace(go.Scatter(x=view["date"], y=view["organic_aov"], name="Organic AOV"))
    figA.add_trace(go.Scatter(x=view["date"], y=view["ads_aov"], name="Ads AOV"))
    figA.update_layout(title="AOV (£)", height=350, hovermode="x unified")
    st.plotly_chart(figA, width="stretch")
with colB:
    figB = go.Figure()
    figB.add_trace(go.Scatter(x=view["date"], y=view["organic_cvr"] * 100, name="Organic CVR"))
    figB.add_trace(go.Scatter(x=view["date"], y=view["ads_cvr"] * 100, name="Ads CVR"))
    figB.update_layout(title="CVR (%)", height=350, hovermode="x unified")
    st.plotly_chart(figB, width="stretch")

st.subheader("Explore any other metric")
skip = {"date", "day_name", "month", "week", "__source_file"}
all_metrics = [c for c in df.columns if c not in skip]
picked = st.multiselect("Metrics to plot", all_metrics, default=["total_cvr", "organic_cvr"])
if picked:
    fig3 = px.line(view, x="date", y=picked)
    fig3.update_layout(height=420, hovermode="x unified", legend=dict(orientation="h", y=1.08))
    st.plotly_chart(fig3, width="stretch")

st.subheader("Underlying data")
st.dataframe(view, width="stretch", height=300)
