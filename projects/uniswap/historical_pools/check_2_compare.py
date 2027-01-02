#!/usr/bin/env python3
"""
check_2_compare.py

Tests the fee formula on the 17 known pairs, as fixed in RULES.md, section 7.

  A  against every single swap on 15 random days
  B  against the fees reported by DefiLlama
  C  the three days with the largest difference in B, for every pair, counted
     swap by swap (required by RULES.md when B is outside its limits)

Formula: fees of a day = growth of sqrt(r0 * r1) / (shares + uncollected
protocol shares). For this check the protocol fee is added back: once a pool
pays it, liquidity providers keep 5/6.

USAGE:  check_2_compare.py A
        check_2_compare.py B <folder with the DefiLlama histories>
        check_2_compare.py C <folder with the DefiLlama histories>
OUTPUT: results/check_A.csv, check_B.csv, check_C.csv, results/check_*_report.txt
"""

import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from chain import FEE_SWITCH_BLOCK, SWAP, SYNC, logs

HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / "raw_data", HERE / "results"
SAMPLE = ["USDC/WETH", "COMP/WETH", "SHIB/WETH"]
SEED, DAYS = 20270101, 5
LIMIT_A, LIMIT_MEDIAN, LIMIT_PAIR = 0.02, 0.05, 0.15
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)


def growth(pair, states):
    """Daily log growth per share, indexed by day. gross: protocol fee added back."""
    s = states[states.pair == pair].drop_duplicates("day").set_index("day").sort_index()
    root = np.sqrt(s.r0.astype(float)) * np.sqrt(s.r1.astype(float))
    kl = np.sqrt(s.klast.astype(float))
    pays = (s.block >= FEE_SWITCH_BLOCK) & (kl > 0)
    extra = np.where(pays & (root > kl), s.supply.astype(float) * (root - kl) / (5 * root + kl), 0.0)
    net = np.log(root / (s.supply.astype(float) + extra)).diff().shift(-1)
    return pd.DataFrame({"block": s.block, "next_block": s.block.shift(-1), "net": net,
                         "gross": np.where(pays, net * 6 / 5, net)}, index=s.index)


def swap_fees(address, first, last):
    """0.30% of everything paid in, as a share of the pool at that moment."""
    ev = logs(address, [SYNC, SWAP], first, last)
    ev.sort(key=lambda e: (int(e["blockNumber"], 16), int(e["logIndex"], 16)))
    fee, n, r0, r1 = 0.0, 0, None, None
    for e in ev:
        d = e["data"][2:]
        v = [int(d[i:i + 64], 16) for i in range(0, len(d), 64)]
        if e["topics"][0] == SYNC:
            r0, r1 = v[0], v[1]
        else:                                       # the Sync of a swap comes right before it
            fee += 0.003 * (v[0] / r0 + v[1] / r1) / 2
            n += 1
    return fee, n


def load():
    p = pd.read_csv(RAW / "known_pairs.csv").set_index("pair")
    big = {c: str for c in ["r0", "r1", "supply", "klast"]}
    st = pd.read_csv(RAW / "known_states.csv", parse_dates=["day"], dtype=big)
    for c in big:
        st[c] = st[c].map(int)
    off = (st.day.astype("int64") // 10**9 if str(st.day.dtype).endswith("[ns]")
           else (st.day - pd.Timestamp(0)).dt.total_seconds()) - st.timestamp
    say(f"States: {len(st)} rows, {st.day.nunique()} days. Seconds between block and midnight: "
        f"{off.min():.0f} to {off.max():.0f}")
    return p, st


LOG = []


def say(s=""):
    print(s, flush=True)
    LOG.append(str(s))


