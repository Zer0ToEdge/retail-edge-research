#!/usr/bin/env python3
"""
check_3_explain.py

Follow-up to check C: on days on which the formula shows more than 0.30% of the
swaps, where does the rest come from? Every change of the reserves is assigned
to one of these:

  fee       0.30% of the amount paid in
  surplus   the trader took out less than the pool would have allowed
  other     everything outside swaps (unbalanced deposits, gifts)

OUTPUT: results/check_C_explained.csv
"""

import numpy as np
import pandas as pd

from chain import SWAP, SYNC, logs
from check_2_compare import LIMIT_A, OUT, growth, load


def main():
    p, st = load()
    c = pd.read_csv(OUT / "check_C.csv", parse_dates=["day"])
    rows = []
    for r in c[c.difference.abs() > LIMIT_A].itertuples():
        g = growth(r.pair, st)
        s = st[(st.pair == r.pair) & (st.day == r.day)].iloc[0]
        r0, r1 = s.r0, s.r1
        ev = logs(p.address[r.pair], [SYNC, SWAP], int(g.block[r.day]) + 1, int(g.next_block[r.day]))
        ev.sort(key=lambda e: (int(e["blockNumber"], 16), int(e["logIndex"], 16)))
        fee = surplus = 0.0
        biggest, before = (0.0, ""), None
        for e in ev:
            d = e["data"][2:]
            v = [int(d[i:i + 64], 16) for i in range(0, len(d), 64)]
            if e["topics"][0] == SYNC:
                before, (r0, r1) = (r0, r1), v[:2]
            else:
                # exact growth of sqrt(k) in this swap, and the part that is the 0.30% fee
                total = 0.5 * (np.log(r0 / before[0]) + np.log(r1 / before[1]))
                part = -0.5 * (np.log1p(-0.003 * v[0] / r0) + np.log1p(-0.003 * v[1] / r1))
                fee += part
                surplus += total - part
                biggest = max(biggest, (total - part, e["transactionHash"]))
        formula = g.gross[r.day]
        rows.append(dict(pair=r.pair, day=r.day.date(), formula=formula, fee=fee, surplus=surplus,
                         other=formula - fee - surplus, largest_single_surplus=biggest[0], transaction=biggest[1]))
        print({k: (round(v, 6) if isinstance(v, float) else v) for k, v in rows[-1].items()}, flush=True)
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "check_C_explained.csv", index=False)
    gap = (t.other / t.formula).abs()
    print(f"\n{(gap <= LIMIT_A).sum()} of {len(t)} days: fee and surplus of the swaps explain the formula within {LIMIT_A:.0%}")


if __name__ == "__main__":
    main()
