#!/usr/bin/env python3
"""
lp_fee_rate_check.py

Checks the fee side of the first result. Imports the existing scripts and
does not change them or their result CSVs. All output goes to fee_check/.

PART A  v2 cross-check: apyBase of the Uniswap v2 pool USDC/WETH (Ethereum,
        all liquidity full-range) against the v3 0.05% rate used before;
        uniswap_lp_backtest.main() unchanged, with the v2 rate.
PART B  Bracketing the efficiency factor: grid of eleven range widths with
        rebalancing (0.5% gas) at the lower bound (E=1, original function)
        and the upper bound (fee * E(P, Pa, Pb), updated daily).
PART C  The +-100% anomaly: path, composition, value over time.
"""

import contextlib
import io
import os
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import uniswap_lp_backtest as bt
import uniswap_lp_concentrated_backtest as cb

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "fee_check"
OUT.mkdir(exist_ok=True)

V3_ID = "665dc8bc-c79d-4800-97f7-304bf368e547"
V2_ID = "702fff16-4bfa-4c1f-8c02-e0ea0f5ecde6"   # uniswap-v2, USDC-WETH, Ethereum
V3_PATH = ROOT / f"pool_history_{V3_ID}.csv"
V2_PATH = OUT / f"pool_history_{V2_ID}.csv"
ETH_PATH = ROOT / "eth_data" / "ETHUSDT.parquet"
WINDOW_START = pd.Timestamp("2022-03-27")


def load_pool(path: Path) -> pd.DataFrame:
    """Exactly the same preparation as in uniswap_lp_backtest.main()."""
    p = pd.read_csv(path)
    p["timestamp"] = pd.to_datetime(p["timestamp"], format="ISO8601").dt.normalize()
    p["timestamp"] = p["timestamp"].dt.tz_localize(None)
    return p.drop_duplicates(subset="timestamp").set_index("timestamp").sort_index()


def load_eth() -> pd.Series:
    eth = pd.read_parquet(ETH_PATH)
    if eth.index.name != "open_time" and "open_time" in eth.columns:
        eth = eth.set_index("open_time")
    eth.index = pd.to_datetime(eth.index, utc=True)
    s = eth["close"].resample("1D").last().dropna()
    s.index = s.index.tz_localize(None)
    return s


def run_backtest_main(pool_csv: Path, workdir: Path) -> str:
    """Runs uniswap_lp_backtest.main() unchanged; only the input path and
    working folder are redirected so that nothing is overwritten."""
    workdir.mkdir(exist_ok=True)
    bt.POOL_HISTORY_PATH = pool_csv
    bt.ETH_DATA_PATH = ETH_PATH
    buf = io.StringIO()
    cwd = os.getcwd()
    try:
        os.chdir(workdir)
        with contextlib.redirect_stdout(buf):
            bt.main()
    finally:
        os.chdir(cwd)
    return buf.getvalue()


# ---------------------------------------------------------------- Part B --
def efficiency(P, Pa, Pb):
    sp = np.sqrt(P)
    return 2 * sp / (2 * sp - P / np.sqrt(Pb) - np.sqrt(Pa))


def simulate_upper(prices, daily_fee_rate, width, gas_cost_pct):
    """Copy of cb.simulate_range_with_rebalancing. Only change:
    fee inside the range * E(P_curr, Pa, Pb)."""
    dates = prices.index
    P0 = prices.iloc[0]
    Pa, Pb = P0 * (1 - width), P0 * (1 + width)
    L = 1.0 / cb.position_value(P0, Pa, Pb, 1.0)
    daily_returns, n_rebalances, days_in, e_vals = [], 0, 0, []
    for i in range(1, len(prices)):
        P_prev, P_curr = prices.iloc[i - 1], prices.iloc[i]
        val_prev = cb.position_value(P_prev, Pa, Pb, L)
        val_curr = cb.position_value(P_curr, Pa, Pb, L)
        price_return = (val_curr / val_prev - 1) if val_prev > 0 else 0.0
        in_range_today = Pa <= P_curr <= Pb
        if in_range_today:
            e = efficiency(P_curr, Pa, Pb)
            e_vals.append(e)
            days_in += 1
            fee_today = daily_fee_rate.iloc[i] * e
        else:
            fee_today = 0.0
        day_return = price_return + fee_today
        if P_curr < Pa or P_curr > Pb:
            day_return -= gas_cost_pct
            n_rebalances += 1
            P0 = P_curr
            Pa, Pb = P0 * (1 - width), P0 * (1 + width)
            L = 1.0 / cb.position_value(P0, Pa, Pb, 1.0)
        daily_returns.append(day_return)
    return (pd.Series(daily_returns, index=dates[1:]), n_rebalances,
            days_in / (len(prices) - 1), float(np.median(e_vals)) if e_vals else np.nan)


