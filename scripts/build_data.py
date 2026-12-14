"""CLI: python scripts/build_data.py [--force]

Rebuilds the parquet files under data/processed/ from the raw exports in
data/dsr/ and data/all order reports/. Safe to re-run any time - only
sources whose raw files changed are actually rebuilt (pass --force to
rebuild everything regardless).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from eco_dashboard.pipeline import run_pipeline  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="rebuild every source regardless of freshness")
    args = parser.parse_args()

    reports = run_pipeline(force=args.force)
    for r in reports:
        status = "rebuilt" if r.rebuilt else "up-to-date"
        print(f"[{status:>10}] {r.name:<15} {r.rows:>7} rows -> {r.output_path}")


if __name__ == "__main__":
    main()
