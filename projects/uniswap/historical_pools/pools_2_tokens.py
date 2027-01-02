#!/usr/bin/env python3
"""
pools_2_tokens.py

Tests the tokens of the selected pools, as fixed in RULES.md, section 2. Uses
only the 30 days before the start block.

  rebase        the pool's token balance changed by more than 0.01% without a
                matching transfer. Measured over the 30 days (or since the pool
                was created), relative to the larger of the two balances.
                What arrives and leaves is checked against the pool's own events
                (Swap, Mint, Burn). With a transfer fee, less arrives than was
                sent. That is a fee, not a rebase.
  transfer fee  at the median of purchases or of sales, at least 0.1% of the
                tokens sent do not arrive. Up to 200 of the latest swaps.

OUTPUT: raw_data/token_transfers.csv, raw_data/swap_receipts.csv,
        results/token_tests.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd
import requests

from chain import BATCH_NODES, LOG_NODES, SWAP, blocks_before, multicall, parallel, rpc, time, word

HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / "raw_data", HERE / "results"
END, END_TIME = 14464915, 1648339200
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
MINT = "0x4c209b5fc8ad50758f13e2e1088ba56a560dff690a1c6fef26394f4c03821c4f"
BURN = "0xdccd412f0b1252819cb1fd330b93224ca42612892bb3f4f789976e6d81936496"
MAX_SWAPS, MIN_SWAPS, FEE, REBASE = 200, 5, 0.001, 0.0001


def many_logs(query, first, last, step=500):
    """Logs for many addresses. Halves the range if a node refuses it."""
    def part(a, b):
        q = dict(query, fromBlock=hex(a), toBlock=hex(b))
        try:
            return rpc("eth_getLogs", [q], nodes=LOG_NODES, start=a // step, tries=12)
        except RuntimeError:
            if a == b:
                raise
            m = (a + b) // 2
            return part(a, m) + part(m + 1, b)
    return [x for p in parallel(lambda a: part(a, min(a + step - 1, last)), range(first, last + 1, step), 4) for x in p]


def receipts(txs):
    def part(ts):
        q = [dict(jsonrpc="2.0", id=i, method="eth_getTransactionReceipt", params=[t]) for i, t in enumerate(ts)]
        for k in range(25):
            try:
                j = requests.post(BATCH_NODES[k % 2], json=q, timeout=(4, 30)).json()
                x = {v["id"]: v["result"]["logs"] for v in j}
                return [x[i] for i in range(len(ts))]
            except Exception:
                time.sleep(1 + k)
        raise RuntimeError("receipts failed")
    return [x for p in parallel(part, [txs[i:i + 25] for i in range(0, len(txs), 25)], 4) for x in p]


def single_calls(calls, block):
    def part(cs):
        q = [dict(jsonrpc="2.0", id=i, method="eth_call", params=[{"to": a, "data": d}, hex(block)])
             for i, (a, d) in enumerate(cs)]
        for k in range(25):
            try:
                j = requests.post(BATCH_NODES[k % 2], json=q, timeout=(4, 30)).json()
                # a contract that does not exist yet returns "0x"; a reverted call has an error with "revert"
                x = {v["id"]: v["result"] if "result" in v else "0x" if "revert" in str(v["error"]) else None for v in j}
                if None not in x.values():
                    return [x[i] for i in range(len(cs))]
            except Exception:
                pass
            time.sleep(1 + k)
        raise RuntimeError("calls failed")
    return [x for p in parallel(part, [calls[i:i + 25] for i in range(0, len(calls), 25)], 4) for x in p]


def num(h):
    return int(h, 16) if h and h != "0x" else 0


def main():
    p = pd.read_csv(OUT / "selected.csv")
    first = blocks_before([END_TIME - 30 * 86400])[0] + 1
    pools = p.pool.tolist()
    topic = ["0x" + word(int(a, 16)) for a in pools]

    # ---- rebase: balances at both ends against all transfers in between
    f = RAW / "token_transfers.csv"
    if not f.exists():
        tokens = sorted(set(p.token) | set(p.base))
        into = many_logs(dict(address=tokens, topics=[TRANSFER, None, topic]), first, END)
        own = many_logs(dict(address=pools, topics=[[SWAP, BURN, MINT]]), first, END)
        sides = {r.pool: ((r.base, r.token) if r.base_side == 0 else (r.token, r.base)) for r in p.itertuples()}
        ev = [("0x" + e["topics"][2][-40:], e, True) for e in into if len(e["topics"]) == 3]
        ev += [(e["address"].lower(), e, False) for e in own]
        ev.sort(key=lambda x: (num(x[1]["blockNumber"]), num(x[1]["logIndex"])))
        rows, open_in, tx = {}, {}, {}
        for a, e, is_transfer in ev:
            if tx.get(a) != e["transactionHash"]:                # transfers outside of swaps and deposits count in full
                for tok, x in open_in.pop(a, {}).items():
                    rows[(a, tok)] = rows.get((a, tok), 0) + x
                tx[a] = e["transactionHash"]
            waiting = open_in.setdefault(a, {})
            if is_transfer:
                tok = e["address"].lower()
                waiting[tok] = waiting.get(tok, 0) + num(e["data"][:66])
                continue
            d = e["data"][2:]
            v = [int(d[k:k + 64], 16) for k in range(0, len(d), 64)]
            kind = e["topics"][0]
            for n_side, tok in enumerate(sides[a]):
                if kind != BURN:                                 # what arrived, at most what was sent
                    rows[(a, tok)] = rows.get((a, tok), 0) + min(waiting.pop(tok, 0), v[n_side])
                if kind != MINT:
                    rows[(a, tok)] = rows.get((a, tok), 0) - v[-2 + n_side]
        for a, w in open_in.items():
            for tok, x in w.items():
                rows[(a, tok)] = rows.get((a, tok), 0) + x
        pd.DataFrame([dict(pool=a, token=t, net=v) for (a, t), v in rows.items()]).to_csv(f, index=False)
        print("transfers", len(into), "pool events", len(own), flush=True)
    net = {(r.pool, r.token): int(r.net) for r in pd.read_csv(f, dtype=str).itertuples()}
    calls = [(t, "0x70a08231" + word(int(a, 16))) for a, t in [*zip(p.pool, p.token), *zip(p.pool, p.base)]]
    b0 = [num(x) for x in single_calls(calls, first - 1)]            # before the multicall contract existed
    b1 = [num(x) for x in multicall(calls, END)]
    n = len(p)

    def gap(i, t):
        return abs(b1[i] - b0[i] - net.get((p.pool[i % n], t), 0)) / max(b0[i], b1[i], 1)

    p["rebase_gap_token"] = [gap(i, p.token[i]) for i in range(n)]
    p["rebase_gap_base"] = [gap(i + n, p.base[i]) for i in range(n)]
    p["rebase"] = p[["rebase_gap_token", "rebase_gap_base"]].max(axis=1) > REBASE

    # ---- transfer fee: what was sent against what arrived, per swap
    f = RAW / "swap_receipts.csv"
    if not f.exists():
        ev = many_logs(dict(address=pools, topics=[SWAP]), first, END)
        ev.sort(key=lambda e: (num(e["blockNumber"]), num(e["logIndex"])))
        last = {}
        for e in ev:
            last.setdefault(e["address"].lower(), []).append(e)
        pick = {a: v[-MAX_SWAPS:] for a, v in last.items()}
        txs = sorted({e["transactionHash"] for v in pick.values() for e in v})
        print("swaps", len(ev), "transactions to read", len(txs), flush=True)
        logs = dict(zip(txs, receipts(txs)))
        rows = []
        for i, r in p.iterrows():
            me = "0x" + word(int(r.pool, 16))
            for e in pick.get(r.pool, []):
                L, at = logs[e["transactionHash"]], num(e["logIndex"])
                before = [x for x in L if num(x["logIndex"]) < at]
                prev = [num(x["logIndex"]) for x in before if x["address"].lower() == r.pool and x["topics"][0] == SWAP]
                before = [x for x in before if not prev or num(x["logIndex"]) > max(prev)]
                d = e["data"][2:]
                v = [int(d[k:k + 64], 16) for k in range(0, 256, 64)]
                for side, t in ((1 - r.base_side, r.token), (r.base_side, r.base)):
                    tr = [x for x in before if x["address"].lower() == t and x["topics"][0] == TRANSFER and len(x["topics"]) == 3]
                    paid_in, paid_out = v[side], v[2 + side]
                    if paid_out > paid_in:                    # purchase: the pool sends paid_out
                        got = max([num(x["data"][:66]) for x in tr if x["topics"][1] == me], default=None)
                        if got is not None:
                            rows.append(dict(pool=r.pool, token=t, kind="purchase", missing=max(0.0, 1 - got / paid_out)))
                    elif paid_in > paid_out:                  # sale: transfers of the same sender next to the one into the pool
                        k = [j for j, x in enumerate(tr) if x["topics"][2] == me]
                        if k:
                            k, sent = k[-1], 0
                            src = tr[k]["topics"][1]
                            for step in (-1, 1):
                                j = k if step == -1 else k + 1
                                while 0 <= j < len(tr) and tr[j]["topics"][1] == src \
                                        and (j == k or abs(num(tr[j]["logIndex"]) - num(tr[j - step]["logIndex"])) <= 2):
                                    sent += num(tr[j]["data"][:66])
                                    j += step
                            rows.append(dict(pool=r.pool, token=t, kind="sale", missing=max(0.0, 1 - paid_in / sent) if sent else 0.0))
            p.loc[i, "swaps_read"] = len(pick.get(r.pool, []))
        pd.DataFrame(rows).to_csv(f, index=False)
        p[["pool", "swaps_read"]].to_csv(RAW / "swaps_read.csv", index=False)
    p["swaps_read"] = p.pool.map(pd.read_csv(RAW / "swaps_read.csv").set_index("pool").swaps_read).fillna(0).astype(int)
    m = pd.read_csv(f).groupby(["pool", "token", "kind"]).missing.median()
    for kind in ("purchase", "sale"):
        for c, col in (("token", "token"), ("base", "base")):
            p[f"missing_{kind}_{c}"] = [m.get((a, t, kind), np.nan) for a, t in zip(p.pool, p[col])]
    cols = [c for c in p if c.startswith("missing_")]
    p["tested"] = p.swaps_read >= MIN_SWAPS
    p["transfer_fee"] = p.tested & (p[cols].max(axis=1) >= FEE)
    p.to_csv(OUT / "token_tests.csv", index=False)
    print("done", flush=True)


if __name__ == "__main__":
    main()