def main():
    lines = []

    def say(s=""):
        print(s)
        lines.append(s)

    v3 = load_pool(V3_PATH)
    v2 = load_pool(V2_PATH)
    eth = load_eth()

    # ================================================================ A ==
    say("=" * 90)
    say("PART A: V2 CROSS-CHECK")
    say("=" * 90)
    say(f"v2 pool: {V2_ID} (uniswap-v2, USDC-WETH, Ethereum, 0.30%)")
    say(f"v3 pool: {V3_ID} (uniswap-v3, USDC-WETH, Ethereum, 0.05%)")

    end = v3.index.max()
    a = v3[["apyBase"]].rename(columns={"apyBase": "v3"}).join(
        v2[["apyBase"]].rename(columns={"apyBase": "v2"}), how="inner")
    a = a[(a.index >= WINDOW_START) & (a.index <= end)].dropna()
    a = a[(a.v2 > 0) & (a.v3 > 0)]
    a["ratio"] = a.v3 / a.v2
    say(f"Common window: {a.index.min().date()} to {a.index.max().date()}, "
        f"{len(a)} days with both values")

    desc = pd.DataFrame({
        "v3_0.05%": a.v3.describe(percentiles=[.25, .5, .75]),
        "v2_0.30%": a.v2.describe(percentiles=[.25, .5, .75]),
        "v3/v2": a.ratio.describe(percentiles=[.25, .5, .75]),
    }).loc[["mean", "25%", "50%", "75%", "min", "max"]]
    say("\napyBase in % p.a. (ratio: daily quotients):")
    say(desc.round(2).to_string())
    say(f"\nMedian of daily quotients v3/v2: {a.ratio.median():.2f}")
    say(f"Ratio of the means:              {a.v3.mean() / a.v2.mean():.2f}")

    q = a.resample("QE").median()
    q.index = q.index.to_period("Q").astype(str)
    say("\nQuarterly medians (stability of the ratio):")
    say(q.round(2).to_string())
    a.to_csv(OUT / "A_rates_v2_v3_daily.csv")
    q.to_csv(OUT / "A_rates_v2_v3_quarterly.csv")

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    r30 = a.rolling(30, min_periods=10).median()
    ax1.plot(a.index, a.v3, color="#1f77b4", alpha=.15, lw=.6)
    ax1.plot(a.index, a.v2, color="#d62728", alpha=.15, lw=.6)
    ax1.plot(r30.index, r30.v3, color="#1f77b4", lw=1.6, label="v3 0.05% (30-day median)")
    ax1.plot(r30.index, r30.v2, color="#d62728", lw=1.6, label="v2 0.30% (30-day median)")
    ax1.set_yscale("log"); ax1.set_ylabel("apyBase, % p.a. (log)"); ax1.legend()
    ax1.set_title("USDC/WETH Ethereum: fee rate v3 vs. v2 (DefiLlama apyBase)")
    ax2.plot(r30.index, r30.ratio, color="#444", lw=1.6)
    ax2.axhline(a.ratio.median(), color="#888", ls="--", lw=1,
                label=f"Overall median {a.ratio.median():.1f}")
    ax2.axhline(1.5, color="#2ca02c", ls=":", lw=1, label="Threshold 1.5")
    ax2.set_yscale("log"); ax2.set_ylabel("v3/v2 (30-day median, log)"); ax2.legend()
    fig.tight_layout(); fig.savefig(OUT / "A_rates_timeseries.png", dpi=130); plt.close(fig)

    # --- A.4: backtest unchanged, only with the v2 rate on exactly the v3 days
    v3_dates = v3.index
    v2_on_v3 = v2[["apyBase", "tvlUsd"]].reindex(v3_dates)
    n_ffill = int(v2_on_v3["apyBase"].isna().sum())
    v2_on_v3 = v2_on_v3.ffill()
    v2_csv = OUT / "pool_history_v2_on_v3_days.csv"
    v2_on_v3.rename_axis("timestamp").reset_index().to_csv(v2_csv, index=False)
    say(f"\nA.4: v2 rate aligned to exactly the days of the v3 file "
        f"({n_ffill} days without a v2 value filled with the previous value).")

    out_v3 = run_backtest_main(V3_PATH, OUT / "A4_run_v3_reference")
    out_v2 = run_backtest_main(v2_csv, OUT / "A4_run_v2")
    say("\n--- uniswap_lp_backtest.py with v3 rate (reference, must give +179.7%) ---")
    say(out_v3.strip())
    say("\n--- uniswap_lp_backtest.py with v2 rate ---")
    say(out_v2.strip())

    # ================================================================ B ==
    say("\n" + "=" * 90)
    say("PART B: BRACKETING THE EFFICIENCY FACTOR")
    say("=" * 90)
    e_test = efficiency(1.0, 0.5, 2.0)
    say(f"Formula check: E(P=1, Pa=1/2, Pb=2) = {e_test:.4f} (expected 3.414)")
    assert abs(e_test - 3.4142) < 1e-3, "Efficiency formula wrong -- aborting"
    say(f"Full-range limit: E(1, 1e-12, 1e12) = {efficiency(1.0, 1e-12, 1e12):.4f} (expected 1)")

    combined = v3[["apyBase"]].join(eth.rename("eth_price"), how="inner").dropna()
    prices = combined["eth_price"]
    fee = combined["apyBase"] / 100 / 365.25
    gas = cb.SWEET_SPOT_GAS_COST

    rows = []
    for w in cb.FINE_WIDTH_GRID:
        r_lo, n_lo = cb.simulate_range_with_rebalancing(prices, fee, w, gas)
        s_lo, _ = cb.compute_stats(r_lo)
        r_hi, n_hi, tin, e_med = simulate_upper(prices, fee, w, gas)
        s_hi, _ = cb.compute_stats(r_hi)
        assert n_lo == n_hi
        rows.append({
            "range": f"+-{w:.0%}",
            "return_lower": s_lo["total_return"],
            "return_upper": s_hi["total_return"],
            "cagr_lower": s_lo["cagr"], "cagr_upper": s_hi["cagr"],
            "maxdd_upper": s_hi["max_drawdown"],
            "time_in_range": tin,
            "n_rebalancings": n_lo,
            "E_median": e_med,
        })
    grid = pd.DataFrame(rows)
    grid.to_csv(OUT / "B_grid_lower_upper.csv", index=False)
    fmt = grid.copy()
    for c in ["return_lower", "return_upper", "cagr_lower", "cagr_upper",
              "maxdd_upper", "time_in_range"]:
        fmt[c] = fmt[c].map(lambda x: f"{x:+.1%}" if "time" not in c else f"{x:.1%}")
    fmt["E_median"] = fmt["E_median"].map(lambda x: f"{x:.2f}")
    say(f"Rebalancing when the range is left, {gas:.1%} gas per rebalancing, v3 rate:")
    say(fmt.to_string(index=False))
    say("Full-range reference: E = 1 in both cases -> +179.7% at both bounds.")

    # ================================================================ C ==
    say("\n" + "=" * 90)
    say("PART C: THE +-100% ANOMALY")
    say("=" * 90)
    P0 = prices.iloc[0]
    Pa, Pb = 0.0, 2 * P0
    L = 1.0 / cb.position_value(P0, Pa, Pb, 1.0)
    say(f"Start price {prices.index[0].date()}: ${P0:,.0f} -> range [Pa, Pb] = "
        f"$[{Pa:,.0f}, {Pb:,.0f}]  (1 - 100% = 0, so the lower bound is zero)")
    say(f"Price range in the window: min ${prices.min():,.0f} ({prices.idxmin().date()}), "
        f"max ${prices.max():,.0f} ({prices.idxmax().date()}), end ${prices.iloc[-1]:,.0f}")
    out_days = int(((prices < Pa) | (prices > Pb)).sum())
    say(f"Days outside the range: {out_days}")

    def eth_share(P):
        x = L * (1 / np.sqrt(P) - 1 / np.sqrt(Pb)) if P < Pb else 0.0  # ETH amount
        return x * P / cb.position_value(P, Pa, Pb, L)

    say(f"ETH share of position value: start {eth_share(P0):.1%}, "
        f"end {eth_share(prices.iloc[-1]):.1%}  (full range: always 50%)")

    r = prices / P0
    full_px = np.sqrt(r)                                     # full range without fees
    c100_px = prices.apply(lambda p: cb.position_value(p, Pa, Pb, L))
    hold = 0.5 * r + 0.5
    full_eq = (1 + full_px.pct_change().fillna(0) + fee).cumprod()
    c100_eq = (1 + c100_px.pct_change().fillna(0) + fee).cumprod()
    hold_eq_c = eth_share(P0) * r + (1 - eth_share(P0))      # holding with the same starting mix
    curve = pd.DataFrame({"eth_price": prices, "full_total": full_eq, "pm100_total": c100_eq,
                          "full_price_only": full_px, "pm100_price_only": c100_px,
                          "hold_50_50": hold, "hold_start_mix_pm100": hold_eq_c})
    curve.to_csv(OUT / "C_value_path_pm100_vs_full.csv")
    say(f"\nEnd, price only (without fees): full range {full_px.iloc[-1]-1:+.1%}, "
        f"+-100% {c100_px.iloc[-1]-1:+.1%}, hold 50/50 {hold.iloc[-1]-1:+.1%}, "
        f"hold {eth_share(P0):.0%}/{1-eth_share(P0):.0%} {hold_eq_c.iloc[-1]-1:+.1%}")
    say(f"End, total: full range {full_eq.iloc[-1]-1:+.1%}, +-100% {c100_eq.iloc[-1]-1:+.1%}")
    yr = curve.resample("YE").last()[["eth_price", "full_total", "pm100_total",
                                     "full_price_only", "pm100_price_only"]]
    yr.index = yr.index.year
    say("\nYear-end values (1.0 = start):")
    say(yr.round(3).to_string())
    ratio = c100_eq / full_eq
    say(f"\nRatio +-100% / full range: min {ratio.min():.3f} ({ratio.idxmin().date()}), "
        f"max {ratio.max():.3f} ({ratio.idxmax().date()}), end {ratio.iloc[-1]:.3f}")
    say(f"Days with ETH price above start price: {(r > 1).mean():.1%}")

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(curve.index, curve.full_total, label="Full range (total)")
    ax.plot(curve.index, curve.pm100_total, label="+-100% = [0, 2*P0] (total)")
    ax.plot(curve.index, curve.hold_50_50, label="Hold 50/50", ls="--")
    ax2 = ax.twinx(); ax2.plot(curve.index, curve.eth_price, color="#bbb", lw=.8)
    ax2.axhline(Pb, color="#bbb", ls=":"); ax2.set_ylabel("ETH price $ (grey), Pb dotted")
    ax.set_ylabel("Value (start = 1)"); ax.legend(loc="upper left")
    ax.set_title("+-100% vs. full range")
    fig.tight_layout(); fig.savefig(OUT / "C_value_path.png", dpi=130); plt.close(fig)

    (OUT / "console_output.txt").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
