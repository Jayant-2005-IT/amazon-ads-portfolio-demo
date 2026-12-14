from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PPC_RAW_SOURCE = PROJECT_ROOT / "data" / "ppc_hourly"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
PPC_CAMPAIGN_PARQUET = PROCESSED_DIR / "ppc_campaign_hourly.parquet"
PPC_HOURLY_PARQUET = PROCESSED_DIR / "ppc_hourly.parquet"

REQUIRED_COLUMNS = {
    "date": ["Start Date", "Date"],
    "hour": ["Start Time", "Hour"],
    "campaign_name": ["Campaign Name", "Campaign"],
    "impressions": ["Impressions"],
    "clicks": ["Clicks"],
    "spend": ["Spend", "Cost"],
    "ppc_sales": ["7 Day Total Sales", "14 Day Total Sales", "Sales"],
    "ppc_orders": ["7 Day Total Orders (#)", "14 Day Total Orders (#)", "Orders"],
}

OPTIONAL_COLUMNS = {
    "ppc_units": ["7 Day Total Units (#)", "14 Day Total Units (#)", "Units"],
    "portfolio_name": ["Portfolio name", "Portfolio Name"],
    "country": ["Country", "Marketplace"],
    "targeting_type": ["Targeting Type"],
    "bidding_strategy": ["Bidding strategy"],
    "status": ["Status"],
}


def _get_raw_files(source_path: Path) -> list[Path]:
    if source_path.is_file():
        return [source_path]
    source_path.mkdir(parents=True, exist_ok=True)
    return sorted(
        [
            p for p in source_path.iterdir()
            if p.is_file()
            and p.suffix.lower() in {".xlsx", ".xls", ".csv"}
            and not p.name.startswith("~$")
        ],
        key=lambda p: p.stat().st_mtime,
    )


def is_ppc_stale() -> bool:
    raw_files = _get_raw_files(PPC_RAW_SOURCE)
    if not raw_files:
        return False
    if not PPC_CAMPAIGN_PARQUET.exists() or not PPC_HOURLY_PARQUET.exists():
        return True
    latest_raw_mtime = max(f.stat().st_mtime for f in raw_files)
    oldest_parquet_mtime = min(
        PPC_CAMPAIGN_PARQUET.stat().st_mtime,
        PPC_HOURLY_PARQUET.stat().st_mtime,
    )
    return latest_raw_mtime > oldest_parquet_mtime


def _resolve_columns(df: pd.DataFrame, file_path: Path) -> dict[str, str]:
    cleaned_map = {str(col).strip(): col for col in df.columns}
    resolved: dict[str, str] = {}
    missing: list[str] = []

    for key, candidates in REQUIRED_COLUMNS.items():
        match = next((cleaned_map[c] for c in candidates if c in cleaned_map), None)
        if match is None:
            missing.append(f"{key} (expected one of {candidates})")
        else:
            resolved[key] = match

    if missing:
        raise ValueError(
            f"[PPC Hourly Pipeline] Column layout mismatch in '{file_path.name}'.\n"
            f"Missing: {', '.join(missing)}.\n"
            f"Found columns: {list(cleaned_map.keys())}"
        )

    for key, candidates in OPTIONAL_COLUMNS.items():
        match = next((cleaned_map[c] for c in candidates if c in cleaned_map), None)
        if match is not None:
            resolved[key] = match

    return resolved


