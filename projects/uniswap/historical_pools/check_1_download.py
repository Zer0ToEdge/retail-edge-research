#!/usr/bin/env python3
"""
check_1_download.py

Daily reserves, shares and kLast of the 17 known pairs, at the last block
before 00:00 UTC. Can be interrupted and continued.

INPUT:  ../cross_section/data/included.csv, ../protocol_fee/results/pairs.csv
OUTPUT: raw_data/known_pairs.csv, raw_data/blocks.csv, raw_data/known_states.csv
"""

import sys
from pathlib import Path

import pandas as pd
import requests

from chain import FACTORY, KLAST, RESERVES, SUPPLY, TIMESTAMP, blocks_before, multicall, parallel, word

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw_data"


def pairs():
    path = RAW / "known_pairs.csv"
    if path.exists():
        return pd.read_csv(path)
    inc = pd.read_csv(HERE.parent / "cross_section" / "data" / "included.csv").drop_duplicates("pair")
    win = pd.read_csv(HERE.parent / "protocol_fee" / "results" / "pairs.csv").set_index("pair")
    pools = {p["pool"]: p for p in requests.get("https://yields.llama.fi/pools", timeout=90).json()["data"]}
    toks = [pools[i]["underlyingTokens"] for i in inc.v2_pool_id]
    a = multicall([(FACTORY, "0xe6a43905" + word(int(x, 16)) + word(int(y, 16))) for x, y in toks], 24000000)
    a = ["0x" + v[-40:] for v in a]
    first = ["0x" + v[-40:] for v in multicall([(v, "0x0dfe1681") for v in a], 24000000)]
    rows = []
    for r, t, v, t0 in zip(inc.itertuples(), toks, a, first):
        rows.append(dict(pair=r.pair, v2_pool_id=r.v2_pool_id, address=v, token0=t0,
                         token1=[y.lower() for y in t if y.lower() != t0][0],
                         start=win.start[r.pair], end=win.end[r.pair]))
    d = pd.DataFrame(rows)
    d.to_csv(path, index=False)
    return d


def main():
    RAW.mkdir(exist_ok=True)
    p = pairs()
    print(p.drop(columns="v2_pool_id").to_string(index=False), flush=True)
    # day d = state at d 00:00 UTC; the end needs one more midnight
    days = pd.date_range(p.start.min(), pd.Timestamp(p.end.max()) + pd.Timedelta(days=1), freq="D")
    bpath = RAW / "blocks.csv"
    if not bpath.exists():
        b = blocks_before([int(d.timestamp()) for d in days])
        pd.DataFrame({"day": days, "block": b}).to_csv(bpath, index=False)
    blocks = pd.read_csv(bpath, parse_dates=["day"])
    print("blocks", len(blocks), flush=True)
    out = RAW / "known_states.csv"
    done = set(pd.read_csv(out).block) if out.exists() else set()
    todo = [(d, b) for d, b in zip(blocks.day, blocks.block) if b not in done]
    calls = [TIMESTAMP] + [(a, s) for a in p.address for s in (RESERVES, SUPPLY, KLAST)]

    def one(x):
        d, b = x
        r = multicall(calls, b, start=b)
        ts = int(r[0], 16)
        rows = []
        for i, (name, a) in enumerate(zip(p.pair, p.address)):
            res, s, k = r[1 + 3 * i:4 + 3 * i]
            if res:
                rows.append(dict(day=d.date(), block=b, timestamp=ts, pair=name, r0=int(res[:64], 16),
                                 r1=int(res[64:128], 16), supply=int(s, 16), klast=int(k, 16)))
        return rows

    for i in range(0, len(todo), 120):
        rows = [y for x in parallel(one, todo[i:i + 120], 8) for y in x]
        pd.DataFrame(rows).to_csv(out, mode="a", header=not out.exists(), index=False)
        print(f"{i + len(todo[i:i + 120])}/{len(todo)}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
