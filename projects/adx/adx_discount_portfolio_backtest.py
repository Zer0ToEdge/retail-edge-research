#!/usr/bin/env python3
"""
adx_discount_portfolio_backtest.py

FIRST VERSION, kept to show the original rule. It assumes a constant
distribution of 7% a year and uses prices with a split error (1994-10 to
1998-01). The final numbers come from recalculation/adx_recalculation.py.

RULE
----
- Signal in month t: the discount is in the lowest part (BOTTOM_QUANTILE) of
  the TRAILING_MONTHS months before. Only past data is used.
- The position opens one month later. It earns the returns of the months t+1
  to t+1+HOLDING_MONTHS, which is 13 months, not 12.
- Overlapping positions: invested or not invested, nothing in between.
- Months without a position earn 0%.

INPUT:  adx_premium_discount_monthly.csv (from adx_mean_reversion_test.py)
OUTPUT: adx_portfolio_backtest_stats.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd

DATA_PATH = Path("adx_premium_discount_monthly.csv")
TRAILING_MONTHS = 36
BOTTOM_QUANTILE = 0.2
HOLDING_MONTHS = 12
MIN_HISTORY_MONTHS = 36

# ASSUMPTION, later replaced by real distributions (8.15% a year on average).
# Only applied in months with a position.
ANNUAL_DISTRIBUTION_RATE = 0.07


def compute_stats(simple_returns: pd.Series) -> dict:
    if len(simple_returns) < 12:
        return {}
    equity = (1 + simple_returns).cumprod()
    n_months = len(equity)
    n_years = n_months / 12
    total_return = equity.iloc[-1] - 1
    cagr = equity.iloc[-1] ** (1 / n_years) - 1 if n_years > 0 else np.nan
    log_ret = np.log(equity / equity.shift(1)).dropna()
    annualized_vol = log_ret.std() * np.sqrt(12)
    sharpe_like = (log_ret.mean() * 12) / annualized_vol if annualized_vol > 0 else np.nan
    running_max = equity.cummax()
    max_drawdown = (equity / running_max - 1).min()
    return {
        "n_months": n_months, "n_years": round(n_years, 2), "total_return": total_return,
        "cagr": cagr, "annualized_vol": annualized_vol, "sharpe_like": sharpe_like,
        "max_drawdown": max_drawdown,
    }


def build_signal_driven_returns(monthly: pd.DataFrame) -> pd.Series:
    """Returns over the whole period: price return plus distribution in months
    with at least one open position, otherwise 0% (cash)."""
    dates = monthly["date"].tolist()
    pd_vals = monthly["premium_discount"].tolist()
    price_returns = monthly["share_price"].pct_change().tolist()

    n = len(monthly)
    open_positions = []

    for t in range(MIN_HISTORY_MONTHS, n):
        trailing = pd_vals[t - TRAILING_MONTHS: t]
        if len(trailing) < TRAILING_MONTHS:
            continue
        threshold = np.quantile(trailing, BOTTOM_QUANTILE)
        if pd_vals[t] <= threshold:
            entry_idx = t + 1
            exit_idx = min(entry_idx + HOLDING_MONTHS, n - 1)
            if entry_idx < n:
                open_positions.append((entry_idx, exit_idx))

    is_active = [False] * n
    for start_idx, end_idx in open_positions:
        for t in range(start_idx, end_idx + 1):
            if t < n:
                is_active[t] = True

    monthly_dist_rate = ANNUAL_DISTRIBUTION_RATE / 12

    result_vals = []
    for t in range(n):
        if is_active[t] and not np.isnan(price_returns[t]):
            result_vals.append(price_returns[t] + monthly_dist_rate)
        else:
            result_vals.append(0.0)

    return pd.Series(result_vals, index=pd.DatetimeIndex(dates)), is_active


def main():
    if not DATA_PATH.exists():
        print(f"{DATA_PATH} not found, run adx_mean_reversion_test.py first.")
        return

    monthly = pd.read_csv(DATA_PATH, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    print(f"Loaded: {len(monthly)} months, {monthly['date'].min().date()} to "
          f"{monthly['date'].max().date()}\n")

    print(f"Rule: discount in the lowest {BOTTOM_QUANTILE:.0%} of the "
          f"previous {TRAILING_MONTHS} months (past data only)")
    print(f"Holding period per signal: {HOLDING_MONTHS} months after the entry month\n")

    signal_returns, is_active = build_signal_driven_returns(monthly)
    n_active = sum(is_active)
    print(f"Signal strategy: invested in {n_active} of {len(monthly)} months "
          f"({n_active/len(monthly):.1%}), the rest in cash (0% return)")

    # Both curves over the same period, starting when there is enough history
    eval_start = MIN_HISTORY_MONTHS
    benchmark_returns = monthly.set_index("date")["share_price"].pct_change().iloc[eval_start:]
    benchmark_returns = benchmark_returns + ANNUAL_DISTRIBUTION_RATE / 12  # always invested
    signal_returns = signal_returns.iloc[eval_start:]

    stats_signal = compute_stats(signal_returns)
    stats_bench = compute_stats(benchmark_returns)

    stats_df = pd.DataFrame([
        {"portfolio": "Signal_bottom_quintile_discount", **stats_signal},
        {"portfolio": "Benchmark_buy_and_hold", **stats_bench},
    ])
    stats_df.to_csv("adx_portfolio_backtest_stats.csv", index=False)

    print("\n" + "=" * 90)
    print("SIGNAL STRATEGY vs. BUY AND HOLD")
    print("=" * 90)
    print(stats_df.to_string(index=False))
    print(f"\nDetails: adx_portfolio_backtest_stats.csv")


if __name__ == "__main__":
    main()