def _clean_numeric(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce").fillna(0.0)
    cleaned = (
        series.astype(str)
        .str.replace(r"[£$€,%]", "", regex=True)
        .str.replace(",", "", regex=False)
        .str.strip()
    )
    return pd.to_numeric(cleaned, errors="coerce").fillna(0.0)


def _parse_hour(series: pd.Series) -> pd.Series:
    as_str = series.astype(str).str.strip()
    extracted = as_str.str.extract(r"^(\d{1,2})")[0]
    hours = pd.to_numeric(extracted, errors="coerce")
    if hours.isna().any():
        parsed_dt = pd.to_datetime(as_str, errors="coerce")
        hours = hours.fillna(parsed_dt.dt.hour)
    return hours.fillna(0).astype(int)


def _load_single_raw_file(file_path: Path) -> pd.DataFrame:
    if file_path.suffix.lower() in {".xlsx", ".xls"}:
        raw = pd.read_excel(file_path)
    else:
        raw = pd.read_csv(file_path)

    if raw.empty:
        return pd.DataFrame()

    col_map = _resolve_columns(raw, file_path)

    if "country" in col_map:
        uk_labels = {"United Kingdom", "UK", "Amazon.co.uk", "GB"}
        country_col = raw[col_map["country"]].astype(str).str.strip()
        raw = raw[country_col.isin(uk_labels)].copy()

    df = pd.DataFrame()
    df["date"] = pd.to_datetime(raw[col_map["date"]]).dt.floor("D")
    df["hour"] = _parse_hour(raw[col_map["hour"]])
    df["campaign_name"] = raw[col_map["campaign_name"]].astype(str).str.strip()
    df["portfolio_name"] = (
        raw[col_map["portfolio_name"]].fillna("No Portfolio").astype(str).str.strip()
        if "portfolio_name" in col_map
        else "No Portfolio"
    )

    for m in ["impressions", "clicks", "spend", "ppc_sales", "ppc_orders"]:
        df[m] = _clean_numeric(raw[col_map[m]])

    if "ppc_units" in col_map:
        df["ppc_units"] = _clean_numeric(raw[col_map["ppc_units"]])
    else:
        df["ppc_units"] = df["ppc_orders"]

    metric_cols = ["impressions", "clicks", "spend", "ppc_sales", "ppc_orders", "ppc_units"]
    df = df.groupby(
        ["date", "hour", "campaign_name", "portfolio_name"], as_index=False
    )[metric_cols].sum()
    df["_mtime"] = file_path.stat().st_mtime
    return df


def build_ppc_pipeline(force: bool = False) -> bool:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw_files = _get_raw_files(PPC_RAW_SOURCE)

    if not raw_files:
        print(f"[PPC Pipeline] No raw files found at: {PPC_RAW_SOURCE}")
        return False

    if not force and not is_ppc_stale():
        print("[PPC Pipeline] Parquet cache is up to date. Skipping rebuild.")
        return False

    print(f"[PPC Pipeline] Processing {len(raw_files)} file(s) from {PPC_RAW_SOURCE}...")
    frames = [_load_single_raw_file(f) for f in raw_files]
    valid_frames = [f for f in frames if not f.empty]

    if not valid_frames:
        return False

    combined = pd.concat(valid_frames, ignore_index=True)
    combined = (
        combined.sort_values("_mtime")
        .drop_duplicates(subset=["date", "hour", "campaign_name"], keep="last")
        .drop(columns=["_mtime"])
        .sort_values(["date", "hour", "campaign_name"])
        .reset_index(drop=True)
    )
    combined.to_parquet(PPC_CAMPAIGN_PARQUET, index=False)

    metric_cols = ["impressions", "clicks", "spend", "ppc_sales", "ppc_orders", "ppc_units"]
    hourly = (
        combined.groupby(["date", "hour"], as_index=False)[metric_cols]
        .sum()
        .sort_values(["date", "hour"])
        .reset_index(drop=True)
    )
    hourly["ctr_pct"] = np.where(hourly["impressions"] > 0, hourly["clicks"] / hourly["impressions"] * 100, 0.0)
    hourly["cpc"] = np.where(hourly["clicks"] > 0, hourly["spend"] / hourly["clicks"], 0.0)
    hourly["cvr_pct"] = np.where(hourly["clicks"] > 0, hourly["ppc_orders"] / hourly["clicks"] * 100, 0.0)
    hourly["acos_pct"] = np.where(hourly["ppc_sales"] > 0, hourly["spend"] / hourly["ppc_sales"] * 100, 0.0)
    hourly["roas"] = np.where(hourly["spend"] > 0, hourly["ppc_sales"] / hourly["spend"], 0.0)

    hourly.to_parquet(PPC_HOURLY_PARQUET, index=False)
    print(f"[PPC Pipeline] Saved -> {PPC_CAMPAIGN_PARQUET.name} & {PPC_HOURLY_PARQUET.name}")
    return True


@st.cache_data
def load_ppc_campaign_hourly() -> pd.DataFrame:
    if is_ppc_stale():
        build_ppc_pipeline(force=False)
    if not PPC_CAMPAIGN_PARQUET.exists():
        return pd.DataFrame()
    df = pd.read_parquet(PPC_CAMPAIGN_PARQUET)
    df["date"] = pd.to_datetime(df["date"])
    return df


def render_ppc_sidebar_controls() -> None:
    with st.sidebar:
        st.divider()
        st.caption(f"📁 **PPC Source:** `{PPC_RAW_SOURCE}`")
        if st.button("🔄 Rebuild PPC Hourly Data", use_container_width=True):
            with st.spinner("Rebuilding Hourly PPC Parquet cache..."):
                rebuilt = build_ppc_pipeline(force=True)
                st.cache_data.clear()
            if rebuilt:
                st.success("PPC Hourly cache rebuilt!")
                st.rerun()
            else:
                st.warning(f"No valid Excel/CSV files found in {PPC_RAW_SOURCE}")
