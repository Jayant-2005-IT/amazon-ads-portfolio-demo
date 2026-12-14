"""Shared Streamlit helpers: cached parquet loading + the sidebar rebuild button.

Imported by app/Home.py and every app/pages/*.py file.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from .config import SETTINGS
from .pipeline import run_pipeline


@st.cache_data(show_spinner=False)
def _read_parquet_cached(path: str, mtime: float) -> pd.DataFrame:
    # `mtime` is part of the cache key purely so a rebuilt file busts the cache.
    return pd.read_parquet(path)


def _load(filename: str) -> pd.DataFrame:
    path = SETTINGS.processed_dir / filename
    if not path.exists():
        run_pipeline()
    return _read_parquet_cached(str(path), path.stat().st_mtime)


def load_dsr_daily() -> pd.DataFrame:
    return _load("dsr_daily.parquet")


def load_orders() -> pd.DataFrame:
    return _load("orders.parquet")


def load_orders_hourly() -> pd.DataFrame:
    return _load("orders_hourly.parquet")


def sidebar_data_controls() -> None:
    with st.sidebar.expander("Data tools"):
        st.caption("Fictional Amazon UK sales and order reports")
        if st.button("Rebuild sales and order data", width="stretch"):
            with st.spinner("Rebuilding data..."):
                run_pipeline(force=True)
            _read_parquet_cached.clear()
            st.rerun()
