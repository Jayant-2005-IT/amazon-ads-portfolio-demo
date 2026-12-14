"""Central place for paths and business rules.

Everything the pipeline and the app need to know about *where things live*
and *which market/timezone we report in* lives here. If the folder layout
or the target marketplace ever changes, this is the only file to touch.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# src/eco_dashboard/config.py -> src -> project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    project_root: Path = PROJECT_ROOT
    dsr_raw_dir: Path = PROJECT_ROOT / "data" / "dsr"
    orders_raw_dir: Path = PROJECT_ROOT / "data" / "all order reports"
    processed_dir: Path = PROJECT_ROOT / "data" / "processed"

    # Business rules used across the whole pipeline.
    marketplace: str = "Amazon.co.uk"
    local_timezone: str = "Europe/London"  # auto-handles GMT <-> BST


SETTINGS = Settings()
SETTINGS.processed_dir.mkdir(parents=True, exist_ok=True)
