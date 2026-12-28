#!/usr/bin/env python3
"""
uniswap_lp_concentrated_backtest.py

Extends uniswap_lp_backtest.py with Uniswap v3 concentration: instead of a
full-range position (mathematically equivalent to v2), a position with a
fixed price range [Pa, Pb] around the entry price is simulated.

METHOD
------
Position value formula (checked against several sources and reference values):

    Pa <= P <= Pb:  Value(P) = L * (2*sqrt(P) - P/sqrt(Pb) - sqrt(Pa))
    P <= Pa:        Value(P) = L * P * (1/sqrt(Pa) - 1/sqrt(Pb))  [100% token X]
    P >= Pb:        Value(P) = L * (sqrt(Pb) - sqrt(Pa))          [100% token Y]

L is scaled so that Value(P0) = starting capital. Tested against: (1) the
capital efficiency reference value 3.41x quoted in the literature for a
symmetric n=2 range, (2) continuity at the range boundary (no jump),
(3) convergence to the full-range IL formula (-5.72% if the price doubles)
for a very wide range.

SIMPLIFICATION: The fee rate (apyBase from DefiLlama) is applied UNCHANGED
on days when the price is inside the range. It is not scaled up by the
capital efficiency factor. The simulation therefore shows the core risk of
concentration (no fees outside the range, larger IL inside it), but
probably UNDERSTATES the additional fee income of concentrated positions
compared with the pool average.

REQUIREMENTS
------------
  py -m pip install pandas numpy pyarrow

OUTPUT
------
  lp_concentrated_stats.csv
  lp_rebalancing_stats.csv
  lp_sweet_spot_search.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd

POOL_HISTORY_PATH = Path("pool_history_665dc8bc-c79d-4800-97f7-304bf368e547.csv")
ETH_DATA_PATH = Path("eth_data/ETHUSDT.parquet")

RANGE_WIDTHS = [0.05, 0.10, 0.20, 0.35, 0.50]


def position_value(P: float, Pa: float, Pb: float, L: float) -> float:
    sp, spa, spb = np.sqrt(P), np.sqrt(Pa), np.sqrt(Pb)
    if P <= Pa:
        return L * P * (1 / spa - 1 / spb)
    elif P >= Pb:
        return L * (spb - spa)
    else:
        return L * (2 * sp - P / spb - spa)


def compute_stats(daily_simple_returns: pd.Series):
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
    max_drawdown = (equity / running_max - 1).min()
    return {
        "n_days": n_days, "n_years": round(n_years, 2), "total_return": total_return,
        "cagr": cagr, "annualized_vol": annualized_vol, "sharpe_like": sharpe_like,
        "max_drawdown": max_drawdown,
    }, equity


def simulate_range(prices: pd.Series, daily_fee_rate: pd.Series, width: float):
    """Simulates a static (not re-centered) range from entry to end. Fees
    only on days when the price was inside the range."""
    P0 = prices.iloc[0]
    Pa, Pb = P0 * (1 - width), P0 * (1 + width)
    L = 1.0 / position_value(P0, Pa, Pb, 1.0)

    values = prices.apply(lambda p: position_value(p, Pa, Pb, L))
    in_range = (prices >= Pa) & (prices <= Pb)

    daily_value_return = values.pct_change().fillna(0)
    daily_fees_earned = daily_fee_rate.where(in_range, 0.0)
    daily_total_return = daily_value_return + daily_fees_earned

    pct_days_in_range = in_range.mean()
    return daily_total_return.iloc[1:], pct_days_in_range


GAS_COST_SCENARIOS = [0.0, 0.001, 0.005, 0.01]  # share of position value per rebalancing

# Finer grid to check whether there is a "sweet spot": narrow enough for
# high capital efficiency, but not so narrow that gas costs and
# loss-versus-rebalancing (LVR) consume the gain.
FINE_WIDTH_GRID = [0.02, 0.03, 0.05, 0.07, 0.10, 0.15, 0.20, 0.30, 0.50, 0.75, 1.00]
SWEET_SPOT_GAS_COST = 0.005  # assumption (0.5%) for the grid search


def simulate_range_with_rebalancing(prices: pd.Series, daily_fee_rate: pd.Series,
                                     width: float, gas_cost_pct: float):
    """Price-dependent rebalancing: as soon as the price leaves the current
    range, the position (minus gas costs) is re-centered on the price at
    that time. Needs a sequential loop because the position definition
    changes during the simulation."""
    dates = prices.index
    P0 = prices.iloc[0]
    Pa, Pb = P0 * (1 - width), P0 * (1 + width)
    L = 1.0 / position_value(P0, Pa, Pb, 1.0)

    daily_returns = []
    n_rebalances = 0

    for i in range(1, len(prices)):
        P_prev, P_curr = prices.iloc[i - 1], prices.iloc[i]

        val_prev = position_value(P_prev, Pa, Pb, L)
        val_curr = position_value(P_curr, Pa, Pb, L)
        price_return = (val_curr / val_prev - 1) if val_prev > 0 else 0.0

        in_range_today = Pa <= P_curr <= Pb
        fee_today = daily_fee_rate.iloc[i] if in_range_today else 0.0

        day_return = price_return + fee_today

        if P_curr < Pa or P_curr > Pb:
            day_return -= gas_cost_pct
            n_rebalances += 1
            P0 = P_curr
            Pa, Pb = P0 * (1 - width), P0 * (1 + width)
            L = 1.0 / position_value(P0, Pa, Pb, 1.0)

        daily_returns.append(day_return)

    return pd.Series(daily_returns, index=dates[1:]), n_rebalances


def main():
    if not POOL_HISTORY_PATH.exists() or not ETH_DATA_PATH.exists():
        print(f"Requires {POOL_HISTORY_PATH} and {ETH_DATA_PATH}.")
        return

    pool = pd.read_csv(POOL_HISTORY_PATH)
    pool["timestamp"] = pd.to_datetime(pool["timestamp"], format="ISO8601").dt.normalize()
    pool["timestamp"] = pool["timestamp"].dt.tz_localize(None)
    pool = pool.drop_duplicates(subset="timestamp").set_index("timestamp").sort_index()

    eth = pd.read_parquet(ETH_DATA_PATH)
    if eth.index.name != "open_time" and "open_time" in eth.columns:
        eth = eth.set_index("open_time")
    eth.index = pd.to_datetime(eth.index, utc=True)
    eth_daily = eth["close"].resample("1D").last().dropna()
    eth_daily.index = eth_daily.index.tz_localize(None)

    combined = pool[["apyBase"]].join(eth_daily.rename("eth_price"), how="inner").dropna()
    print(f"Common period: {combined.index.min().date()} to "
          f"{combined.index.max().date()} ({len(combined)} days)\n")

    daily_fee_rate = combined["apyBase"] / 100 / 365.25
    prices = combined["eth_price"]

    all_stats = []
    for width in RANGE_WIDTHS:
        returns, pct_in_range = simulate_range(prices, daily_fee_rate, width)
        stats, _ = compute_stats(returns)
        if stats:
            stats["range_width_pct"] = f"+-{width:.0%}"
            stats["pct_days_in_range"] = pct_in_range
            all_stats.append(stats)

    r = prices / prices.iloc[0]
    il_full = 2 * np.sqrt(r) / (1 + r) - 1
    full_value = (1 + il_full) * (0.5 * r + 0.5)
    full_returns = full_value.pct_change().fillna(0) + daily_fee_rate
    stats_full, _ = compute_stats(full_returns.iloc[1:])
    stats_full["range_width_pct"] = "full (v2 equivalent)"
    stats_full["pct_days_in_range"] = 1.0
    all_stats.append(stats_full)

    stats_df = pd.DataFrame(all_stats)
    cols = ["range_width_pct", "pct_days_in_range", "n_years", "total_return",
            "cagr", "annualized_vol", "sharpe_like", "max_drawdown"]
    stats_df = stats_df[[c for c in cols if c in stats_df.columns]]
    stats_df.to_csv("lp_concentrated_stats.csv", index=False)

    print("=" * 100)
    print("CONCENTRATED LIQUIDITY (STATIC): COMPARISON OF RANGE WIDTHS")
    print("=" * 100)
    print(stats_df.to_string(index=False))
    print(f"\nDetails: lp_concentrated_stats.csv")

    # --- Rebalancing simulation: the narrower ranges, which did worst in the
    # static version, now with price-dependent re-centering and several gas
    # cost assumptions ---
    print("\n" + "=" * 100)
    print("WITH PRICE-DEPENDENT REBALANCING (range is re-centered when left)")
    print("=" * 100)

    rebal_results = []
    for width in [0.05, 0.10, 0.20]:
        for gas_pct in GAS_COST_SCENARIOS:
            returns, n_rebal = simulate_range_with_rebalancing(prices, daily_fee_rate, width, gas_pct)
            stats, _ = compute_stats(returns)
            if stats:
                stats["range_width_pct"] = f"+-{width:.0%}"
                stats["gas_cost_pct_per_rebal"] = f"{gas_pct:.1%}"
                stats["n_rebalances"] = n_rebal
                rebal_results.append(stats)

    rebal_df = pd.DataFrame(rebal_results)
    cols2 = ["range_width_pct", "gas_cost_pct_per_rebal", "n_rebalances", "total_return",
             "cagr", "annualized_vol", "sharpe_like", "max_drawdown"]
    rebal_df = rebal_df[[c for c in cols2 if c in rebal_df.columns]]
    rebal_df.to_csv("lp_rebalancing_stats.csv", index=False)

    print(rebal_df.to_string(index=False))
    print(f"\nFor comparison, full range (from the table above): "
          f"total_return={stats_full['total_return']:+.2%}, cagr={stats_full['cagr']:+.2%}")
    print(f"\nDetails: lp_rebalancing_stats.csv")

    # --- Sweet spot search: finer grid with one fixed gas cost assumption,
    # to show the shape of the curve ---
    print("\n" + "=" * 100)
    print(f"SWEET SPOT SEARCH: FINE GRID AT {SWEET_SPOT_GAS_COST:.1%} GAS COST PER REBALANCING")
    print("=" * 100)

    sweet_spot_results = []
    for width in FINE_WIDTH_GRID:
        returns, n_rebal = simulate_range_with_rebalancing(
            prices, daily_fee_rate, width, SWEET_SPOT_GAS_COST
        )
        stats, _ = compute_stats(returns)
        if stats:
            sweet_spot_results.append({
                "range_width_pct": f"+-{width:.0%}",
                "n_rebalances": n_rebal,
                "total_return": stats["total_return"],
                "cagr": stats["cagr"],
                "max_drawdown": stats["max_drawdown"],
            })

    sweet_spot_df = pd.DataFrame(sweet_spot_results)
    sweet_spot_df.to_csv("lp_sweet_spot_search.csv", index=False)
    print(sweet_spot_df.to_string(index=False))

    if len(sweet_spot_df) > 0:
        best_idx = sweet_spot_df["total_return"].idxmax()
        print(f"\nBest range width in this grid: "
              f"{sweet_spot_df.loc[best_idx, 'range_width_pct']} "
              f"(total_return={sweet_spot_df.loc[best_idx, 'total_return']:+.2%})")

    print(f"\nDetails: lp_sweet_spot_search.csv")


if __name__ == "__main__":
    main()
