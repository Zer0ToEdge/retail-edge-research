#!/usr/bin/env python3
"""
adx_mean_reversion_test.py

Builds the monthly series for ADX (Adams Diversified Equity Fund) and tests
whether today's discount predicts a later correction.

There is a gap between signal and outcome: signal in month t, outcome from
t+GAP to t+GAP+h. Without the gap, measurement noise in the shared month would
create a correlation by itself.

The CEFConnect data has several days per month, unevenly spaced. This script
takes the last available trading day of each month.

NOTE: The source prices are not adjusted for a split from 1994-10 to 1998-01.
This script does not correct that, so its correlations are not used in the
fact sheet. The correction is in recalculation/adx_recalculation.py.

INPUT:  ADX.csv in the same folder
OUTPUT: adx_premium_discount_monthly.csv, adx_mean_reversion.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

DATA_PATH = Path("ADX.csv")
HORIZONS_MONTHS = [1, 3, 6, 12]
GAP_MONTHS = 1
N_QUANTILES = 5


def load_monthly_series(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";")
    df["date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y")
    df["share_price"] = df["Share Price"].str.replace("$", "", regex=False).astype(float)
    df["nav"] = df["NAV"].str.replace("$", "", regex=False).astype(float)
    df["premium_discount"] = df["Premium / Discount"].str.replace("%", "", regex=False).astype(float) / 100
    df = df.sort_values("date")

    df["year_month"] = df["date"].dt.to_period("M")
    monthly = df.groupby("year_month").last().reset_index()
    monthly["date"] = monthly["year_month"].dt.to_timestamp()
    return monthly[["date", "share_price", "nav", "premium_discount"]].sort_values("date").reset_index(drop=True)


def analyze(df: pd.DataFrame, horizon: int, gap: int = GAP_MONTHS):
    """signal(t) = PD(t); outcome(t) = PD(t+gap+h) - PD(t+gap)."""
    pd_series = df["premium_discount"].to_numpy()
    n = len(pd_series)
    total_shift = gap + horizon
    if n <= total_shift:
        return None

    signal = pd_series[: n - total_shift]
    outcome_start = pd_series[gap : n - horizon]
    outcome_end = pd_series[gap + horizon :]
    outcome = outcome_end - outcome_start

    valid = ~(np.isnan(signal) | np.isnan(outcome))
    signal, outcome = signal[valid], outcome[valid]
    if len(signal) < 30:
        return None

    rho, p = stats.spearmanr(signal, outcome)

    sub = pd.DataFrame({"signal": signal, "outcome": outcome})
    sub["quintile"] = pd.qcut(sub["signal"], N_QUANTILES,
                               labels=[f"Q{i+1}" for i in range(N_QUANTILES)], duplicates="drop")
    quintile_means = sub.groupby("quintile", observed=True)["outcome"].mean()

    return {
        "horizon_months": horizon, "gap_months": gap, "n": len(signal),
        "spearman_rho": rho, "p_value": p, "quintile_means": quintile_means,
    }


def main():
    if not DATA_PATH.exists():
        print(f"{DATA_PATH} not found.")
        return

    monthly = load_monthly_series(DATA_PATH)
    monthly.to_csv("adx_premium_discount_monthly.csv", index=False)

    print(f"Monthly series: {len(monthly)} months, {monthly['date'].min().date()} to "
          f"{monthly['date'].max().date()}")
    print(f"Gap between signal and outcome window: {GAP_MONTHS} month(s)\n")

    print("=" * 70)
    print("PREMIUM/DISCOUNT (monthly, last trading day)")
    print("=" * 70)
    print(monthly["premium_discount"].describe())
    print(f"\nShare of months with a premium (>0): {(monthly['premium_discount'] > 0).mean():.1%}")
    print(f"Share of months with a discount (<0): {(monthly['premium_discount'] < 0).mean():.1%}\n")

    all_results = []
    for h in HORIZONS_MONTHS:
        result = analyze(monthly, h)
        if result:
            all_results.append(result)

    print("=" * 90)
    print("CORRELATION: TODAY'S PREMIUM/DISCOUNT vs. LATER CHANGE (with gap)")
    print("Negative rho = mean reversion.")
    print("=" * 90)
    summary_rows = []
    for r in all_results:
        print(f"\n--- Horizon: {r['horizon_months']} month(s) (n={r['n']}) ---")
        print(f"Spearman rho: {r['spearman_rho']:+.4f}   p-value: {r['p_value']:.2e}")
        print("Quintile means (Q1 = largest discount, Q5 = largest premium):")
        print(r["quintile_means"].to_string())
        summary_rows.append({
            "horizon_months": r["horizon_months"], "n": r["n"],
            "spearman_rho": r["spearman_rho"], "p_value": r["p_value"],
        })

    pd.DataFrame(summary_rows).to_csv("adx_mean_reversion.csv", index=False)

    print("\n" + "=" * 90)
    print("ROBUSTNESS: DOES THE EFFECT HOLD IN BOTH HALVES?")
    print("=" * 90)
    midpoint = monthly["date"].median()
    older = monthly[monthly["date"] < midpoint].reset_index(drop=True)
    newer = monthly[monthly["date"] >= midpoint].reset_index(drop=True)
    print(f"Older half: {older['date'].min().date()} to {older['date'].max().date()}")
    print(f"Newer half: {newer['date'].min().date()} to {newer['date'].max().date()}\n")

    for h in [3, 12]:
        for name, subset in [("OLDER half", older), ("NEWER half", newer)]:
            r = analyze(subset, h)
            if r:
                print(f"{name}, {h} months: rho={r['spearman_rho']:+.4f}  p={r['p_value']:.2e}  n={r['n']}")
        print()

    print(f"Details: adx_mean_reversion.csv")
    print(f"Monthly series: adx_premium_discount_monthly.csv")


if __name__ == "__main__":
    main()
