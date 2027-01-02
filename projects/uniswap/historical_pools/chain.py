"""
chain.py

Reads old states and events of Ethereum contracts through free public archive
nodes. Many calls are bundled into one request (Multicall3). No key needed.
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

NODES = ["https://rpc.mevblocker.io", "https://eth-mainnet.public.blastapi.io", "https://eth.drpc.org",
         "https://cloudflare-eth.com"]
BATCH_NODES = NODES[:2]
LOG_NODES = ["https://rpc.mevblocker.io", "https://cloudflare-eth.com"]
MULTICALL = "0xcA11bde05977b3631167028862bE2a173976CA11"
FACTORY = "0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f"
WETH = "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"
FEE_SWITCH_BLOCK = 24106378
RESERVES, SUPPLY, KLAST = "0x0902f1ac", "0x18160ddd", "0x7464fc3d"
TIMESTAMP = (MULTICALL, "0x0f28c97d")
SYNC = "0x1c411e9a96e071241c2f21f7726b17ae89e3cab4c78be50e062b03a9fffbbad1"
SWAP = "0xd78ad95fa46c994b6551d0da85fc275fe613ce37657fb8d5e3d130840159d822"
_local = threading.local()
_pause = {}


def word(n):
    return f"{n:064x}"


def rpc(method, params, nodes=NODES, start=0, tries=40):
    """Tries the nodes in turn. A node that fails is left alone for a while."""
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
    last = ""
    for i in range(tries):
        free = [n for n in nodes if _pause.get(n, 0) < time.time()]
        if not free:
            time.sleep(1)
            continue
        node = free[(start + i) % len(free)]
        try:
            r = _local.s.post(node, json=dict(jsonrpc="2.0", id=1, method=method, params=params), timeout=(4, 12))
            j = r.json()
            if j.get("result") is not None:
                return j["result"]
            last = str(j.get("error"))[:120]
        except Exception as e:                                      # timeout or limit
            last = type(e).__name__
        _pause[node] = time.time() + 5
    raise RuntimeError(f"{method} failed: {last}")


def multicall(calls, block, start=0):
    """calls: list of (address, data). Returns a list of hex strings or None."""
    items = []
    for a, d in calls:
        b = d[2:]
        items.append(word(int(a, 16)) + word(64) + word(len(b) // 2) + b.ljust((len(b) + 63) // 64 * 64, "0"))
    off, heads = 32 * len(items), ""
    for it in items:
        heads += word(off)
        off += len(it) // 2
    data = "0xbce38bd7" + word(0) + word(64) + word(len(items)) + heads + "".join(items)
    x = rpc("eth_call", [{"to": MULTICALL, "data": data}, hex(block)], start=start)[2:]
    w = lambda i: int(x[i * 64:i * 64 + 64], 16)
    out = []
    for i in range(w(1)):
        o = 2 + w(2 + i) // 32
        p = o + w(o + 1) // 32
        n = w(p)
        out.append(x[(p + 1) * 64:(p + 1) * 64 + 2 * n] if w(o) and n else None)
    return out


def block_times(blocks):
    """Unix time of each block, 50 blocks per request."""
    def part(bs):
        q = [dict(jsonrpc="2.0", id=i, method="eth_getBlockByNumber", params=[hex(b), False]) for i, b in enumerate(bs)]
        for k in range(20):
            try:
                j = requests.post(BATCH_NODES[(bs[0] + k) % 2], json=q, timeout=(4, 20)).json()
                x = {v["id"]: int(v["result"]["timestamp"], 16) for v in j}
                return [x[i] for i in range(len(bs))]
            except Exception:
                time.sleep(1 + k)
        raise RuntimeError("block times failed")
    return [x for p in parallel(part, [blocks[i:i + 50] for i in range(0, len(blocks), 50)], 4) for x in p]


def blocks_before(times):
    """Last block before each unix time. Estimates, then narrows down from both sides."""
    n = len(times)
    low, high = [(14464000, 1648327053)] * n, [(None, None)] * n      # block, time
    guess = [14464915 + (t - 1648339193) // 12 for t in times]
    for step in range(60):
        todo = [i for i in range(n) if high[i][0] is None or high[i][0] - low[i][0] > 1]
        if not todo:
            return [b for b, _ in low]
        for i, ts in zip(todo, block_times([guess[i] for i in todo])):
            if ts < times[i]:
                low[i] = (guess[i], ts)
            else:
                high[i] = (guess[i], ts)
            (a, ta), (b, tb) = low[i], high[i]
            if b is None:
                guess[i] = a + max(1, (times[i] - ta) // 12 + 1)
            elif b - a > 1:
                x = (a + b) // 2 if step % 3 == 2 else a + (b - a) * (times[i] - ta) // (tb - ta)
                guess[i] = min(max(x, a + 1), b - 1)
    raise RuntimeError("blocks not found")


def parallel(f, items, workers=6):
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(f, items))


def logs(address, topics, first, last, step=500):
    def part(a):
        return rpc("eth_getLogs", [dict(address=address, topics=[topics], fromBlock=hex(a),
                                        toBlock=hex(min(a + step - 1, last)))], nodes=LOG_NODES, start=a // step)
    return [x for p in parallel(part, range(first, last + 1, step), 4) for x in p]
