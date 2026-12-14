"""Small, dependency-light helpers for the parquet cache layer."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd
import pyarrow.parquet as pq


def latest_mtime(paths: Iterable[Path]) -> float:
    mtimes = [p.stat().st_mtime for p in paths if p.exists()]
    return max(mtimes) if mtimes else 0.0


def is_stale(raw_files: Iterable[Path], output_path: Path) -> bool:
    """True if `output_path` is missing or older than any of `raw_files`."""
    raw_files = list(raw_files)
    if not output_path.exists():
        return True
    if not raw_files:
        return False
    return latest_mtime(raw_files) > output_path.stat().st_mtime


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    """Write atomically so a reader never sees a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.parquet")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)


def row_count(path: Path) -> int:
    try:
        return pq.ParquetFile(path).metadata.num_rows
    except Exception:
        return -1
