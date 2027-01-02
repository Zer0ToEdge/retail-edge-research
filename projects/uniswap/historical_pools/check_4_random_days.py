#!/usr/bin/env python3
"""
check_4_random_days.py

Additional test, fixed in RULES.md (2027-01-02) before it was run: on 60 new
random days, the 0.30% fee plus the money left in the pool must match the
formula within 2% on at least 57 days.

OUTPUT: results/check_D.csv, results/check_D_report.txt
"""

import random

import numpy as np
import pandas as pd

from chain import FEE_SWITCH_BLOCK, SWAP, SYNC, logs
from check_2_compare import OUT, growth, load

SEED, LIMIT, NEEDED = 20270102, 0.02, 57
FOCUS = ["AAVE/WETH", "COMP/WETH", "WETH/CRV"]
# WBTC/USDC days counted by hand before this test
EXTRA = {("WBTC/USDC", d) for d in ("2024-03-11", "2024-04-02", "2023-08-17")}


def split(address, s, first, last):
    """Fee and money left in the pool from all swaps between two blocks."""
    ev = logs(address, [SYNC, SWAP], first, last)
    ev.sort(key=lambda e: (int(e["blockNumber"], 16), int(e["logIndex"], 16)))
    r, before, fee, left, n = [s.r0, s.r1], None, 0.0, 0.0, 0
    for e in ev:
        d = e["data"][2:]
        v = [int(d[i:i + 64], 16) for i in range(0, len(d), 64)]
        if e["topics"][0] == SYNC:
            before, r = r, v[:2]
        else:
            total = 0.5 * (np.log(r[0] / before[0]) + np.log(r[1] / before[1]))
            part = -0.5 * (np.log1p(-0.003 * v[0] / r[0]) + np.log1p(-0.003 * v[1] / r[1]))
            fee, left, n = fee + part, left + total - part, n + 1
    return fee, left, n


def main():
    p, st = load()
    used = set(EXTRA)
    for f in ("check_A.csv", "check_C.csv"):
        used |= set(zip(*[pd.read_csv(OUT / f)[c].astype(str) for c in ("pair", "day")]))
    rng, rows, lines = random.Random(SEED), [], []
    others = [x for x in p.index if x not in FOCUS]
    need = {x: 15 for x in FOCUS} | {x: 1 for x in others}
    need[rng.choice(others)] += 1
    for pair, k in need.items():
        g = growth(pair, st).loc[p.start[pair]:p.end[pair]]
        days = [d for d in g.index[g.next_block < FEE_SWITCH_BLOCK] if (pair, str(d.date())) not in used]
        rng.shuffle(days)
        empty = 0
        for d in days:
            if k == 0:
                break
            s = st[(st.pair == pair) & (st.day == d)].iloc[0]
            fee, left, n = split(p.address[pair], s, int(g.block[d]) + 1, int(g.next_block[d]))
            if n == 0:
                empty += 1
                continue
            k -= 1
            f = g.gross[d]
            rows.append(dict(pair=pair, day=str(d.date()), swaps=n, formula=f, fee=fee, left_in_pool=left,
                             difference=(fee + left) / f - 1 if f else np.nan))
            print(rows[-1], flush=True)
        if empty:
            lines.append(f"{pair}: {empty} days without swaps replaced")
    t = pd.DataFrame(rows)
    t["match"] = t.difference.abs() <= LIMIT
    t.to_csv(OUT / "check_D.csv", index=False)
    lines += [f"Days: {len(t)}, matching within {LIMIT:.0%}: {t.match.sum()}, needed: {NEEDED} -> "
              f"{'PASSED' if t.match.sum() >= NEEDED and len(t) == 60 else 'NOT PASSED'}",
              f"Largest difference: {t.difference.abs().max():.4%}",
              f"Days on which money left in the pool is more than 2% of the formula: {(t.left_in_pool > 0.02 * t.formula).sum()}",
              f"Money left in the pool, share of all fees on these days: {t.left_in_pool.sum() / t.formula.sum():.2%}"]
    print("\n" + "\n".join(lines))
    (OUT / "check_D_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
