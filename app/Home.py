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

import streamlit as st  # noqa: E402

from eco_dashboard.dashboard_common import load_dsr_daily, load_orders, sidebar_data_controls  # noqa: E402

st.set_page_config(page_title="Amazon UK Ads and Sales Demo", page_icon="📊", layout="wide")
sidebar_data_controls()

st.title("📊 EcoSoul — Amazon.co.uk Performance")
st.caption("Portfolio demo ? Synthetic data")
st.caption(
    "Ads vs. total sales, organic mix, and hourly order patterns. "
    "Order data is filtered to Amazon.co.uk and shown in UK local time (GMT/BST)."
)

dsr = load_dsr_daily()
orders = load_orders()

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Date range", f"{dsr['date'].min():%d %b} – {dsr['date'].max():%d %b %Y}")
col2.metric("Total sales (period)", f"£{dsr['total_sales'].sum():,.0f}")
col3.metric("Ad spend (period)", f"£{dsr['ads_spend'].sum():,.0f}")
col4.metric("Avg TACOS", f"{dsr['tacos'].mean() * 100:.1f}%")
col5.metric("Avg organic sales %", f"{dsr['organic_sales_pct'].mean() * 100:.1f}%")

st.divider()
st.markdown(
    """
    **Pages** (see the sidebar):
    - **Day on Day** — line chart of TACOS, sales and ad spend with a date-range filter.
    - **Organic vs Ads** — organic share of sales/sessions/orders, CVR & AOV split, and a
      free-pick chart for any other DSR metric.
    - **Hourly Patterns** — hour-of-day order/sales patterns built from the raw order
      reports (Amazon.co.uk only, converted from UTC to UK local time).
    - **Hourly PPC Analysis** ? campaign efficiency by hour and weekday.
    """
)

st.subheader("Sample fictional UK order lines")
st.dataframe(orders.head(200), width="stretch", height=300)
