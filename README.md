# Amazon UK Ads & Sales Dashboard

A Streamlit portfolio demo for comparing Amazon UK sales, organic performance, order timing, and hourly campaign efficiency. All orders, products, campaigns, and financial figures in this repository are fictional.

## Run locally

Use Python 3.10 or newer.

```powershell
python -m pip install -r requirements.txt
python main.py
```

Open the local URL printed by Streamlit. The launcher builds the daily sales and order caches on startup. The Hourly PPC Analysis page builds its cache on first use.

## Explore the demo

1. Open **Hourly Patterns** to see how order demand varies across the day in UK local time.
2. Open **Hourly PPC Analysis** and select **Workspace** and **Desk Trays | Discovery**.
3. Start with the **Weekday heatmap** on ACOS. Compare weekday mornings (08:00 to 10:00) with evenings (18:00 to 22:00), then switch to **Spend with no sales** to check hours where the campaign spent without generating attributed sales. **Compare hours** shows whether a pattern repeats across dates.

The generator gives the discovery campaign higher click costs and lower conversion rates on weekday mornings. Evening shopping demand is stronger. These patterns are deliberate demo inputs. The comparison illustrates how someone could identify time slots to investigate.

## Demo fixtures

The fixtures span 15 September to 9 November 2025. The sales, order, and ad reports are generated together, so daily totals can be reconciled across sources.

| Folder | Format and contents |
| --- | --- |
| `data/dsr/` | Daily sales and traffic workbook with paid, organic, and total metrics |
| `data/all order reports/` | Tab-separated order exports with overlapping dates, cancelled orders, and UTC timestamps |
| `data/ppc_hourly/` | Hourly campaign CSVs with four campaigns across two portfolios, using UK local report hours |

In the synthetic scenario, paid orders are credited to the same hour as their purchase. The report uses Amazon-style field names for parser compatibility. Real advertising reports can have a different attribution basis.

Regenerate the same values or rebuild the local caches with these commands.

```powershell
python scripts/generate_demo_data.py
python scripts/build_data.py --force
python scripts/build_ppc_data.py --force
```

The generator uses a fixed seed and writes into the demo repository only. Generated Parquet caches live in `data/processed/`.
