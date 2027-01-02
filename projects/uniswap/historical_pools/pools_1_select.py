#!/usr/bin/env python3
"""
pools_1_select.py

Selects the 100 largest Uniswap v2 pools at block 14464915, as fixed in
RULES.md, section 1. Uses contract addresses only.

OUTPUT: raw_data/all_pools.csv, raw_data/start_prices.csv, results/selected.csv
"""

import re
from pathlib import Path

import pandas as pd
import requests

from chain import FACTORY, RESERVES, WETH, multicall, parallel, word

HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / "raw_data", HERE / "results"
START_BLOCK, START_TIME, TOP = 14464915, 1648339200, 100


def bases():
    """ETH and the 18 dollar coins of RULES.md, in the order that decides if both sides qualify."""
    rows = re.findall(r"^\| ([^|]+) \| `(0x[0-9a-fA-F]{40})` \|", (HERE / "RULES.md").read_text(encoding="utf-8"), re.M)
    assert len(rows) == 18
    return [("WETH", WETH)] + [(n.strip(), a.lower()) for n, a in rows]


def batches(calls, size=500):
    parts = [(i, calls[i:i + size]) for i in range(0, len(calls), size)]
    return [x for p in parallel(lambda q: multicall(q[1], START_BLOCK, start=q[0] // size), parts, 8) for x in p]


def main():
    RAW.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    base = bases()
    f = RAW / "all_pools.csv"
    if not f.exists():
        n = int(multicall([(FACTORY, "0x574f2ba3")], START_BLOCK)[0], 16)
        print("pools at the start block:", n, flush=True)
        a = ["0x" + x[-40:] for x in batches([(FACTORY, "0x1e3dd18b" + word(i)) for i in range(n)])]
        r = batches([(p, d) for p in a for d in ("0x0dfe1681", "0xd21220a7", RESERVES)])
        d = pd.DataFrame({"pool": a, "token0": ["0x" + x[-40:] for x in r[0::3]], "token1": ["0x" + x[-40:] for x in r[1::3]],
                          "r0": [int(x[:64], 16) for x in r[2::3]], "r1": [int(x[64:128], 16) for x in r[2::3]]})
        d.to_csv(f, index=False)
    d = pd.read_csv(f, dtype=str)
    f = RAW / "start_prices.csv"
    if not f.exists():
        dec = multicall([(a, "0x313ce567") for _, a in base], START_BLOCK)
        j = requests.get(f"https://coins.llama.fi/prices/historical/{START_TIME}/"
                         + ",".join("ethereum:" + a for _, a in base) + "?searchWidth=12h", timeout=60).json()["coins"]
        pd.DataFrame([dict(name=n, address=a, decimals=int(x, 16), price=j.get("ethereum:" + a, {}).get("price"))
                      for (n, a), x in zip(base, dec)]).to_csv(f, index=False)
    b = pd.read_csv(f)
    print(b.to_string(index=False), flush=True)
    order = {a: i for i, a in enumerate(b.address)}
    unit = {a: p / 10 ** k for a, p, k in zip(b.address, b.price, b.decimals)}
    rows = []
    for x in d.itertuples():
        c = [(order[t], s) for s, t in ((0, x.token0), (1, x.token1)) if t in order]
        if c:
            s = min(c)[1]
            t, o = (x.token0, x.token1) if s == 0 else (x.token1, x.token0)
            rows.append(dict(pool=x.pool, base=t, token=o, base_side=s, tvl=2 * int(x.r0 if s == 0 else x.r1) * unit[t]))
    t = pd.DataFrame(rows)
    print("pools with an ETH or dollar side:", len(t), "| without a price:", t.tvl.isna().sum(), flush=True)
    t = t.sort_values("tvl", ascending=False).head(TOP).reset_index(drop=True)
    r = multicall([(a, "0x95d89b41") for a in t.token], START_BLOCK)

    def text(h):
        h = bytes.fromhex(h or "")
        h = h[64:64 + int.from_bytes(h[32:64], "big")] if len(h) >= 96 else h
        return re.sub(r"[^\x21-\x7e]", "", h.decode("utf-8", "ignore")) or "?"

    t.insert(0, "rank", t.index + 1)
    t.insert(2, "symbol", [text(h) for h in r])          # for display only
    t.insert(3, "base_name", t.base.map(dict(zip(b.address, b.name))))
    t.to_csv(OUT / "selected.csv", index=False)
    print("selected", len(t), flush=True)


if __name__ == "__main__":
    main()
