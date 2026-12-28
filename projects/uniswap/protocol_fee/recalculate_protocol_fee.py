#!/usr/bin/env python3
"""
recalculate_protocol_fee.py

Recalculates the Uniswap results with the v2 protocol fee.

WHY
---
On 2025-12-27, 20:33 UTC (Ethereum block 24106378) the v2 factory's feeTo
address was set. Since then liquidity providers keep 0.25% instead of 0.30%.
DefiLlama's apyBase used the full 0.30% until its fix of 2026-11-17. The data
used here was downloaded on 2026-11-11 and is therefore too high after the
switch.

METHOD
------
- apyBase of the v2 pool is multiplied by 5/6 from 2025-12-28 on. The values
  of 2025-12-27 stay unchanged: they cover 24 hours that lie mostly or fully
  before the switch.
- Everything else is the same as in uniswap_lp_backtest.py (ETH/USDC) and
  cross_section/block2to5_cross_section.py (17 pairs). Each part first
  reproduces the old result and stops if it differs.
- Typical fee: the daily fee is replaced by the median of the pool's daily
  apyBase (gaps filled), with the protocol fee applied afterwards.
- Share of the strongest 2% of days: measured on the log growth from fees,
  without the first day.
- Alternative start: pairs whose window starts on 2023-03-11, when USDC
  traded below $1, are also calculated from 2023-04-01.
- Annual returns use calendar days.

Needs the same raw data as the original scripts. Changes none of their files.

OUTPUT
------
  results/eth_usdc.csv, results/pairs.csv, results/alternative_start.csv,
  results/console_report.txt
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "cross_section"))
import block1_pool_selection as b1  # noqa: E402
import block2to5_cross_section as b2  # noqa: E402

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
SWITCH_DAY = pd.Timestamp("2025-12-28")
LP_SHARE = 5 / 6
DEPEG_START = pd.Timestamp("2023-03-11")
ALT_START = pd.Timestamp("2023-04-01")
V2_ID = "702fff16-4bfa-4c1f-8c02-e0ea0f5ecde6"
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)


def net(apy: pd.Series) -> pd.Series:
    return apy.where(apy.index < SWITCH_DAY, apy * LP_SHARE)


def per_year(total: float, start, end) -> float:
    return (1 + total) ** (365.25 / (end - start).days) - 1


# ------------------------------------------------------------- ETH/USDC --
def eth_usdc(say):
    pool = pd.read_csv(ROOT / "fee_check" / "pool_history_v2_on_v3_days.csv")
    pool["timestamp"] = pd.to_datetime(pool["timestamp"], format="ISO8601").dt.normalize().dt.tz_localize(None)
    pool = pool.drop_duplicates("timestamp").set_index("timestamp").sort_index()
    eth = pd.read_parquet(ROOT / "eth_data" / "ETHUSDT.parquet")
    if eth.index.name != "open_time" and "open_time" in eth.columns:
        eth = eth.set_index("open_time")
    eth.index = pd.to_datetime(eth.index, utc=True)
    px = eth["close"].resample("1D").last().dropna()
    px.index = px.index.tz_localize(None)
    c = pool[["apyBase", "tvlUsd"]].join(px.rename("p"), how="inner").dropna()
    r = c.p / c.p.iloc[0]
    hold = 0.5 * r + 0.5

    def lp(apy):
        ret = np.sqrt(r).pct_change().fillna(0) + apy / 100 / 365.25
        ret.iloc[0] = 0.0
        return (1 + ret).cumprod()

    start, end = c.index[0], c.index[-1]
    rows = []
    for name, eq in (("LP, 0.30% throughout (old)", lp(c.apyBase)),
                     ("LP, with protocol fee", lp(net(c.apyBase))),
                     ("Hold 50/50", hold)):
        total = eq.iloc[-1] - 1
        # drawdown measured from the second day on, as in the original script
        rows.append({"position": name, "start": start.date(), "end": end.date(),
                     "total_return": total, "return_per_year": per_year(total, start, end),
                     "max_drawdown": b2.max_dd(eq.iloc[1:])})
    t = pd.DataFrame(rows)
    old = pd.read_csv(ROOT / "fee_check" / "A4_run_v2" / "lp_backtest_stats.csv")
    assert abs(t.total_return[0] - old.total_return[0]) < 1e-9, "old ETH/USDC result not reproduced"
    assert abs(t.max_drawdown[0] - old.max_drawdown[0]) < 1e-9, "old drawdown not reproduced"
    t.to_csv(OUT / "eth_usdc.csv", index=False)
    say("ETH/USDC (old result reproduced)")
    say(t.round(4).to_string(index=False))
    days = (end - start).days + 1
    say(f"Days in the data: {len(c)} of {days} calendar days. On the missing {days - len(c)} days "
        "the price change is included, but no fee.")
    full = pd.date_range(start, end, freq="D")
    f = net(c.apyBase).reindex(full).ffill() / 100 / 365.25
    ret = np.sqrt(px.reindex(full).ffill() / c.p.iloc[0]).pct_change().fillna(0) + f
    ret.iloc[0] = 0.0
    say(f"With the previous day's fee on these days, the total return would be {(1 + ret).prod() - 1:+.4f}.")


# ------------------------------------------------------------- 17 pairs --
def top_share(apy):
    g = np.log1p(apy / 100 / 365).iloc[1:]
    return g.nlargest(int(len(g) * 0.02)).sum() / g.sum()


def load_pair(r):
    apy = b1.pool_history(r.v2_pool_id)["apyBase"].dropna()
    p0, _ = b2.price_usdt(r.token0)
    p1, _ = b2.price_usdt(r.token1)
    series = [s for s in (p0, p1) if s is not None]
    lo = max([apy.index.min()] + [s.index.min() for s in series])
    hi = min([apy.index.max()] + [s.index.max() for s in series])
    days = pd.date_range(lo, hi, freq="D")
    one = pd.Series(1.0, index=days)
    return (apy.reindex(days).ffill(),
            one if p0 is None else p0.reindex(days).ffill(),
            one if p1 is None else p1.reindex(days).ffill())


def evaluate(apy, px0, px1):
    rr = (px0 / px1) / (px0.iloc[0] / px1.iloc[0])
    u1 = px1 / px1.iloc[0]
    hold = (0.5 * rr + 0.5) * u1
    fee = apy / 100 / 365
    ret = (np.sqrt(rr) * u1).pct_change().fillna(0) + fee
    ret.iloc[0] = 0.0
    lp = (1 + ret).cumprod()
    a, b = apy.index[0], apy.index[-1]
    il_end = float(b2.il(rr.iloc[-1]))
    fees = float((1 + fee.iloc[1:]).prod() - 1)
    return {"return_lp": lp.iloc[-1] - 1, "return_hold": hold.iloc[-1] - 1,
            "excess": lp.iloc[-1] - hold.iloc[-1],
            "per_year_lp": per_year(lp.iloc[-1] - 1, a, b),
            "per_year_hold": per_year(hold.iloc[-1] - 1, a, b),
            "maxdd_lp": b2.max_dd(lp), "maxdd_hold": b2.max_dd(hold),
            "il": il_end, "fees": fees, "fees_needed": 1 / (1 + il_end) - 1}


def pairs(say):
    inc = pd.read_csv(b1.DATA / "included.csv").drop_duplicates("pair")
    old = pd.read_csv(ROOT / "cross_section" / "results" / "F2_full_range_vs_hold.csv").set_index("pair")
    spikes = pd.read_csv(ROOT / "cross_section" / "results" / "F2_fee_spike_diagnosis.csv").set_index("pair")
    rows, alt = [], []
    for _, r in inc.iterrows():
        apy, px0, px1 = load_pair(r)
        typical = pd.Series(apy.median(), index=apy.index)
        before, after = evaluate(apy, px0, px1), evaluate(net(apy), px0, px1)
        typ_old = evaluate(typical, px0, px1)["excess"]
        typ_new = evaluate(net(typical), px0, px1)["excess"]
        assert abs(before["excess"] - old.excess[r.pair]) < 1e-9, f"{r.pair}: old result not reproduced"
        assert abs(typ_old - spikes.excess_median_rate[r.pair]) < 1e-9, f"{r.pair}: typical fee not reproduced"
        assert abs(top_share(apy) - spikes.share_top2pct_days[r.pair]) < 1e-9, f"{r.pair}: top days not reproduced"
        rows.append({"pair": r.pair, "start": apy.index[0].date(), "end": apy.index[-1].date(),
                     **after, "excess_old": before["excess"],
                     "excess_typical_fee": typ_new, "excess_typical_fee_old": typ_old,
                     "share_top2pct_days": top_share(net(apy)), "share_top2pct_days_old": top_share(apy)})
        if apy.index[0] == DEPEG_START:
            for s in (DEPEG_START, ALT_START):
                n = evaluate(net(apy)[s:], px0[s:], px1[s:])
                t = evaluate(net(typical)[s:], px0[s:], px1[s:])
                alt.append({"pair": r.pair, "start": s.date(), "end": apy.index[-1].date(), **n,
                            "excess_typical_fee": t["excess"]})
    t, a = pd.DataFrame(rows), pd.DataFrame(alt)
    t.to_csv(OUT / "pairs.csv", index=False)
    a.to_csv(OUT / "alternative_start.csv", index=False)
    n = len(t)

    say("\n17 PAIRS, with protocol fee (old results reproduced for every pair)")
    say(t[["pair", "start", "end", "return_lp", "return_hold", "excess", "per_year_lp", "per_year_hold",
           "maxdd_lp", "maxdd_hold", "il", "fees", "fees_needed"]].round(4).to_string(index=False))
    say(f"\nMedian excess: old {t.excess_old.median():+.4f}, new {t.excess.median():+.4f}")
    say(f"Better than holding: old {(t.excess_old > 0).sum()} of {n}, new {(t.excess > 0).sum()} of {n}")
    short = t[t.fees < t.fees_needed]
    say(f"Fees did not offset the divergence loss: {len(short)} of {n} ({', '.join(short.pair)})")
    say(f"Typical fee, median excess: old {t.excess_typical_fee_old.median():+.4f}, "
        f"new {t.excess_typical_fee.median():+.4f}")
    say(f"Typical fee, better than holding: old {(t.excess_typical_fee_old > 0).sum()} of {n}, "
        f"new {(t.excess_typical_fee > 0).sum()} of {n}")
    top = t.loc[t.share_top2pct_days.idxmax()]
    say(f"Largest share of the strongest 2% of days in the fees: {top.pair}, "
        f"old {top.share_top2pct_days_old:.4f}, new {top.share_top2pct_days:.4f}")
    big = t[t.maxdd_lp < -0.65]
    say(f"Drawdown of more than 65%: {len(big)} of {n} pairs, "
        f"from {big.maxdd_lp.max():.3f} to {big.maxdd_lp.min():.3f}")

    say("\nALTERNATIVE START (pairs starting on 2023-03-11), with protocol fee")
    say(a[["pair", "start", "end", "return_lp", "return_hold", "excess", "per_year_lp", "per_year_hold",
           "maxdd_lp", "maxdd_hold", "excess_typical_fee"]].round(4).to_string(index=False))
    m = t.set_index("pair").excess.copy()
    late = a[a.start == ALT_START.date()].set_index("pair").excess
    m.update(late)
    say(f"All 17 pairs with the later start for these {len(late)}: median excess {m.median():+.4f}, "
        f"better than holding {(m > 0).sum()} of {n}")


def main():
    lines = []

    def say(s=""):
        print(s)
        lines.append(str(s))

    eth_usdc(say)
    pairs(say)
    (OUT / "console_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
