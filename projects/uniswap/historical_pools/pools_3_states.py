#!/usr/bin/env python3
"""
pools_3_states.py

Daily reserves, shares, kLast and token supply of the selected pools, and daily
prices of ETH and the dollar coins. Can be interrupted and continued.

OUTPUT: raw_data/pool_states.csv, raw_data/base_prices.csv
"""

from pathlib import Path

import pandas as pd
import requests

from chain import KLAST, RESERVES, SUPPLY, multicall, parallel, time

HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / "raw_data", HERE / "results"
DAYS = pd.date_range("2022-03-27", "2026-08-01", freq="D")       # the last one is 2026-07-31, 24:00


def prices(addresses):
    """Closest price to 00:00 UTC within 12 hours."""
    rows = []
    for i in range(0, len(DAYS), 100):
        part = DAYS[i:i + 100]
        for a in addresses:
            for k in range(10):
                try:
                    r = requests.get(f"https://coins.llama.fi/chart/ethereum:{a}", timeout=60, params=dict(
                        start=int(part[0].timestamp()), span=len(part), period="1d", searchWidth="12h"))
                    c = r.json()["coins"].get(f"ethereum:{a}", {"prices": []})["prices"]
                    break
                except Exception:
                    time.sleep(5 + 5 * k)
            else:
                raise RuntimeError("prices failed")
            rows += [dict(address=a, timestamp=x["timestamp"], price=x["price"]) for x in c]
            time.sleep(0.4)
    return pd.DataFrame(rows)


def main():
    p = pd.read_csv(OUT / "selected.csv")
    f = RAW / "base_prices.csv"
    if not f.exists():
        prices(sorted(set(p.base))).to_csv(f, index=False)
        print("prices done", flush=True)
    b = pd.read_csv(RAW / "blocks.csv", parse_dates=["day"]).set_index("day").block.reindex(DAYS)
    assert b.notna().all() and b.iloc[0] == 14464915 and b.iloc[-1] == 25656292
    out = RAW / "pool_states.csv"
    done = set(pd.read_csv(out, usecols=["block"]).block) if out.exists() else set()
    todo = [(d, int(x)) for d, x in b.items() if x not in done]
    calls = [c for a, t in zip(p.pool, p.token) for c in ((a, RESERVES), (a, SUPPLY), (a, KLAST), (t, SUPPLY))]

    def one(x):
        d, n = x
        r = multicall(calls, n, start=n)
        v = lambda h: int(h[:64], 16) if h else ""
        return [dict(day=d.date(), block=n, pool=a, r0=int(r[4 * i][:64], 16), r1=int(r[4 * i][64:128], 16),
                     supply=v(r[4 * i + 1]), klast=v(r[4 * i + 2]), token_supply=v(r[4 * i + 3])) for i, a in enumerate(p.pool)]

    for i in range(0, len(todo), 64):
        rows = [y for x in parallel(one, todo[i:i + 64], 6) for y in x]
        pd.DataFrame(rows).to_csv(out, mode="a", header=not out.exists(), index=False)
        print(f"{i + len(todo[i:i + 64])}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
