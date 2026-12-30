#!/usr/bin/env python3
"""
check_cef_data_quality.py

Number of days, first and last day and largest gap for each fund.

INPUT:  cef_price_data/, cef_distribution_data/
OUTPUT: cef_data_quality.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd

PRICE_DIR = Path("cef_price_data")
DIST_DIR = Path("cef_distribution_data")


def analyze_price_file(path: Path) -> dict:
    df = pd.read_csv(path)
    df["DataDate"] = pd.to_datetime(df["DataDate"], errors="coerce")
    df = df.dropna(subset=["DataDate"]).sort_values("DataDate")

    if len(df) == 0:
        return {"ticker": path.stem, "n_days": 0, "date_min": None, "date_max": None, "max_gap_days": None}

    gaps = df["DataDate"].diff().dt.days.dropna()
    max_gap = gaps.max() if len(gaps) > 0 else 0

    return {
        "ticker": path.stem, "n_days": len(df),
        "date_min": df["DataDate"].min(), "date_max": df["DataDate"].max(),
        "max_gap_days": max_gap,
    }


def main():
    if not PRICE_DIR.exists():
        print(f"{PRICE_DIR} not found.")
        return

    price_files = list(PRICE_DIR.glob("*.csv"))
    print(f"{len(price_files)} price files found.\n")

    results = [analyze_price_file(f) for f in price_files]
    quality_df = pd.DataFrame(results)
    quality_df.to_csv("cef_data_quality.csv", index=False)

    print("=" * 90)
    print("TRADING DAYS PER FUND")
    print("=" * 90)
    print(quality_df["n_days"].describe())

    print("\n" + "=" * 90)
    print("LARGEST GAP (DAYS) BETWEEN TWO REPORTS")
    print("=" * 90)
    print(quality_df["max_gap_days"].describe())

    print("\n" + "=" * 90)
    print("HOW MANY FUNDS REMAIN AT DIFFERENT THRESHOLDS?")
    print("=" * 90)
    for min_days in [500, 1000, 1500, 2000, 2500]:
        for max_gap in [10, 20, 30, 60]:
            passing = quality_df[
                (quality_df["n_days"] >= min_days) &
                (quality_df["max_gap_days"].fillna(99999) <= max_gap)
            ]
            print(f"  At least {min_days:4d} days, largest gap {max_gap:2d} days: "
                  f"{len(passing)} of {len(quality_df)} funds remain")

    if DIST_DIR.exists():
        dist_tickers = {f.stem for f in DIST_DIR.glob("*.csv")}
        price_tickers = {f.stem for f in price_files}
        both = dist_tickers & price_tickers
        print(f"\n{len(both)} funds have both price and distribution data.")

    print(f"\nDetails: cef_data_quality.csv")


if __name__ == "__main__":
    main()
