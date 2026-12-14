"""Entry point.

Run with:   python main.py

Builds/refreshes the parquet data cache (only rebuilding sources whose raw
files changed), then launches the Streamlit app.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from eco_dashboard.pipeline import run_pipeline  # noqa: E402


def main() -> None:
    print("Building data pipeline (parquet cache)...")
    for r in run_pipeline():
        status = "rebuilt" if r.rebuilt else "up-to-date"
        print(f"  [{status:>10}] {r.name:<15} {r.rows:>7} rows -> {r.output_path}")

    app_path = ROOT / "app" / "Home.py"
    print(f"\nLaunching Streamlit app: {app_path}\n")
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(app_path)], check=False)


if __name__ == "__main__":
    main()
