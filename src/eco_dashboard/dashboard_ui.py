"""Presentation helpers shared by the Streamlit dashboard pages."""

from __future__ import annotations

from datetime import date
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

GREEN = "#17785B"
BLUE = "#365B88"
ORANGE = "#A85630"
PURPLE = "#6B5AA4"
PALETTE = [GREEN, BLUE, ORANGE, PURPLE, "#8A526D", "#577066"]
HEATMAP = [(0.0, "#E7F3EC"), (0.4, "#81BEA3"), (1.0, "#145840")]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
POUND = "\N{POUND SIGN}"


def gbp(value: float, digits: int = 0) -> str:
    return f"{POUND}{value:,.{digits}f}"


def ratio_percent(numerator: float, denominator: float) -> str:
    return f"{numerator / denominator:.1%}" if denominator > 0 else "N/A"


def page_header(title: str, description: str, section: str, coverage: str | None = None) -> None:
    st.html(Path(__file__).with_name("dashboard.css"))
    header_type = "dashboard-intro dashboard-hero" if coverage else "dashboard-intro"
    coverage_markup = (
        f'<aside class="dashboard-coverage"><span class="dashboard-coverage-label">'
        f'Demo date range</span><strong>{escape(coverage)}</strong></aside>'
        if coverage else ""
    )
    st.html(
        f'<header class="{header_type}"><div>'
        f'<span class="dashboard-eyebrow">{escape(section)} / Synthetic data</span>'
        f'<h1>{escape(title)}</h1><p>{escape(description)}</p>'
        f'</div>{coverage_markup}</header>'
    )


def date_window(dates: pd.Series, key: str, label: str = "Date range") -> tuple[date, date]:
    first = dates.min().date()
    last = dates.max().date()
    selection = st.date_input(
        label, value=(first, last), min_value=first, max_value=last,
        format="DD/MM/YYYY", key=key,
    )
    if not selection:
        return first, last
    return selection[0], selection[-1]


def show_chart(fig: go.Figure, *, height: int = 340) -> None:
    """Apply the same chart typography and palette throughout the dashboard."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        colorway=PALETTE,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial, sans-serif", color="#233E33", size=12),
        legend=dict(orientation="h", y=1.03, yanchor="bottom", x=0),
        margin=dict(l=12, r=16, t=42, b=12),
        hoverlabel=dict(bgcolor="#15372D", font_color="#FFFFFF"),
    )
    fig.update_xaxes(automargin=True, showgrid=False)
    fig.update_yaxes(automargin=True, gridcolor="#DFE9E2", zerolinecolor="#D9E4DD")
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})
