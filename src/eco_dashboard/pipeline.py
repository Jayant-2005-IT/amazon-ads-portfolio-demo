"""Orchestrates the raw-files -> parquet build.

Each source is only rebuilt when its raw files are newer than its parquet
output (or the output is missing), so re-running this is cheap and safe.

To wire in a new data source later: add a `sources/<name>.py` module with
a `discover_raw_files()` + `build()` pair (see `sources/dsr.py` for the
simplest shape), then add a block below following the same
`is_stale -> build -> write_parquet` pattern.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import SETTINGS
from .io_utils import is_stale, row_count, write_parquet
from .sources.dsr import DsrDailySource
from .sources.orders import OrdersSource


@dataclass
class BuildReport:
    name: str
    rebuilt: bool
    rows: int
    output_path: Path


def run_pipeline(force: bool = False) -> list[BuildReport]:
    reports: list[BuildReport] = []

    # --- DSR daily ---
    dsr = DsrDailySource()
    dsr_raw = dsr.discover_raw_files()
    dsr_out = SETTINGS.processed_dir / dsr.output_filename
    if force or is_stale(dsr_raw, dsr_out):
        df = dsr.build(dsr_raw)
        write_parquet(df, dsr_out)
        reports.append(BuildReport(dsr.name, True, len(df), dsr_out))
    else:
        reports.append(BuildReport(dsr.name, False, row_count(dsr_out), dsr_out))

    # --- Orders (line items + hourly rollup) ---
    orders = OrdersSource()
    orders_raw = orders.discover_raw_files()
    orders_out = SETTINGS.processed_dir / orders.output_filename
    hourly_out = SETTINGS.processed_dir / orders.hourly_output_filename
    if force or is_stale(orders_raw, orders_out) or is_stale(orders_raw, hourly_out):
        line_items = orders.build(orders_raw)
        write_parquet(line_items, orders_out)
        hourly = orders.build_hourly(line_items)
        write_parquet(hourly, hourly_out)
        reports.append(BuildReport(orders.name, True, len(line_items), orders_out))
        reports.append(BuildReport("orders_hourly", True, len(hourly), hourly_out))
    else:
        reports.append(BuildReport(orders.name, False, row_count(orders_out), orders_out))
        reports.append(BuildReport("orders_hourly", False, row_count(hourly_out), hourly_out))

    return reports
