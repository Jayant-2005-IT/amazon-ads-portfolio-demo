"""Amazon "All Orders" tab-separated reports -> UK line items + hourly rollup.

The raw files bundle every marketplace ("sales-channel"); we keep only
`SETTINGS.marketplace` (Amazon.co.uk). `purchase-date` is UTC - we convert
it to `SETTINGS.local_timezone` (Europe/London) so hour-of-day analysis
lines up with the UK clock, GMT and BST alike.

Drop any new export (same tab-separated "All Orders" format) into
`data/all order reports/` - `discover_raw_files` picks up every .txt file
there. Overlapping exports are de-duplicated by `order-item-id`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import pandas as pd

from ..config import SETTINGS

USECOLS = [
    "amazon-order-id", "order-item-id", "purchase-date", "last-updated-date",
    "order-status", "item-status", "sales-channel",
    "sku", "asin", "product-name",
    "quantity", "currency", "item-price", "item-tax",
    "shipping-price", "shipping-tax",
    "item-promotion-discount", "ship-promotion-discount",
]

NUMERIC_COLUMNS = [
    "quantity", "item-price", "item-tax", "shipping-price", "shipping-tax",
    "item-promotion-discount", "ship-promotion-discount",
]

CANCELLED_STATUSES = {"Cancelled"}


class OrdersSource:
    """Line-item grain UK orders, plus an hourly (local time) rollup."""

    name = "orders"
    output_filename = "orders.parquet"
    hourly_output_filename = "orders_hourly.parquet"

    def discover_raw_files(self) -> list[Path]:
        return sorted(SETTINGS.orders_raw_dir.glob("*.txt"))

    def _read_one(self, path: Path) -> pd.DataFrame:
        # The raw export has a stray trailing space on its last header
        # ("order-item-id "), so match/rename on stripped names rather than
        # relying on exact text.
        header = pd.read_csv(path, sep="\t", nrows=0, dtype=str).columns
        rename = {c: c.strip() for c in header}
        usecols = [c for c in header if c.strip() in USECOLS]

        df = pd.read_csv(path, sep="\t", dtype=str, usecols=usecols, keep_default_na=True, na_values=["", "NaN"])
        df = df.rename(columns=rename)
        df["__source_file"] = path.name
        return df

    def build(self, raw_files: Sequence[Path]) -> pd.DataFrame:
        if not raw_files:
            raise FileNotFoundError(f"No .txt files found in {SETTINGS.orders_raw_dir}")

        df = pd.concat([self._read_one(p) for p in raw_files], ignore_index=True)

        marketplace = SETTINGS.marketplace.strip().lower()
        df = df[df["sales-channel"].fillna("").str.strip().str.lower() == marketplace].copy()

        # De-duplicate overlapping exports: keep the most recently updated
        # record for each order line.
        last_updated = pd.to_datetime(df["last-updated-date"], utc=True, errors="coerce")
        df = df.assign(_last_updated=last_updated).sort_values("_last_updated")
        df = df.drop_duplicates(subset="order-item-id", keep="last").drop(columns="_last_updated")

        for col in NUMERIC_COLUMNS:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        purchase_utc = pd.to_datetime(df["purchase-date"], utc=True, errors="coerce")
        df = df.loc[purchase_utc.notna()].copy()
        purchase_utc = purchase_utc.loc[purchase_utc.notna()]
        local = purchase_utc.dt.tz_convert(SETTINGS.local_timezone)

        df["purchase_datetime_utc"] = purchase_utc.dt.tz_localize(None)
        df["purchase_datetime_local"] = local.dt.tz_localize(None)
        df["purchase_date_local"] = pd.to_datetime(local.dt.date)
        df["purchase_hour_local"] = local.dt.hour
        df["is_bst"] = [bool(ts.dst()) for ts in local]

        df["is_cancelled"] = (
            df["order-status"].isin(CANCELLED_STATUSES) | df["item-status"].isin(CANCELLED_STATUSES)
        )
        df["net_sales"] = df["item-price"].fillna(0.0).where(~df["is_cancelled"], 0.0)
        df["units"] = df["quantity"].fillna(0).where(~df["is_cancelled"], 0)

        return df.reset_index(drop=True)

    def build_hourly(self, line_items: pd.DataFrame) -> pd.DataFrame:
        valid = line_items.loc[~line_items["is_cancelled"]]

        grouped = (
            valid.groupby(["purchase_date_local", "purchase_hour_local"], as_index=False)
            .agg(
                orders=("amazon-order-id", "nunique"),
                units=("units", "sum"),
                sales=("net_sales", "sum"),
            )
            .rename(columns={"purchase_date_local": "date", "purchase_hour_local": "hour"})
        )

        # Fill in every (date, hour) combination so charts don't show gaps.
        all_dates = pd.date_range(grouped["date"].min(), grouped["date"].max(), freq="D")
        full_index = pd.MultiIndex.from_product([all_dates, range(24)], names=["date", "hour"])
        grouped = (
            grouped.set_index(["date", "hour"])
            .reindex(full_index, fill_value=0)
            .reset_index()
        )
        grouped["day_name"] = grouped["date"].dt.day_name()
        return grouped
