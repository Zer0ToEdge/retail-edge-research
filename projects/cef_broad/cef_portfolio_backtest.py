#!/usr/bin/env python3
"""
cef_portfolio_backtest.py

FIRST VERSION of the portfolio test, called "sweet spot" here. The final
numbers come from cef_broad_recalculation.py.

RULE
----
Every 21 trading days, rank all funds by adjusted discount and hold those
between the 40th and 80th percentile, equal weight. This range was chosen after
the first test had shown the best results there, on the same data.
Benchmark: all funds, equal weight.

KNOWN PROBLEMS
--------------
- A swap is charged twice: 0.5% for the fund sold and 0.5% for the fund bought,
  although 0.5% is meant as the cost of a round trip.
- The funds are selected with the closing discount of a day and credited with
  the return of the same day.

INPUT:  cef_total_return_panel.csv
OUTPUT: cef_portfolio_stats.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd

PANEL_PATH = Path("cef_total_return_panel.csv")

ROLLING_WINDOW_DAYS = 252
MIN_ROLLING_PERIODS = 126
REBALANCE_FREQUENCY_DAYS = 21
LOWER_PERCENTILE = 0.40
UPPER_PERCENTILE = 0.80
ROUND_TRIP_COST = 0.005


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


def compute_stats(daily_returns: pd.Series) -> dict:
    if len(daily_returns) < 30:
        return {}
    equity = (1 + daily_returns).cumprod()
    n_days = len(equity)
    n_years = n_days / 252
    total_return = equity.iloc[-1] - 1
    cagr = equity.iloc[-1] ** (1 / n_years) - 1 if n_years > 0 else np.nan
    log_ret = np.log(equity / equity.shift(1)).dropna()
    annualized_vol = log_ret.std() * np.sqrt(252) if len(log_ret) > 1 else np.nan
    sharpe_like = (log_ret.mean() * 252) / annualized_vol if annualized_vol and annualized_vol > 0 else np.nan
    running_max = equity.cummax()
    max_drawdown = (equity / running_max - 1).min()
    return {
        "n_days": n_days, "n_years": round(n_years, 2), "total_return": total_return,
        "cagr": cagr, "annualized_vol": annualized_vol, "sharpe_like": sharpe_like,
        "max_drawdown": max_drawdown,
    }


def build_portfolio_returns(panel: pd.DataFrame, apply_costs: bool):
    all_dates = sorted(panel["DataDate"].unique())
    rebalance_dates = set(all_dates[::REBALANCE_FREQUENCY_DAYS])

    return_by_date_ticker = panel.set_index(["DataDate", "ticker"])["total_return"].to_dict()

    portfolio_daily_returns = []
    benchmark_daily_returns = []
    prev_selected = set()

    for date in all_dates:
        cost_drag = 0.0
        if date in rebalance_dates:
            day_data = panel[panel["DataDate"] == date].dropna(subset=["demeaned_discount"])
            if len(day_data) >= 10:
                lower = day_data["demeaned_discount"].quantile(LOWER_PERCENTILE)
                upper = day_data["demeaned_discount"].quantile(UPPER_PERCENTILE)
                selected = set(day_data[
                    (day_data["demeaned_discount"] >= lower) & (day_data["demeaned_discount"] <= upper)
                ]["ticker"])

                if apply_costs and selected != prev_selected:
                    turnover = len(selected.symmetric_difference(prev_selected))
                    cost_drag = turnover * ROUND_TRIP_COST / max(len(selected), 1)
                prev_selected = selected

        selected_returns = [
            return_by_date_ticker.get((date, t), np.nan) for t in prev_selected
        ]
        selected_returns = [r for r in selected_returns if not pd.isna(r)]
        port_ret = np.mean(selected_returns) if selected_returns else 0.0
        if date in rebalance_dates:
            port_ret -= cost_drag
        portfolio_daily_returns.append(port_ret)

        all_returns_today = panel[panel["DataDate"] == date]["total_return"].dropna()
        benchmark_daily_returns.append(all_returns_today.mean() if len(all_returns_today) > 0 else 0.0)

    return (pd.Series(portfolio_daily_returns, index=all_dates),
            pd.Series(benchmark_daily_returns, index=all_dates))


def main():
    if not PANEL_PATH.exists():
        print(f"{PANEL_PATH} not found.")
        return

    panel = pd.read_csv(PANEL_PATH, parse_dates=["DataDate"])
    panel = build_two_way_demeaned(panel)
    print(f"{len(panel)} rows, {panel['ticker'].nunique()} funds loaded.\n")

    print("Building portfolio returns ...")
    port_returns, bench_returns = build_portfolio_returns(panel, apply_costs=False)
    port_returns_costed, _ = build_portfolio_returns(panel, apply_costs=True)

    # No valid signal during the first 126 days, so both start after that
    first_valid_idx = (port_returns != 0.0).idxmax() if (port_returns != 0.0).any() else port_returns.index[0]
    comparison_start = port_returns.index[MIN_ROLLING_PERIODS]
    print(f"Comparison starts on {pd.Timestamp(comparison_start).date()} "
          f"(after the start-up of {MIN_ROLLING_PERIODS} trading days).\n")

    port_returns = port_returns[port_returns.index >= comparison_start]
    port_returns_costed = port_returns_costed[port_returns_costed.index >= comparison_start]
    bench_returns = bench_returns[bench_returns.index >= comparison_start]

    stats_port = compute_stats(port_returns)
    stats_port_costed = compute_stats(port_returns_costed)
    stats_bench = compute_stats(bench_returns)

    print("\n" + "=" * 100)
    print("SWEET SPOT PORTFOLIO (40-80%) vs. ALL FUNDS, EQUAL WEIGHT")
    print("=" * 100)
    full_df = pd.DataFrame([
        {"portfolio": "Sweet spot (before costs)", **stats_port},
        {"portfolio": "Sweet spot (after estimated costs)", **stats_port_costed},
        {"portfolio": "Benchmark (all funds, equal weight)", **stats_bench},
    ])
    print(full_df.to_string(index=False))

    print("\n" + "=" * 100)
    print("BOTH HALVES")
    print("=" * 100)
    midpoint = port_returns.index[len(port_returns) // 2]
    print(f"Split date: {pd.Timestamp(midpoint).date()}\n")

    half_rows = []
    for name, p_series, b_series in [
        ("OLDER half", port_returns_costed[port_returns_costed.index < midpoint],
         bench_returns[bench_returns.index < midpoint]),
        ("NEWER half", port_returns_costed[port_returns_costed.index >= midpoint],
         bench_returns[bench_returns.index >= midpoint]),
    ]:
        s_port = compute_stats(p_series)
        s_bench = compute_stats(b_series)
        print(f"--- {name} ---")
        print(f"  Sweet spot (after costs): CAGR={s_port.get('cagr', float('nan')):+.2%}  "
              f"Sharpe={s_port.get('sharpe_like', float('nan')):.3f}  "
              f"MaxDD={s_port.get('max_drawdown', float('nan')):.2%}")
        print(f"  Benchmark:               CAGR={s_bench.get('cagr', float('nan')):+.2%}  "
              f"Sharpe={s_bench.get('sharpe_like', float('nan')):.3f}  "
              f"MaxDD={s_bench.get('max_drawdown', float('nan')):.2%}\n")
        half_rows.append({"half": name, "type": "sweet_spot_costed", **s_port})
        half_rows.append({"half": name, "type": "benchmark", **s_bench})

    all_rows = full_df.to_dict("records") + half_rows
    pd.DataFrame(all_rows).to_csv("cef_portfolio_stats.csv", index=False)
    print(f"Details: cef_portfolio_stats.csv")


if __name__ == "__main__":
    main()