def check_a():
    p, st = load()
    rng, rows = random.Random(SEED), []
    for pair in SAMPLE:
        g = growth(pair, st).loc[p.start[pair]:p.end[pair]]
        ok = list(g.index[g.next_block < FEE_SWITCH_BLOCK])
        for d in sorted(rng.sample(ok, DAYS)):
            fee, n = swap_fees(p.address[pair], int(g.block[d]) + 1, int(g.next_block[d]))
            rows.append(dict(pair=pair, day=d.date(), swaps=n, fee_from_swaps=fee, fee_from_formula=g.gross[d],
                             difference=g.gross[d] / fee - 1 if fee else np.nan))
            say(f"{pair} {d.date()} {n} swaps: {fee:.6%} formula {g.gross[d]:.6%}")
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "check_A.csv", index=False)
    bad = t[~(t.difference.abs() <= LIMIT_A)]
    say(f"\nCHECK A: {len(t) - len(bad)} of {len(t)} days within {LIMIT_A:.0%}, largest difference "
        f"{t.difference.abs().max():.3%} -> {'PASSED' if bad.empty else 'NOT PASSED'}")


def daily(pair, p, st, folder):
    g = growth(pair, st).loc[p.start[pair]:p.end[pair]]
    h = pd.read_csv(Path(folder) / f"{p.v2_pool_id[pair]}.csv")
    h["day"] = pd.to_datetime(h.timestamp, format="ISO8601").dt.tz_localize(None).dt.normalize()
    f = np.log1p(h.drop_duplicates("day").set_index("day").apyBase.dropna() / 100 / 365)
    return g, f, pd.concat([g.gross.rename("chain"), f.rename("llama")], axis=1, sort=True).dropna()


def check_c(folder):
    p, st = load()
    rows = []
    for pair in p.index:
        g, _, j = daily(pair, p, st, folder)
        for d in (j.llama - j.chain).abs().nlargest(3).index:
            fee, n = swap_fees(p.address[pair], int(g.block[d]) + 1, int(g.next_block[d]))
            rows.append(dict(pair=pair, day=d.date(), swaps=n, fee_from_swaps=fee, fee_from_formula=np.expm1(j.chain[d]),
                             fee_llama=np.expm1(j.llama[d]), net_formula=np.expm1(g.net[d])))
            say(f"{pair:12s} {d.date()} {n:5d} swaps {fee:9.4%} formula {rows[-1]['fee_from_formula']:9.4%} "
                f"DefiLlama {rows[-1]['fee_llama']:9.4%}")
    t = pd.DataFrame(rows)
    t["difference"] = t.fee_from_formula / t.fee_from_swaps - 1
    t.to_csv(OUT / "check_C.csv", index=False)
    say(f"\nCHECK C: {(t.difference.abs() <= LIMIT_A).sum()} of {len(t)} days within {LIMIT_A:.0%} of the swaps")


def check_b(folder):
    p, st = load()
    rows = []
    for pair in p.index:
        g, f, j = daily(pair, p, st, folder)
        lag = {k: j.chain.rank().corr(f.shift(k).reindex(j.index).rank()) for k in (-1, 0, 1)}
        rows.append(dict(pair=pair, days=len(j), days_without_llama=int(g.gross.notna().sum() - len(j)),
                         fees_chain=np.expm1(j.chain.sum()), fees_llama=np.expm1(j.llama.sum()),
                         difference=j.chain.sum() / j.llama.sum() - 1,
                         corr_same_day=lag[0], corr_llama_next_day=lag[-1], corr_llama_day_before=lag[1],
                         days_negative=int((j.chain < -1e-9).sum())))
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "check_B.csv", index=False)
    say(t.round(4).to_string(index=False))
    med, bad = t.difference.abs().median(), t[t.difference.abs() > LIMIT_PAIR]
    say(f"\nCHECK B: median difference {med:.2%} (limit {LIMIT_MEDIAN:.0%}), pairs above {LIMIT_PAIR:.0%}: "
        f"{len(bad)} {bad.pair.tolist()} -> {'PASSED' if med <= LIMIT_MEDIAN and bad.empty else 'NOT PASSED'}")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    check_a() if sys.argv[1] == "A" else {"B": check_b, "C": check_c}[sys.argv[1]](sys.argv[2])
    (OUT / f"check_{sys.argv[1]}_report.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
