#!/usr/bin/env python3
"""
build_cef_total_return_panel.py

Combines prices, NAV, discounts and distributions of all qualified funds and
calculates the total return: price return plus distribution on the ex-date.
Qualified: at least 2,000 days, no gap above 20 days.

INPUT:  cef_price_data/, cef_distribution_data/, cef_data_quality.csv
OUTPUT: cef_total_return_panel.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd

PRICE_DIR = Path("cef_price_data")
DIST_DIR = Path("cef_distribution_data")
QUALITY_PATH = Path("cef_data_quality.csv")

MIN_DAYS = 2000
MAX_GAP_DAYS = 20


def load_price_data(ticker: str) -> pd.DataFrame:
    path = PRICE_DIR / f"{ticker}.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["DataDate"] = pd.to_datetime(df["DataDate"], errors="coerce")
    df = df.dropna(subset=["DataDate"]).sort_values("DataDate").reset_index(drop=True)
    return df[["DataDate", "NAVData", "Data", "DiscountData"]]


def load_distribution_data(ticker: str) -> pd.DataFrame:
    path = DIST_DIR / f"{ticker}.csv"
    if not path.exists():
        return pd.DataFrame(columns=["ExDivDate", "TotDiv"])
    df = pd.read_csv(path)
    if "ExDivDateDisplay" not in df.columns or "TotDiv" not in df.columns:
        return pd.DataFrame(columns=["ExDivDate", "TotDiv"])
    df["ExDivDate"] = pd.to_datetime(df["ExDivDateDisplay"], errors="coerce", format="%m/%d/%Y")
    df = df.dropna(subset=["ExDivDate"])
    return df[["ExDivDate", "TotDiv"]].groupby("ExDivDate", as_index=False)["TotDiv"].sum()


def compute_total_return_series(price_df: pd.DataFrame, dist_df: pd.DataFrame) -> pd.DataFrame:
    df = price_df.copy()
    df["price_return"] = df["Data"].pct_change()

    dist_map = dist_df.set_index("ExDivDate")["TotDiv"].to_dict()
    df["distribution"] = df["DataDate"].map(dist_map).fillna(0.0)
    df["prior_price"] = df["Data"].shift(1)
    df["dist_yield"] = np.where(df["prior_price"] > 0, df["distribution"] / df["prior_price"], 0.0)

    df["total_return"] = df["price_return"].fillna(0.0) + df["dist_yield"]
    return df


def main():
    if not QUALITY_PATH.exists():
        print(f"{QUALITY_PATH} not found, run check_cef_data_quality.py first.")
        return

    quality = pd.read_csv(QUALITY_PATH)
    qualified = quality[
        (quality["n_days"] >= MIN_DAYS) &
        (quality["max_gap_days"].fillna(99999) <= MAX_GAP_DAYS)
    ]
    tickers = qualified["ticker"].tolist()
    print(f"{len(tickers)} qualified funds (at least {MIN_DAYS} days, largest gap {MAX_GAP_DAYS} days).\n")

    all_panels = []
    n_with_dist, n_without_dist = 0, 0

    for i, ticker in enumerate(tickers):
        price_df = load_price_data(ticker)
        if price_df is None or len(price_df) == 0:
            continue

        dist_df = load_distribution_data(ticker)
        if len(dist_df) > 0:
            n_with_dist += 1
        else:
            n_without_dist += 1

        panel = compute_total_return_series(price_df, dist_df)
        panel["ticker"] = ticker
        all_panels.append(panel)

        if (i + 1) % 50 == 0:
            print(f"  [{i+1}/{len(tickers)}] done ...")

    combined = pd.concat(all_panels, ignore_index=True)
    combined.to_csv("cef_total_return_panel.csv", index=False)

    print(f"\n{len(combined)} rows, {combined['ticker'].nunique()} funds.")
    print(f"{n_with_dist} funds with distribution data, {n_without_dist} without "
          f"(price return only).\n")

    print("Daily total returns (plausibility check):")
    print(combined["total_return"].describe())

    print(f"\nSaved: cef_total_return_panel.csv")


if __name__ == "__main__":
    main()
