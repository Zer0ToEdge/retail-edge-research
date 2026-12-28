#!/usr/bin/env python3
"""
uniswap_lp_backtest.py

First test: does a full-range liquidity position (USDC-WETH, Uniswap v3,
0.05% fee tier) beat simply holding 50% ETH / 50% USDC?

NOTE: Run with the v3 fee rate, this script overstates the fees. See
lp_fee_rate_check.py, which reruns it with the v2 rate.

METHOD
------
- Fees: daily apyBase values from DefiLlama (free, no incentive share for
  this pool).
- Impermanent loss (IL): calculated here with the exact AMM formula for a
  full-range position (Uniswap v2 mechanics, mathematically identical to
  an "infinitely wide" v3 position):

      IL multiplier(t) = 2*sqrt(r) / (1+r) - 1,  r = price(t)/price(0)

  Checked against the known reference value: if the price doubles (r=2),
  the formula gives -5.72%, the value quoted in the DeFi literature.
- LP equity curve: daily return = price change including IL + fees of that
  day (derived from apyBase), compounded.
- Comparison: LP position vs. holding 50% ETH / 50% USDC, both from the
  same start date.

REQUIREMENTS
------------
  py -m pip install pandas numpy pyarrow

Expects eth_data/ETHUSDT.parquet and pool_history_<pool_id>.csv in the
same folder.

OUTPUT
------
  lp_backtest_equity_curves.csv
  lp_backtest_stats.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd

POOL_HISTORY_PATH = Path("pool_history_665dc8bc-c79d-4800-97f7-304bf368e547.csv")
ETH_DATA_PATH = Path("eth_data/ETHUSDT.parquet")


def compute_stats(daily_simple_returns: pd.Series) -> dict:
    """Simple returns, cumulative product for the equity curve; log returns
    are taken from the finished curve for volatility/Sharpe."""
    if len(daily_simple_returns) < 30:
        return {}, None

    equity = (1 + daily_simple_returns).cumprod()
    wiped_out = equity <= 0
    if wiped_out.any():
        first_wipeout_idx = wiped_out.idxmax()
        equity = equity.loc[:first_wipeout_idx]
        equity.iloc[-1] = 1e-9

    n_days = len(equity)
    n_years = n_days / 365.25
    if n_years <= 0:
        return {}, None

    total_return = equity.iloc[-1] - 1
    cagr = equity.iloc[-1] ** (1 / n_years) - 1

    log_ret = np.log(equity / equity.shift(1)).dropna()
    annualized_vol = log_ret.std() * np.sqrt(365.25)
    sharpe_like = (log_ret.mean() * 365.25) / annualized_vol if annualized_vol > 0 else np.nan

    running_max = equity.cummax()
    drawdown = equity / running_max - 1
    max_drawdown = drawdown.min()

    return {
        "n_days": n_days,
        "n_years": round(n_years, 2),
        "total_return": total_return,
        "cagr": cagr,
        "annualized_vol": annualized_vol,
        "sharpe_like": sharpe_like,
        "max_drawdown": max_drawdown,
    }, equity


def main():
    if not POOL_HISTORY_PATH.exists() or not ETH_DATA_PATH.exists():
        print(f"Requires {POOL_HISTORY_PATH} and {ETH_DATA_PATH}.")
        return

    print("Loading pool history (DefiLlama) ...")
    pool = pd.read_csv(POOL_HISTORY_PATH)
    pool["timestamp"] = pd.to_datetime(pool["timestamp"], format="ISO8601").dt.normalize()
    pool["timestamp"] = pool["timestamp"].dt.tz_localize(None)
    pool = pool.drop_duplicates(subset="timestamp").set_index("timestamp").sort_index()

    print("Loading ETHUSDT price history ...")
    eth = pd.read_parquet(ETH_DATA_PATH)
    if eth.index.name != "open_time" and "open_time" in eth.columns:
        eth = eth.set_index("open_time")
    eth.index = pd.to_datetime(eth.index, utc=True)
    eth_daily = eth["close"].resample("1D").last().dropna()
    eth_daily.index = eth_daily.index.tz_localize(None)

    # Common period
    combined = pool[["apyBase", "tvlUsd"]].join(eth_daily.rename("eth_price"), how="inner")
    combined = combined.dropna()
    print(f"Common period: {combined.index.min().date()} to "
          f"{combined.index.max().date()} ({len(combined)} days)")

    if len(combined) < 30:
        print("Too few common days -- check the periods of both sources.")
        return

    # Impermanent loss from the exact AMM formula, relative to the start price
    p0 = combined["eth_price"].iloc[0]
    r = combined["eth_price"] / p0
    il_multiplier = 2 * np.sqrt(r) / (1 + r) - 1  # always <= 0

    # Daily fee growth rate from the annualized APY
    daily_fee_rate = combined["apyBase"] / 100 / 365.25

    # LP equity curve: daily return = change of the IL-adjusted price ratio
    # + fees of that day
    lp_value_no_fees = (1 + il_multiplier) * (0.5 * r + 0.5)  # value relative to start, with IL, without fees
    lp_daily_return_price_only = lp_value_no_fees.pct_change()
    lp_daily_return_total = lp_daily_return_price_only.fillna(0) + daily_fee_rate

    hold_value = 0.5 * r + 0.5
    hold_daily_return = hold_value.pct_change().fillna(0)

    stats_lp, equity_lp = compute_stats(lp_daily_return_total.iloc[1:])
    stats_hold, equity_hold = compute_stats(hold_daily_return.iloc[1:])

    equity_df = pd.DataFrame({
        "LP_position": equity_lp,
        "Hold_50_50": equity_hold,
    })
    equity_df.to_csv("lp_backtest_equity_curves.csv")

    stats_df = pd.DataFrame([
        {"portfolio": "LP_position (fees + IL)", **stats_lp},
        {"portfolio": "Hold_50_50 (no LP)", **stats_hold},
    ])
    stats_df.to_csv("lp_backtest_stats.csv", index=False)

    print("\n" + "=" * 90)
    print("FULL-RANGE LP POSITION vs. HOLDING (50% ETH / 50% USDC)")
    print("=" * 90)
    print(stats_df.to_string(index=False))

    total_il = il_multiplier.iloc[-1]
    total_fee_growth = (1 + daily_fee_rate).cumprod().iloc[-1] - 1
    print(f"\nFor context: cumulative IL at the end: {total_il:+.2%}, "
          f"cumulative fee growth (isolated): {total_fee_growth:+.2%}")
    print(f"\nDetails: lp_backtest_stats.csv")
    print(f"Equity curves: lp_backtest_equity_curves.csv")


if __name__ == "__main__":
    main()
