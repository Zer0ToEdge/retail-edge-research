#!/usr/bin/env python3
"""
recalculate_onchain_fees.py

Recalculates all Uniswap results with fees read from the blockchain.

WHY
---
The earlier versions used the daily fees reported by DefiLlama. They contain
single days that are far too high and many days that are missing or too low
(see ../historical_pools/RULES.md, entries of 2027-01-02).

METHOD
------
- Fees of a day: growth of sqrt(reserve 0 * reserve 1) per share, as defined in
  RULES.md. This includes money that traders leave in the pool. The v2
  protocol fee is deducted exactly as the pool contract does it.
- Prices (Binance), periods and the benchmark are the same as before. The script
  stops if the results for holding differ from ../protocol_fee/results/.
- Without the best day: the day with the highest fees of each pair counts as a
  day without fees.
- Typical fee: every day gets the median of the daily fees of the pair, with
  the protocol fee deducted once the pool pays it.

INPUT
-----
  ../historical_pools/raw_data/known_pairs.csv and known_states.csv
  ../cross_section/data/binance_1d/, ../eth_data/ETHUSDT.parquet
OUTPUT (results/)
  pairs.csv, eth_usdc.csv, alternative_start.csv, console_report.txt
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for d in ("cross_section", "historical_pools"):
    sys.path.insert(0, str(ROOT / d))
import block2to5_cross_section as b2  # noqa: E402
import check_2_compare as chain  # noqa: E402

OUT = HERE / "results"
OLD = ROOT / "protocol_fee" / "results"
ALT_START = pd.Timestamp("2023-04-01")
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)


def per_year(total, a, b):
    return (1 + total) ** (365.25 / (b - a).days) - 1


def evaluate(fee, px0, px1):
    """fee: log growth per day. The first day only sets the starting price."""
    r = (px0 / px1) / (px0.iloc[0] / px1.iloc[0])
    u = px1 / px1.iloc[0]
    hold = (0.5 * r + 0.5) * u
    f = fee.copy()
    f.iloc[0] = 0.0
    a, b = fee.index[0], fee.index[-1]

    def lp(x):
        return np.sqrt(r) * u * np.exp(x.cumsum())

    full, best = lp(f), f.idxmax()
    g = f.copy()
    g[best] = 0.0
    without = lp(g)
    il = float(b2.il(r.iloc[-1]))
    return {"return_lp": full.iloc[-1] - 1, "return_hold": hold.iloc[-1] - 1, "excess": full.iloc[-1] - hold.iloc[-1],
            "excess_without_best_day": without.iloc[-1] - hold.iloc[-1], "return_lp_without_best_day": without.iloc[-1] - 1,
            "best_day": best.date(), "fee_best_day": np.expm1(f[best]), "share_best_day": f[best] / f.sum(),
            "per_year_lp": per_year(full.iloc[-1] - 1, a, b), "per_year_hold": per_year(hold.iloc[-1] - 1, a, b),
            "maxdd_lp": b2.max_dd(full), "maxdd_hold": b2.max_dd(hold), "il": il,
            "fees": np.expm1(f.sum()), "fees_needed": 1 / (1 + il) - 1,
            "share_top2pct_days": f.iloc[1:].nlargest(int((len(f) - 1) * 0.02)).sum() / f.sum()}


def typical(g):
    """Median daily fee on every day, minus the protocol fee on days on which the pool pays it."""
    return g.gross.median() * (g.net / g.gross).where(g.gross > 0).ffill().bfill()


def main():
    OUT.mkdir(exist_ok=True)
    lines = []

    def say(s=""):
        print(s)
        lines.append(str(s))

    p, st = chain.load()
    old = pd.read_csv(OLD / "pairs.csv").set_index("pair")
    rows, alt = [], []
    for pair in p.index:
        t0, t1 = pair.split("/")
        days = pd.date_range(p.start[pair], p.end[pair], freq="D")
        px = []
        for t in (t0, t1):
            s, _ = b2.price_usdt(t)
            px.append(pd.Series(1.0, index=days) if s is None else s.reindex(days).ffill())
        g = chain.growth(pair, st).reindex(days)
        assert g.net.notna().all(), f"{pair}: days missing"
        e = evaluate(g.net, *px)
        assert abs(e["return_hold"] - old.return_hold[pair]) < 1e-9, f"{pair}: holding not reproduced"
        rows.append({"pair": pair, "start": days[0].date(), "end": days[-1].date(), **e,
                     "excess_typical_fee": evaluate(typical(g), *px)["excess"],
                     "excess_old": old.excess[pair], "fees_old": old.fees[pair],
                     "excess_typical_fee_old": old.excess_typical_fee[pair]})
        if str(days[0].date()) == "2023-03-11":
            x = evaluate(g.net[ALT_START:], *[q[ALT_START:] for q in px])
            alt.append({"pair": pair, "start": ALT_START.date(), "end": days[-1].date(), **x})
    t, a = pd.DataFrame(rows), pd.DataFrame(alt)
    t.to_csv(OUT / "pairs.csv", index=False)
    a.to_csv(OUT / "alternative_start.csv", index=False)

    # ETH/USDC from 2022-03-27, USDC counted as $1 as before
    eth = pd.read_parquet(ROOT / "eth_data" / "ETHUSDT.parquet")
    if eth.index.name != "open_time" and "open_time" in eth.columns:
        eth = eth.set_index("open_time")
    eth.index = pd.to_datetime(eth.index, utc=True)
    ep = eth["close"].resample("1D").last().dropna()
    ep.index = ep.index.tz_localize(None)
    days = pd.date_range("2022-03-27", "2026-07-31", freq="D")
    ep = ep.reindex(days).ffill()
    g = chain.growth("USDC/WETH", st).reindex(days)
    assert g.net.notna().all(), "ETH/USDC: days missing"
    one = pd.Series(1.0, index=days)
    e = evaluate(g.net, one, ep)
    oe = pd.read_csv(OLD / "eth_usdc.csv").set_index("position")
    assert abs(e["return_hold"] - oe.total_return["Hold 50/50"]) < 1e-9, "ETH/USDC: holding not reproduced"
    w = pd.DataFrame([
        {"position": "LP, old (DefiLlama)", **oe.loc["LP, with protocol fee", ["total_return", "return_per_year", "max_drawdown"]]},
        {"position": "LP, fees from the blockchain", "total_return": e["return_lp"], "return_per_year": e["per_year_lp"],
         "max_drawdown": e["maxdd_lp"]},
        {"position": "LP, without the best day", "total_return": e["return_lp_without_best_day"],
         "return_per_year": per_year(e["return_lp_without_best_day"], days[0], days[-1])},
        {"position": "LP, typical fee", "total_return": e["return_hold"] + evaluate(typical(g), one, ep)["excess"]},
        {"position": "Hold 50/50", "total_return": e["return_hold"], "return_per_year": e["per_year_hold"],
         "max_drawdown": e["maxdd_hold"]}])
    w.to_csv(OUT / "eth_usdc.csv", index=False)
    say("\nETH/USDC, 2022-03-27 to 2026-07-31")
    say(w.round(4).to_string(index=False))
    say(f"Best day {e['best_day']}: {e['fee_best_day']:.3%}")

    n = len(t)
    say("\n17 PAIRS")
    say(t[["pair", "start", "end", "return_lp", "return_hold", "excess", "excess_without_best_day", "excess_typical_fee",
           "per_year_lp", "per_year_hold", "maxdd_lp", "maxdd_hold"]].round(4).to_string(index=False))
    say(t[["pair", "fees_old", "fees", "fees_needed", "best_day", "fee_best_day", "share_best_day",
           "share_top2pct_days"]].round(4).to_string(index=False))
    say()
    for c, name in (("excess", "With all days"), ("excess_without_best_day", "Without the best day"),
                    ("excess_typical_fee", "Typical fee"), ("excess_old", "Old, DefiLlama"),
                    ("excess_typical_fee_old", "Old, DefiLlama, typical fee")):
        worse = t.pair[t[c] <= 0].tolist()
        say(f"{name}: median excess {t[c].median():+.4f}, better than holding {(t[c] > 0).sum()} of {n}, not: {', '.join(worse)}")
    short = t[t.fees < t.fees_needed]
    say(f"Fees did not offset the divergence loss: {len(short)} of {n} ({', '.join(short.pair)})")
    top = t.loc[t.share_top2pct_days.idxmax()]
    say(f"Largest share of the strongest 2% of days: {top.pair} {top.share_top2pct_days:.4f}")
    big = t[t.maxdd_lp < -0.65]
    say(f"Drawdown of more than 65%: {len(big)} of {n} pairs, from {big.maxdd_lp.max():.3f} to {big.maxdd_lp.min():.3f}")
    say("\nALTERNATIVE START")
    say(a[["pair", "start", "end", "return_lp", "return_hold", "excess", "excess_without_best_day", "per_year_lp"]]
        .round(4).to_string(index=False))
    (OUT / "console_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
