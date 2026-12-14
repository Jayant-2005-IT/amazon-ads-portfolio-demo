from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from eco_dashboard.dashboard_ui import GREEN, HEATMAP, POUND, WEEKDAYS, date_window, gbp, page_header, ratio_percent, show_chart
from eco_dashboard.ppc_pipeline import load_ppc_campaign_hourly, render_ppc_sidebar_controls

AMOUNTS = ["impressions", "clicks", "spend", "ppc_sales", "ppc_orders"]
METRICS = {
    "acos_pct": ("ACOS", "", "%", ".1f"),
    "spend": ("Ad spend", POUND, "", ",.2f"),
    "ppc_sales": ("Attributed sales", POUND, "", ",.2f"),
    "no_sales_spend": ("Spend with no sales", POUND, "", ",.2f"),
    "cpc": ("Cost per click", POUND, "", ",.2f"),
    "roas": ("ROAS", "", "x", ".2f"),
    "clicks": ("Clicks", "", "", ",.0f"),
    "ppc_orders": ("Attributed orders", "", "", ",.0f"),
}
HOURS = [f"{hour:02d}:00" for hour in range(24)]


def metric_name(key: str) -> str:
    return METRICS[key][0]


def with_ratios(data: pd.DataFrame) -> pd.DataFrame:
    return data.assign(
        cpc=data["spend"].div(data["clicks"].where(data["clicks"] > 0)),
        acos_pct=data["spend"].mul(100).div(data["ppc_sales"].where(data["ppc_sales"] > 0)),
        roas=data["ppc_sales"].div(data["spend"].where(data["spend"] > 0)),
    )


st.set_page_config(page_title="Hourly PPC Analysis | Amazon UK", layout="wide")
page_header("Hourly PPC analysis", "Compare campaign spend and attributed sales across weekdays and UK hours.", "Campaign dayparting")

campaigns = load_ppc_campaign_hourly()
if campaigns.empty:
    render_ppc_sidebar_controls()
    st.info("No hourly PPC data is available. Add a supported campaign report to data/ppc_hourly and rebuild the cache.")
    st.stop()

with st.sidebar:
    st.subheader("Campaign filters")
    start, end = date_window(campaigns["date"], "campaign_dates")
    portfolio = st.selectbox("Portfolio", ["All"] + sorted(campaigns["portfolio_name"].unique()))
    scoped = campaigns if portfolio == "All" else campaigns.loc[campaigns["portfolio_name"] == portfolio]
    selected = st.multiselect("Campaigns", sorted(scoped["campaign_name"].unique()), placeholder="All campaigns in scope")
render_ppc_sidebar_controls()

filtered = scoped.loc[scoped["date"].between(pd.Timestamp(start), pd.Timestamp(end))]
if selected:
    filtered = filtered.loc[filtered["campaign_name"].isin(selected)]
if filtered.empty:
    st.info("No data matches the selected campaigns and dates.")
    st.stop()

grouped = filtered.groupby(["date", "hour"], as_index=False)[AMOUNTS].sum()
grouped["weekday"] = grouped["date"].dt.day_name()
grouped["no_sales_spend"] = grouped["spend"].where(grouped["ppc_sales"] == 0, 0.0)
grouped = with_ratios(grouped)
n_days = grouped["date"].nunique()
n_campaigns = filtered["campaign_name"].nunique()
st.caption(f"{n_campaigns} {'campaign' if n_campaigns == 1 else 'campaigns'} across {n_days} {'day' if n_days == 1 else 'days'}")

spend = grouped["spend"].sum()
sales = grouped["ppc_sales"].sum()
cards = st.columns(4, gap="small")
cards[0].metric("Ad spend", gbp(spend), border=True)
cards[1].metric("Attributed sales", gbp(sales), border=True)
cards[2].metric("ACOS", ratio_percent(spend, sales), border=True, help="Total ad spend divided by attributed sales in the selection.")
cards[3].metric(
    "Spend with no sales", gbp(grouped["no_sales_spend"].sum()), border=True,
    help="Spend in date-hour slots with zero attributed sales across the selected campaigns.",
)

heat_tab, compare_tab, weekday_tab = st.tabs(["Weekday heatmap", "Compare hours", "Weekday profile"])

