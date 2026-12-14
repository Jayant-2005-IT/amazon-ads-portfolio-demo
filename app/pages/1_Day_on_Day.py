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

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from eco_dashboard.dashboard_common import load_dsr_daily, sidebar_data_controls  # noqa: E402

st.set_page_config(page_title="Day on Day", page_icon="📈", layout="wide")
sidebar_data_controls()
st.title("📈 Day on Day — TACOS, Sales & Spend")
st.caption("Portfolio demo | Synthetic data")

df = load_dsr_daily().sort_values("date")

min_d, max_d = df["date"].min().date(), df["date"].max().date()
date_range = st.sidebar.date_input("Date range", value=(min_d, max_d), min_value=min_d, max_value=max_d)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
else:
    start, end = min_d, max_d

view = df.loc[(df["date"].dt.date >= start) & (df["date"].dt.date <= end)].copy()

CURRENCY_METRICS = {
    "total_sales": "Total sales (£)",
    "ads_sales": "Ads sales (£)",
    "organic_sales": "Organic sales (£)",
    "ads_spend": "Ads spend (£)",
}
PERCENT_METRICS = {
    "tacos": "TACOS",
    "acos": "ACOS",
    "organic_sales_pct": "Organic sales %",
    "total_cvr": "Total CVR",
}

st.sidebar.markdown("**Metrics**")
chosen_currency = st.sidebar.multiselect(
    "Currency metrics (left axis)",
    list(CURRENCY_METRICS),
    default=["total_sales", "ads_spend"],
    format_func=lambda k: CURRENCY_METRICS[k],
)
chosen_percent = st.sidebar.multiselect(
    "Percentage metrics (right axis)",
    list(PERCENT_METRICS),
    default=["tacos"],
    format_func=lambda k: PERCENT_METRICS[k],
)
smooth = st.sidebar.checkbox("Show 7-day rolling average", value=False)

if not chosen_currency and not chosen_percent:
    st.info("Pick at least one metric from the sidebar.")
    st.stop()

fig = go.Figure()
for col in chosen_currency:
    y = view[col].rolling(7, min_periods=1).mean() if smooth else view[col]
    fig.add_trace(go.Scatter(x=view["date"], y=y, name=CURRENCY_METRICS[col], mode="lines+markers", yaxis="y1"))
for col in chosen_percent:
    y = view[col] * 100
    y = y.rolling(7, min_periods=1).mean() if smooth else y
    fig.add_trace(go.Scatter(x=view["date"], y=y, name=PERCENT_METRICS[col], mode="lines", line=dict(dash="dot"), yaxis="y2"))

fig.update_layout(
    height=520,
    xaxis=dict(title="Date"),
    yaxis=dict(title="£"),
    yaxis2=dict(title="%", overlaying="y", side="right"),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    hovermode="x unified",
    margin=dict(t=40),
)
st.plotly_chart(fig, width="stretch")

st.subheader("Day-of-week averages")
dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
dow = view.groupby("day_name", as_index=False)[["total_sales", "ads_spend"]].mean()
dow["day_name"] = pd.Categorical(dow["day_name"], categories=dow_order, ordered=True)
dow = dow.sort_values("day_name")
st.bar_chart(dow.set_index("day_name"))

st.subheader("Underlying data")
st.dataframe(view, width="stretch", height=300)
