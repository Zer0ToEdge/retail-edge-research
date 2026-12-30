#!/usr/bin/env python3
"""
cef_broad_mean_reversion_test.py

First test over the broad fund panel. The discount is adjusted for the fund's
own average (252 days) and for the average of all funds on that day. There is a
gap of 5 days between signal and outcome.

  1. Does the adjusted discount move back?
  2. Does a low discount predict a higher total return?

NOTE: The windows overlap heavily and the funds move together, so the p-values
are far too small. A discount measured against its own average tends to move
back by construction. The fact sheet therefore uses cef_broad_recalculation.py
for question 2.

INPUT:  cef_total_return_panel.csv
OUTPUT: cef_mean_reversion_results.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

PANEL_PATH = Path("cef_total_return_panel.csv")

ROLLING_WINDOW_DAYS = 252
MIN_ROLLING_PERIODS = 126
GAP_DAYS = 5
HORIZONS_DAYS = [10, 20, 60, 120]
N_QUANTILES = 5


def simple_stationarity_check(series: np.ndarray) -> tuple:
    """Simple AR(1) regression, not a formal ADF test:
    delta_y[t] = alpha + beta*y[t-1] + error. Clearly negative beta =
    stationary, beta near 0 = close to a random walk."""
    y = series[~np.isnan(series)]
    if len(y) < 100:
        return np.nan, np.nan
    y_lag = y[:-1]
    delta_y = np.diff(y)
    slope, intercept, r_value, p_value, std_err = stats.linregress(y_lag, delta_y)
    return slope, p_value


def build_two_way_demeaned(panel: pd.DataFrame) -> pd.DataFrame:
    panel = panel.sort_values(["ticker", "DataDate"]).copy()

    panel["own_rolling_mean"] = (
        panel.groupby("ticker")["DiscountData"]
        .transform(lambda s: s.shift(1).rolling(ROLLING_WINDOW_DAYS, min_periods=MIN_ROLLING_PERIODS).mean())
    )
    panel["cross_sectional_mean"] = panel.groupby("DataDate")["DiscountData"].transform("mean")

    panel["demeaned_discount"] = (
        panel["DiscountData"] - panel["own_rolling_mean"] - panel["cross_sectional_mean"]
    )
    return panel


def gap_based_test(panel: pd.DataFrame, gap: int, horizon: int, outcome_col: str, is_cumulative_return: bool):
    """Goes through each fund separately, then evaluates all together.

    With is_cumulative_return=False, outcome_col is ignored and the adjusted
    discount is used for both signal and outcome."""
    all_signals, all_outcomes = [], []

    for ticker, group in panel.groupby("ticker"):
        group = group.sort_values("DataDate").reset_index(drop=True)
        signal_vals = group["demeaned_discount"].to_numpy()

        n = len(group)
        total_shift = gap + horizon
        if n <= total_shift:
            continue

        valid_signal_mask = ~np.isnan(signal_vals[: n - total_shift])
        signal = signal_vals[: n - total_shift][valid_signal_mask]

        if is_cumulative_return:
            outcome_source = group[outcome_col].to_numpy()
            cum_returns = pd.Series(outcome_source).add(1).cumprod().to_numpy()
            outcome_start = cum_returns[gap : n - horizon]
            outcome_end = cum_returns[gap + horizon :]
            outcome = (outcome_end / outcome_start - 1)[valid_signal_mask]
        else:
            # Same adjusted basis as the signal
            outcome_start = signal_vals[gap : n - horizon]
            outcome_end = signal_vals[gap + horizon :]
            outcome = (outcome_end - outcome_start)[valid_signal_mask]

        all_signals.extend(signal)
        all_outcomes.extend(outcome)

    if len(all_signals) < 50:
        return None

    signal_arr = np.array(all_signals)
    outcome_arr = np.array(all_outcomes)
    rho, p = stats.spearmanr(signal_arr, outcome_arr)

    sub = pd.DataFrame({"signal": signal_arr, "outcome": outcome_arr})
    sub["quintile"] = pd.qcut(sub["signal"], N_QUANTILES,
                               labels=[f"Q{i+1}" for i in range(N_QUANTILES)], duplicates="drop")
    quintile_means = sub.groupby("quintile", observed=True)["outcome"].mean()

    return {"n": len(signal_arr), "rho": rho, "p_value": p, "quintile_means": quintile_means}


def main():
    if not PANEL_PATH.exists():
        print(f"{PANEL_PATH} not found.")
        return

    panel = pd.read_csv(PANEL_PATH, parse_dates=["DataDate"])
    print(f"{len(panel)} rows, {panel['ticker'].nunique()} funds loaded.\n")

    panel = build_two_way_demeaned(panel)
    n_valid_signal = panel["demeaned_discount"].notna().sum()
    print(f"{n_valid_signal} rows with a valid adjusted signal "
          f"(after the start-up of the {ROLLING_WINDOW_DAYS}-day window).\n")

    print("=" * 100)
    print("PRELIMINARY CHECK: STATIONARITY")
    print("Why it matters: with a series close to a random walk,")
    print("every reversion test shows false signals.")
    print("=" * 100)
    betas = []
    for ticker, group in panel.groupby("ticker"):
        beta, p = simple_stationarity_check(group.sort_values("DataDate")["demeaned_discount"].to_numpy())
        if not np.isnan(beta):
            betas.append(beta)
    betas = np.array(betas)
    print(f"Median beta over all funds: {np.median(betas):+.5f}")
    print(f"Share of funds with clearly negative beta (< -0.01): "
          f"{(betas < -0.01).mean():.1%}")
    if np.median(betas) > -0.005:
        print("\nWARNING: the median beta is close to zero, the data may be too")
        print("close to a random walk to trust the next test.")
    else:
        print("\nOK: the median beta is clearly negative, the data look stationary.")
        print("The next test should not be distorted by spurious regression.")
    print()

    all_results = []

    print("=" * 100)
    print("QUESTION 1: DOES THE ADJUSTED DISCOUNT MOVE BACK?")
    print("=" * 100)
    for h in HORIZONS_DAYS:
        result = gap_based_test(panel, GAP_DAYS, h, "DiscountData", is_cumulative_return=False)
        if result:
            print(f"\n--- Horizon {h} trading days (n={result['n']}) ---")
            print(f"Spearman rho: {result['rho']:+.4f}   p-value: {result['p_value']:.4f}")
            print(result["quintile_means"].to_string())
            all_results.append({"question": "discount_reversion", "horizon": h,
                                 "n": result["n"], "rho": result["rho"], "p_value": result["p_value"]})

    print("\n" + "=" * 100)
    print("QUESTION 2: DOES A LOW DISCOUNT PREDICT A HIGHER TOTAL RETURN?")
    print("=" * 100)
    for h in HORIZONS_DAYS:
        result = gap_based_test(panel, GAP_DAYS, h, "total_return", is_cumulative_return=True)
        if result:
            print(f"\n--- Horizon {h} trading days (n={result['n']}) ---")
            print(f"Spearman rho: {result['rho']:+.4f}   p-value: {result['p_value']:.4f}")
            print(result["quintile_means"].apply(lambda x: f"{x:+.2%}").to_string())
            all_results.append({"question": "total_return_prediction", "horizon": h,
                                 "n": result["n"], "rho": result["rho"], "p_value": result["p_value"]})

    pd.DataFrame(all_results).to_csv("cef_mean_reversion_results.csv", index=False)
    print(f"\nDetails: cef_mean_reversion_results.csv")


if __name__ == "__main__":
    main()
