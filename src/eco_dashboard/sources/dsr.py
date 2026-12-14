"""DSR (DS-3m.xlsx style) daily export -> tidy daily table.

The sheet has a two-tier layout (Ads / Total / Organic blocks, plus an
Organic-vs-Ads comparison block) flattened into a single header row with
repeated labels ("Session", "Orders", "Sales", ... appear 2-3 times). That
makes the header row useless for `pandas.read_excel(header=0)`, so we map
columns by *position* instead and give every one an unambiguous name.

If you add a new monthly export, just drop the .xlsx into `data/dsr/` -
`discover_raw_files` picks up every .xlsx in that folder and concatenates
them (de-duplicated by date, newest file wins).
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import pandas as pd

from ..config import SETTINGS

# Position-based schema (44 columns) for the flattened DSR export.
COLUMN_NAMES = [
    "day_name", "month", "week", "date",
    # Ads block
    "ads_impressions", "ads_clicks", "ads_ctr", "ads_spend", "ads_spend_pct", "ads_cpc",
    "ads_orders", "ads_sales", "ads_aov", "acos", "roas", "spu", "ads_cfu", "ads_cvr",
    # Total block
    "total_sessions", "total_orders", "total_sales", "total_aov", "total_cfu", "tacos", "total_cvr",
    # Organic block
    "organic_sessions", "organic_orders", "organic_sales", "organic_aov", "organic_cfu", "organic_cvr",
    # Organic-vs-Ads comparison block (some of these duplicate values already
    # captured above; we keep the three genuine *shares* and drop the rest).
    "orders_share_organic", "orders_share_ads",
    "_dup_aov_organic", "_dup_aov_ads",
    "sales_share_organic", "sales_share_ads",
    "_dup_cfu_organic", "_dup_cfu_ads",
    "_dup_cvr_organic", "_dup_cvr_ads",
    "sessions_share_organic", "sessions_share_ads",
    "_dup_total_aov",
]

_NON_NUMERIC = {"day_name", "month", "week", "date"}
_DUP_COLUMNS = [c for c in COLUMN_NAMES if c.startswith("_dup_")]


class DsrDailySource:
    name = "dsr_daily"
    output_filename = "dsr_daily.parquet"

    def discover_raw_files(self) -> list[Path]:
        return sorted(SETTINGS.dsr_raw_dir.glob("*.xlsx"))

    def build(self, raw_files: Sequence[Path]) -> pd.DataFrame:
        if not raw_files:
            raise FileNotFoundError(f"No .xlsx files found in {SETTINGS.dsr_raw_dir}")

        frames = []
        for path in raw_files:
            sheet_names = pd.ExcelFile(path).sheet_names
            sheet = "Sheet1" if "Sheet1" in sheet_names else sheet_names[0]
            raw = pd.read_excel(path, sheet_name=sheet, header=None)
            raw = raw.iloc[1:].reset_index(drop=True)  # drop the label row

            if raw.shape[1] != len(COLUMN_NAMES):
                raise ValueError(
                    f"{path.name}: expected {len(COLUMN_NAMES)} columns, found "
                    f"{raw.shape[1]}. The DSR export layout changed - update "
                    "COLUMN_NAMES in src/eco_dashboard/sources/dsr.py to match."
                )
            raw.columns = COLUMN_NAMES
            raw["__source_file"] = path.name
            frames.append(raw)

        df = pd.concat(frames, ignore_index=True)
        df["date"] = pd.to_datetime(df["date"]).dt.normalize()
        df = df.drop(columns=_DUP_COLUMNS)

        # If two exports overlap in date range, keep the row from whichever
        # file was processed last (files are sorted, so the newest wins).
        df = df.sort_values("date").drop_duplicates(subset="date", keep="last")

        numeric_cols = [c for c in df.columns if c not in _NON_NUMERIC and c != "__source_file"]
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # Friendly aliases for the share metrics used throughout the app.
        df["organic_sales_pct"] = df["sales_share_organic"]
        df["organic_orders_pct"] = df["orders_share_organic"]
        df["organic_sessions_pct"] = df["sessions_share_organic"]

        return df.reset_index(drop=True)
