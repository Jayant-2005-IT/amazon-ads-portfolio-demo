"""Generate fictional exports for the portfolio dashboard using a fixed seed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from eco_dashboard.sources.dsr import COLUMN_NAMES
from eco_dashboard.sources.orders import USECOLS

START = date(2025, 9, 15)
DAYS = 56
SEED = 10421
UK = ZoneInfo("Europe/London")


@dataclass(frozen=True)
class Campaign:
    product: str
    name: str
    portfolio: str
    price_pence: int
    sku: str


CAMPAIGNS = (
    Campaign("Desk Tray", "Desk Trays | Discovery", "Workspace", 1995, "DEMO-TRAY"),
    Campaign("Drawer Divider Set", "Drawer Dividers | Exact", "Workspace", 2395, "DEMO-DIVIDER"),
    Campaign("Kitchen Storage Set", "Kitchen Storage | Exact", "Home Storage", 2995, "DEMO-STORAGE"),
    Campaign("Shelf Basket", "Shelf Baskets | Broad", "Home Storage", 1695, "DEMO-BASKET"),
)


def demand(hour: int) -> float:
    """Give the fictional store a lunch bump and a larger evening peak."""
    if 18 <= hour <= 22:
        return 1.65
    if 11 <= hour <= 14:
        return 1.1
    if 7 <= hour <= 17:
        return 0.8
    return 0.22


def ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def make_order(
    order_number: int,
    campaign: Campaign,
    day: date,
    hour: int,
    rng: np.random.Generator,
    cancelled: bool = False,
) -> dict:
    local_time = datetime.combine(day, time(hour, int(rng.integers(60))), tzinfo=UK)
    purchased = local_time.astimezone(timezone.utc)
    quantity = int(rng.choice([1, 2, 3], p=[0.91, 0.08, 0.01]))
    status = "Cancelled" if cancelled else "Shipped"
    return {
        "amazon-order-id": f"DEMO-ORDER-{order_number:06d}",
        "order-item-id": f"DEMO-LINE-{order_number:06d}",
        "purchase-date": purchased.isoformat(),
        "last-updated-date": (purchased + timedelta(hours=10)).isoformat(),
        "order-status": status,
        "item-status": status,
        "sales-channel": "Amazon.co.uk",
        "sku": campaign.sku,
        "asin": f"DEMO-{campaign.sku.removeprefix('DEMO-')}",
        "product-name": campaign.product,
        "quantity": quantity,
        "currency": "GBP",
        "item-price": None if cancelled else quantity * campaign.price_pence / 100,
    }


def daily_report(day: date, ppc: list[dict], organic: list[dict], organic_sessions: int) -> dict:
    impressions = sum(row["Impressions"] for row in ppc)
    clicks = sum(row["Clicks"] for row in ppc)
    spend = round(sum(row["Spend"] for row in ppc), 2)
    paid_sales = round(sum(row["7 Day Total Sales"] for row in ppc), 2)
    paid_orders = sum(row["7 Day Total Orders (#)"] for row in ppc)
    paid_units = sum(row["7 Day Total Units (#)"] for row in ppc)
    organic_sales = round(sum(row["item-price"] for row in organic), 2)
    organic_units = sum(row["quantity"] for row in organic)
    organic_orders = len(organic)
    total_orders = paid_orders + organic_orders
    total_sales = paid_sales + organic_sales
    total_sessions = clicks + organic_sessions
    metrics = {
        "day_name": day.strftime("%A"),
        "month": day.strftime("%B"),
        "week": day.isocalendar().week,
        "date": day,
        "ads_impressions": impressions,
        "ads_clicks": clicks,
        "ads_ctr": ratio(clicks, impressions),
        "ads_spend": spend,
        "ads_spend_pct": ratio(spend, total_sales),
        "ads_cpc": ratio(spend, clicks),
        "ads_orders": paid_orders,
        "ads_sales": paid_sales,
        "ads_aov": ratio(paid_sales, paid_orders),
        "acos": ratio(spend, paid_sales),
        "roas": ratio(paid_sales, spend),
        "spu": ratio(spend, paid_units),
        "ads_cfu": ratio(paid_units, clicks),
        "ads_cvr": ratio(paid_orders, clicks),
        "total_sessions": total_sessions,
        "total_orders": total_orders,
        "total_sales": round(total_sales, 2),
        "total_aov": ratio(total_sales, total_orders),
        "total_cfu": ratio(paid_units + organic_units, total_sessions),
        "tacos": ratio(spend, total_sales),
        "total_cvr": ratio(total_orders, total_sessions),
        "organic_sessions": organic_sessions,
        "organic_orders": organic_orders,
        "organic_sales": organic_sales,
        "organic_aov": ratio(organic_sales, organic_orders),
        "organic_cfu": ratio(organic_units, organic_sessions),
        "organic_cvr": ratio(organic_orders, organic_sessions),
        "orders_share_organic": ratio(organic_orders, total_orders),
        "orders_share_ads": ratio(paid_orders, total_orders),
        "sales_share_organic": ratio(organic_sales, total_sales),
        "sales_share_ads": ratio(paid_sales, total_sales),
        "sessions_share_organic": ratio(organic_sessions, total_sessions),
        "sessions_share_ads": ratio(clicks, total_sessions),
    }
    for alias, metric in (
        ("_dup_aov_organic", "organic_aov"), ("_dup_aov_ads", "ads_aov"),
        ("_dup_cfu_organic", "organic_cfu"), ("_dup_cfu_ads", "ads_cfu"),
        ("_dup_cvr_organic", "organic_cvr"), ("_dup_cvr_ads", "ads_cvr"),
        ("_dup_total_aov", "total_aov"),
    ):
        metrics[alias] = metrics[metric]
    return metrics


def generate_reports() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(SEED)
    orders = []
    hourly_campaigns = []
    daily = []
    for day_offset in range(DAYS):
        day = START + timedelta(days=day_offset)
        weekend = day.weekday() >= 5
        day_multiplier = (1.23 if weekend else 1.0) * rng.uniform(0.85, 1.15)
        day_ppc = []
        day_organic = []
        organic_sessions = 0
        for hour in range(24):
            volume = demand(hour) * day_multiplier
            sessions = int(rng.poisson(32 * volume))
            organic_sessions += sessions
            organic_conversions = rng.binomial(sessions, 0.14)
            for _ in range(organic_conversions):
                campaign = CAMPAIGNS[int(rng.integers(len(CAMPAIGNS)))]
                order = make_order(len(orders) + 1, campaign, day, hour, rng)
                day_organic.append(order)
                orders.append(order)

            for campaign in CAMPAIGNS:
                inefficient = campaign == CAMPAIGNS[0] and not weekend and 8 <= hour <= 10
                impressions = int(rng.poisson((1350 if inefficient else 500) * volume))
                clicks = int(rng.binomial(impressions, 0.025))
                conversion = 0.024 if inefficient else (0.16 if 18 <= hour <= 22 else 0.10)
                cpc_pence = rng.integers(95, 125) if inefficient else rng.integers(32, 63)
                paid_orders = []
                for _ in range(rng.binomial(clicks, conversion)):
                    order = make_order(len(orders) + 1, campaign, day, hour, rng)
                    paid_orders.append(order)
                    orders.append(order)
                day_ppc.append({
                    "Start Date": day,
                    "Start Time": f"{hour:02d}:00",
                    "Campaign Name": campaign.name,
                    "Portfolio name": campaign.portfolio,
                    "Country": "United Kingdom",
                    "Impressions": impressions,
                    "Clicks": clicks,
                    "Spend": clicks * int(cpc_pence) / 100,
                    "7 Day Total Sales": round(sum(order["item-price"] for order in paid_orders), 2),
                    "7 Day Total Orders (#)": len(paid_orders),
                    "7 Day Total Units (#)": sum(order["quantity"] for order in paid_orders),
                })

            if rng.random() < 0.08:
                orders.append(make_order(len(orders) + 1, CAMPAIGNS[0], day, hour, rng, cancelled=True))
        hourly_campaigns.extend(day_ppc)
        daily.append(daily_report(day, day_ppc, day_organic, organic_sessions))
    return (
        pd.DataFrame(daily, columns=COLUMN_NAMES),
        pd.DataFrame(orders, columns=USECOLS),
        pd.DataFrame(hourly_campaigns),
    )


def main() -> None:
    daily, orders, campaigns = generate_reports()
    data = ROOT / "data"
    for folder in ("dsr", "all order reports", "ppc_hourly"):
        (data / folder).mkdir(parents=True, exist_ok=True)

    # The order reader converts UTC timestamps back to UK local time.
    local_dates = pd.to_datetime(orders["purchase-date"], utc=True).dt.tz_convert(UK).dt.date
    split = START + timedelta(days=28)
    daily.to_excel(data / "dsr" / "demo_daily_sales.xlsx", sheet_name="Sheet1", index=False)
    orders.loc[local_dates < split].to_csv(
        data / "all order reports" / "demo_orders_part_1.txt", sep="\t", index=False,
    )
    # Repeat three days across both exports to demonstrate order-line deduplication.
    orders.loc[local_dates >= split - timedelta(days=3)].to_csv(
        data / "all order reports" / "demo_orders_part_2.txt", sep="\t", index=False,
    )
    campaigns.loc[campaigns["Start Date"] < split].to_csv(
        data / "ppc_hourly" / "demo_campaigns_part_1.csv", index=False,
    )
    campaigns.loc[campaigns["Start Date"] >= split].to_csv(
        data / "ppc_hourly" / "demo_campaigns_part_2.csv", index=False,
    )
    print(f"Generated {len(daily)} days, {len(orders):,} unique order lines, "
          f"and {len(campaigns):,} campaign-hour rows.")


if __name__ == "__main__":
    main()