with heat_tab, st.container(border=True, key="panel-ppc-heatmap"):
    st.subheader("Campaign performance by weekday and hour")
    metric = st.selectbox("Heatmap metric", list(METRICS), format_func=metric_name, key="ppc_heat_metric")
    weekday_hour = grouped.groupby(["weekday", "hour"], as_index=False).agg(
        spend=("spend", "sum"), ppc_sales=("ppc_sales", "sum"),
        clicks=("clicks", "sum"), ppc_orders=("ppc_orders", "sum"),
        no_sales_spend=("no_sales_spend", "sum"), days=("date", "nunique"),
    )
    weekday_hour = with_ratios(weekday_hour)
    grid = weekday_hour.pivot(index="weekday", columns="hour", values=metric).reindex(index=WEEKDAYS, columns=range(24))
    samples = weekday_hour.pivot(index="weekday", columns="hour", values="days").reindex(index=WEEKDAYS, columns=range(24))
    label, prefix, suffix, precision = METRICS[metric]
    chart = go.Figure(go.Heatmap(
        z=grid, x=HOURS, y=[day[:3] for day in WEEKDAYS], customdata=samples,
        colorscale=HEATMAP, xgap=2, ygap=2, hoverongaps=False,
        colorbar=dict(tickprefix=prefix, ticksuffix=suffix),
        hovertemplate=(
            f"%{{y}} at %{{x}}<br>{label}: {prefix}%{{z:{precision}}}{suffix}"
            "<br>Days with report data: %{customdata}<extra></extra>"
        ),
    ))
    chart.update_layout(
        xaxis=dict(tickvals=HOURS[::3], title="UK local time"),
        yaxis=dict(autorange="reversed", showgrid=False),
    )
    show_chart(chart, height=340)
    if metric == "acos_pct":
        st.caption("ACOS is spend divided by attributed sales. Blank cells have no attributed sales or no report data. Select Spend with no sales to inspect the spend in those slots.")

with compare_tab, st.container(border=True, key="panel-ppc-comparison"):
    st.subheader("Compare the same hours across dates")
    comparison, compare_metric = st.columns([2, 1])
    selected_hours = comparison.multiselect(
        "Hours to compare", list(range(24)), default=[8, 12, 19], format_func=HOURS.__getitem__,
    )
    metric = compare_metric.selectbox("Metric", list(METRICS), index=1, format_func=metric_name, key="ppc_compare_metric")
    if selected_hours:
        label, prefix, suffix, precision = METRICS[metric]
        compare = go.Figure()
        for hour in sorted(selected_hours):
            by_date = grouped.loc[grouped["hour"] == hour].sort_values("date")
            compare.add_trace(go.Scatter(
                x=by_date["date"], y=by_date[metric], name=HOURS[hour], mode="lines+markers",
                hovertemplate=f"{prefix}%{{y:{precision}}}{suffix}",
            ))
        compare.update_layout(yaxis=dict(title=label, tickprefix=prefix, ticksuffix=suffix), hovermode="x unified")
        show_chart(compare, height=360)
    else:
        st.info("Select one or more hours to compare.")

with weekday_tab, st.container(border=True, key="panel-ppc-weekday"):
    st.subheader("Average hourly profile for a weekday")
    weekday_col, metric_col, dates_col = st.columns([1, 1, 1.2])
    weekday = weekday_col.selectbox("Weekday", WEEKDAYS, index=3)
    metric = metric_col.selectbox("Metric", list(METRICS), index=1, format_func=metric_name, key="ppc_weekday_metric")
    with dates_col:
        profile_start, profile_end = date_window(grouped["date"], "ppc_weekday_dates", "Profile dates")
    profile = grouped.loc[
        grouped["weekday"].eq(weekday)
        & grouped["date"].between(pd.Timestamp(profile_start), pd.Timestamp(profile_end))
    ]
    if profile.empty:
        st.info("There are no matching days in this date range.")
    else:
        average = profile.groupby("hour")[AMOUNTS + ["no_sales_spend"]].mean().reindex(range(24))
        average = with_ratios(average)
        label, prefix, suffix, precision = METRICS[metric]
        line = go.Figure(go.Scatter(
            x=HOURS, y=average[metric], mode="lines+markers", line_color=GREEN,
            hovertemplate=f"%{{x}}<br>{prefix}%{{y:{precision}}}{suffix}<extra></extra>",
        ))
        line.update_layout(
            xaxis=dict(tickvals=HOURS[::3], title="UK local time"),
            yaxis=dict(title=label, tickprefix=prefix, ticksuffix=suffix),
        )
        st.caption(f"{profile['date'].nunique()} matching days")
        show_chart(line, height=350)

with st.expander("Hourly campaign totals"):
    details = grouped.assign(hour=grouped["hour"].map(lambda hour: f"{hour:02d}:00")).rename(columns={
        "date": "Date", "weekday": "Weekday", "hour": "Hour", "spend": "Ad spend",
        "ppc_sales": "Attributed sales", "acos_pct": "ACOS", "no_sales_spend": "Spend with no sales",
        "cpc": "Cost per click", "roas": "ROAS", "clicks": "Clicks", "ppc_orders": "Attributed orders",
    })
    st.dataframe(
        details[["Date", "Weekday", "Hour", "Ad spend", "Attributed sales", "ACOS",
                 "Spend with no sales", "Cost per click", "ROAS", "Clicks", "Attributed orders"]],
        hide_index=True, width="stretch",
        column_config={
            "Date": st.column_config.DateColumn(format="DD MMM YYYY"),
            "Ad spend": st.column_config.NumberColumn(format=f"{POUND}%.2f"),
            "Attributed sales": st.column_config.NumberColumn(format=f"{POUND}%.2f"),
            "Spend with no sales": st.column_config.NumberColumn(format=f"{POUND}%.2f"),
            "Cost per click": st.column_config.NumberColumn(format=f"{POUND}%.2f"),
            "ACOS": st.column_config.NumberColumn(format="%.1f%%"),
            "ROAS": st.column_config.NumberColumn(format="%.2fx"),
        },
    )
