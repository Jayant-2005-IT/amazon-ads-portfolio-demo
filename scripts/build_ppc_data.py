from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import pandas as pd
import eco_dashboard.ppc_pipeline as ppc_pipeline


def print_cache_summary() -> None:
    if not ppc_pipeline.PPC_CAMPAIGN_PARQUET.exists():
        print("[PPC CLI] No Parquet cache exists yet.")
        return

    df_camp = pd.read_parquet(ppc_pipeline.PPC_CAMPAIGN_PARQUET)
    df_hr = pd.read_parquet(ppc_pipeline.PPC_HOURLY_PARQUET)
    if df_camp.empty:
        print("[PPC CLI] Parquet cache is empty.")
        return

    min_dt = pd.to_datetime(df_camp["date"]).min().strftime("%Y-%m-%d")
    max_dt = pd.to_datetime(df_camp["date"]).max().strftime("%Y-%m-%d")
    n_days = pd.to_datetime(df_camp["date"]).nunique()
    n_camps = df_camp["campaign_name"].nunique()

    print("\n" + "=" * 55)
    print("  HOURLY PPC PARQUET CACHE SUMMARY")
    print("=" * 55)
    print(f"  Date Range      : {min_dt} to {max_dt} ({n_days} days)")
    print(f"  Campaigns       : {n_camps}")
    print(f"  Campaign Rows   : {len(df_camp):,}")
    print(f"  DatexHour Rows  : {len(df_hr):,}")
    print(f"  Total Spend     : £{df_camp['spend'].sum():,.2f}")
    print(f"  Total PPC Sales : £{df_camp['ppc_sales'].sum():,.2f}")
    print("=" * 55 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Standalone CLI for Hourly PPC Pipeline")
    parser.add_argument("--force", action="store_true", help="Force rebuild of Parquet cache")
    parser.add_argument("--source", type=str, default=None, help="Custom path to raw file/folder")
    parser.add_argument("--launch", action="store_true", help="Launch Streamlit page after build")
    args = parser.parse_args()

    if args.source:
        custom_path = Path(args.source).expanduser().resolve()
        if not custom_path.exists():
            print(f"[PPC CLI Error] Path does not exist: {custom_path}")
            sys.exit(1)
        ppc_pipeline.PPC_RAW_SOURCE = custom_path

    ppc_pipeline.build_ppc_pipeline(force=args.force)
    print_cache_summary()

    if args.launch:
        page_path = ROOT / "app" / "pages" / "4_Hourly_PPC_Analysis.py"
        subprocess.run([sys.executable, "-m", "streamlit", "run", str(page_path)], check=False)


if __name__ == "__main__":
    main()
