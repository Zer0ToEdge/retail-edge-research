#!/usr/bin/env python3
"""
block2to5_cross_section.py -- Cross-section, blocks 2-5.

Reads ONLY the fixed list data/included.csv from block 1 (nothing added,
nothing removed). Rules were fixed beforehand (2026-11-11).

Block 2  Data: P(t) = price_T0/price_T1 (numeraire USDT), apyBase v2 and v3,
         UTC calendar day, gaps filled with the previous value, count per series.
Block 3  F1: median of the daily quotient v3/v2 per pair and tier.
Block 4  F2: full range (v2 rate, apyBase/365 daily) vs. holding 50/50.
Block 5  F3: price path vs. IL.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import block1_pool_selection as b1  # noqa: E402  (only loading/price functions)

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)


def il(r):
    return 2 * np.sqrt(r) / (1 + r) - 1


def max_dd(eq: pd.Series) -> float:
    return float((eq / eq.cummax() - 1).min())


def price_usdt(sym):
    p, src = b1.token_price(sym)
    if isinstance(p, str):
        return None, src  # numeraire
    lo, hi = b1.contiguous_coverage(p)
    return p.loc[lo:hi], src


def main():
    lines = []

    def say(s=""):
        print(s)
        lines.append(str(s))

    # Reference check of the IL formula
    ref = il(2.0)
    say(f"IL formula: IL(r=2) = {ref:.4%} (expected -5.72%)")
    assert abs(ref + 0.0572) < 5e-5, "IL formula wrong"

    inc = pd.read_csv(b1.DATA / "included.csv")
    say(f"Fixed list: {inc.pair.nunique()} pairs, {len(inc)} v3 tiers (from block 1)\n")

    # ============================================================ BLOCK 2+3 ==
    q_rows, fill_rows = [], []
    for _, r in inc.iterrows():
        h2 = b1.pool_history(r.v2_pool_id)
        h3 = b1.pool_history(r.v3_pool_id)
        a = pd.concat([h3["apyBase"].rename("v3"), h2["apyBase"].rename("v2")], axis=1).dropna()
        n_all = len(a)
        n_v2zero = int((a.v2 <= 0).sum())
        a = a[a.v2 > 0]
        q = a.v3 / a.v2
        span = pd.date_range(a.index.min(), a.index.max(), freq="D")
        q_rows.append({
            "pair": r.pair, "v3_tier": r.v3_tier, "common_days": n_all,
            "days_v2_zero": n_v2zero,
            "gaps_v3": int(len(span) - h3["apyBase"].dropna().loc[span[0]:span[-1]].shape[0]),
            "gaps_v2": int(len(span) - h2["apyBase"].dropna().loc[span[0]:span[-1]].shape[0]),
            "q25": q.quantile(.25), "median": q.median(), "q75": q.quantile(.75),
            "median_v3_apy": a.v3.median(), "median_v2_apy": a.v2.median(),
        })
    qd = pd.DataFrame(q_rows)
    qd.to_csv(OUT / "F1_ratios.csv", index=False)

    # ============================================================ BLOCK 2+4+5 =
    pairs = inc.drop_duplicates("pair")[["pair", "token0", "token1", "v2_pool_id"]]
    f2_rows, path_rows = [], []
    for _, r in pairs.iterrows():
        h2 = b1.pool_history(r.v2_pool_id)
        p0, s0 = price_usdt(r.token0)
        p1, s1 = price_usdt(r.token1)
        fee_obs = h2["apyBase"].dropna()
        lo = max([fee_obs.index.min()] + [p.index.min() for p in (p0, p1) if p is not None])
        hi = min([fee_obs.index.max()] + [p.index.max() for p in (p0, p1) if p is not None])
        days = pd.date_range(lo, hi, freq="D")

        def fill(s):
            x = s.reindex(days)
            return x.ffill(), int(x.isna().sum())

        fee_apy, n_fill_fee = fill(fee_obs)
        tvl2, _ = fill(h2["tvlUsd"].dropna())
        if p0 is not None:
            px0, n_fill0 = fill(p0)
        else:
            px0, n_fill0 = pd.Series(1.0, index=days), 0
        if p1 is not None:
            px1, n_fill1 = fill(p1)
        else:
            px1, n_fill1 = pd.Series(1.0, index=days), 0
        fill_rows.append({"pair": r.pair, "window_start": lo.date(), "window_end": hi.date(),
                          "days": len(days), "filled_v2_apyBase": n_fill_fee,
                          f"filled_price_T0": n_fill0, f"filled_price_T1": n_fill1,
                          "price_T0": s0, "price_T1": s1})

        P = px0 / px1
        rr = P / P.iloc[0]
        u1 = px1 / px1.iloc[0]                      # USDT performance of T1
        hold = (0.5 * rr + 0.5) * u1                # = 0.5*px0/px0[0] + 0.5*px1/px1[0]
        lp_nofee = np.sqrt(rr) * u1                 # = hold * (1 + IL)
        fee_d = fee_apy / 100 / 365
        lp_ret = lp_nofee.pct_change().fillna(0) + fee_d
        lp_ret.iloc[0] = 0.0
        lp = (1 + lp_ret).cumprod()
        n_years = (len(days) - 1) / 365.25
        il_end = float(il(rr.iloc[-1]))
        fees_cum = float((1 + fee_d.iloc[1:]).prod() - 1)
        f2_rows.append({
            "pair": r.pair, "days": len(days), "years": round(n_years, 2),
            "return_lp": lp.iloc[-1] - 1, "return_hold": hold.iloc[-1] - 1,
            "excess": lp.iloc[-1] - hold.iloc[-1],
            "cagr_lp": lp.iloc[-1] ** (1 / n_years) - 1,
            "cagr_hold": hold.iloc[-1] ** (1 / n_years) - 1,
            "maxdd_lp": max_dd(lp), "maxdd_hold": max_dd(hold),
            "il_cumulative": il_end, "fees_cumulative": fees_cum,
            "median_v2_apy": fee_obs.loc[lo:hi].median(),
            "tvl_v2_start_musd": tvl2.iloc[0] / 1e6, "tvl_v2_end_musd": tvl2.iloc[-1] / 1e6,
            "tvl_v2_min_musd": tvl2.min() / 1e6,
        })
        path_rows.append({
            "pair": r.pair, "P_start": P.iloc[0], "P_end": P.iloc[-1],
            "P_max": P.max(), "P_min": P.min(),
            "abs_ln_end_start": abs(np.log(P.iloc[-1] / P.iloc[0])),
            "il_cumulative": il_end, "fees_cumulative": fees_cum,
            "il_exceeds_fees": abs(il_end) > fees_cum,
        })
        pd.DataFrame({"P": P, "lp": lp, "hold": hold, "v2_apyBase": fee_apy, "tvl_v2": tvl2}) \
            .to_csv(OUT / f"path_{r.pair.replace('/', '_')}.csv")

    f2 = pd.DataFrame(f2_rows)
    pth = pd.DataFrame(path_rows)
    fills = pd.DataFrame(fill_rows)
    f2.to_csv(OUT / "F2_full_range_vs_hold.csv", index=False)
    pth.to_csv(OUT / "F3_price_path_il.csv", index=False)
    fills.to_csv(OUT / "B2_windows_and_fills.csv", index=False)

    pct = lambda x: f"{x:+.1%}"  # noqa: E731

    # ----------------------------------------------------------- report --
    say("=" * 100); say("BLOCK 2: WINDOWS AND FILLED DAYS PER SERIES"); say("=" * 100)
    say(fills.to_string(index=False))
    say("\nv3 series (gaps within the common window, not filled for F1 -- "
        "F1 only uses days with both values):")
    say(qd[["pair", "v3_tier", "gaps_v3", "gaps_v2", "days_v2_zero"]].to_string(index=False))

    say("\n" + "=" * 100); say("BLOCK 3: F1 -- IS THE CORRECTION FACTOR STABLE?"); say("=" * 100)
    t = qd[["pair", "v3_tier", "median", "q25", "q75", "common_days",
            "median_v3_apy", "median_v2_apy"]].sort_values(["v3_tier", "median"])
    say(t.round(2).to_string(index=False))
    mx, mn = qd.loc[qd["median"].idxmax()], qd.loc[qd["median"].idxmin()]
    spread = mx["median"] / mn["median"]
    say(f"\nSpread across all pair tiers: highest {mx['median']:.2f} ({mx.pair} {mx.v3_tier}) / "
        f"lowest {mn['median']:.2f} ({mn.pair} {mn.v3_tier}) = {spread:.1f}")
    g = qd.groupby("v3_tier")["median"].agg(["count", "min", "median", "max"])
    g["max/min"] = g["max"] / g["min"]
    say("\nGrouped by fee tier (pair medians):")
    say(g.round(2).to_string())
    def verdict1(x):
        return "STABLE (< 2)" if x < 2 else ("ROUGHLY USABLE (2-4)" if x <= 4 else "NOT TRANSFERABLE (> 4)")
    say(f"\nVERDICT F1 (all pair tiers): {spread:.1f} -> {verdict1(spread)}")
    for tier, row in g.iterrows():
        if row["count"] >= 2:
            say(f"  within tier {tier}: {row['max/min']:.1f} -> {verdict1(row['max/min'])}")
    say("\nTVL of the v2 pool ($M) in the F2 window:")
    say(f2[["pair", "tvl_v2_start_musd", "tvl_v2_end_musd", "tvl_v2_min_musd"]].round(2).to_string(index=False))

    say("\n" + "=" * 100); say("BLOCK 4: F2 -- DOES FULL RANGE (v2 RATE) BEAT HOLDING?"); say("=" * 100)
    v = f2.copy()
    for c in ["return_lp", "return_hold", "excess", "cagr_lp", "cagr_hold",
              "maxdd_lp", "maxdd_hold", "il_cumulative", "fees_cumulative"]:
        v[c] = v[c].map(pct)
    say(v[["pair", "years", "return_lp", "return_hold", "excess", "cagr_lp", "cagr_hold",
           "maxdd_lp", "maxdd_hold", "il_cumulative", "fees_cumulative"]].to_string(index=False))
    med = f2.excess.median(); npos = int((f2.excess > 0).sum()); n = len(f2)
    say(f"\nMedian excess: {med:+.1%}; positive for {npos} of {n} pairs")
    if med > 0 and npos > n / 2:
        v2txt = "DIRECTION CONFIRMED"
    elif med > 0:
        v2txt = "DEPENDS ON SINGLE PAIRS, no cross-sectional finding"
    else:
        v2txt = "ORIGINAL RESULT WAS PAIR-SPECIFIC"
    say(f"VERDICT F2: {v2txt}")
    say(f"Median CAGR LP {f2.cagr_lp.median():+.1%}, median CAGR hold {f2.cagr_hold.median():+.1%}")
    worse = f2[f2.maxdd_lp < f2.maxdd_hold]
    say(f"Max. drawdown LP WORSE than holding: {len(worse)} of {n} pairs "
        f"({', '.join(worse.pair)})")

    say("\n" + "=" * 100); say("BLOCK 5: F3 -- IL VS. PRICE PATH"); say("=" * 100)
    w = pth.copy()
    for c in ["il_cumulative", "fees_cumulative"]:
        w[c] = w[c].map(pct)
    say(w.to_string(index=False, float_format=lambda x: f"{x:.4g}"))
    pear = np.corrcoef(pth.abs_ln_end_start, pth.il_cumulative)[0, 1]
    spear = pth.abs_ln_end_start.rank().corr(pth.il_cumulative.rank())
    say(f"\nCorrelation |ln(P_end/P_start)| vs. cumulative IL: Pearson {pear:+.2f}, "
        f"Spearman {spear:+.2f}  (IL is negative: negative correlation = larger price move, more IL)")
    k = int(pth.il_exceeds_fees.sum())
    say(f"IL exceeds cumulative fees: {k} of {n} pairs")

    (OUT / "console_report.txt").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
