#!/usr/bin/env python3
"""
block1_pool_selection.py -- Cross-section, block 1: rule-based pool selection.

The rules were written down on 2026-11-11, before any result (internal
document, not part of this repo). Calculates NO returns.
Output: data/included.csv, data/excluded.csv.

RULES (fixed before any result)
-------------------------------
Pair       = set of the two token addresses (underlyingTokens), Ethereum.
Source     = DefiLlama /pools, snapshot of 2026-11-11 (data/pools_snapshot_...).
B1 Chain   = Ethereum.
B2 Pools   = uniswap-v2 AND uniswap-v3 pool with the same address pair.
B3 History = >= 365 calendar days (UTC) on which apyBase is filled in v2 AND
             in the respective v3 tier (counted, not filled in).
B4 TVL     = median tvlUsd of the v3 pool over these common days >= $1M.
B5 Prices  = both tokens in the Binance spot archive (1d klines). Numeraire USDT.
             WETH -> ETH (1:1 wrap). USDT -> 1 (numeraire).
             Otherwise exactly the same symbol: XUSDT, else XBTC*BTCUSDT, else
             XETH*ETHUSDT. No chaining across renames (MATIC/POL etc.).
             Gaps <= 7 days are filled later; larger gaps end the coverage
             (the longest gap-free stretch counts).
             Met if >= 365 of the common apyBase days from B3 lie within the
             price coverage of both tokens.
Several v3 tiers: each tier is checked and reported separately.
"""

import io
import json
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
HIST = DATA / "pool_history"
BIN = DATA / "binance_1d"
SNAPSHOT = DATA / "pools_snapshot_2026-11-11.json"
SYMLIST = DATA / "binance_spot_symbols.txt"
for p in (HIST, BIN):
    p.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
MONTHS = pd.period_range("2022-03", "2026-10", freq="M").astype(str).tolist()
MAX_GAP_DAYS = 7
MIN_DAYS = 365
MIN_TVL = 1_000_000


# ------------------------------------------------------------ DefiLlama --
def pool_history(pool_id: str) -> pd.DataFrame:
    f = HIST / f"{pool_id}.csv"
    if not f.exists():
        for attempt in range(4):
            try:
                r = requests.get(f"https://yields.llama.fi/chart/{pool_id}", timeout=90)
                r.raise_for_status()
                pd.DataFrame(r.json()["data"]).to_csv(f, index=False)
                break
            except Exception:
                time.sleep(2 + 3 * attempt)
        else:
            raise RuntimeError(f"History could not be loaded: {pool_id}")
        time.sleep(0.3)
    df = pd.read_csv(f)
    if df.empty:
        return pd.DataFrame(columns=["apyBase", "tvlUsd"])
    # UTC calendar day, time of day dropped; first row per day
    df["date"] = pd.to_datetime(df["timestamp"], format="ISO8601", utc=True).dt.tz_localize(None).dt.normalize()
    return df.drop_duplicates("date").set_index("date").sort_index()[["apyBase", "tvlUsd"]]


# -------------------------------------------------------------- Binance --
def kline_month(symbol: str, ym: str):
    url = f"{BASE_URL}/data/spot/monthly/klines/{symbol}/1d/{symbol}-1d-{ym}.zip"
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                d = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 4])
            d.columns = ["open_time", "close"]
            d = d[pd.to_numeric(d.open_time, errors="coerce").notna()]
            t = d.open_time.astype("int64")
            unit = "us" if t.iloc[0] > 1e14 else "ms"
            d["date"] = pd.to_datetime(t, unit=unit, utc=True).dt.tz_localize(None).dt.normalize()
            return d.set_index("date")["close"].astype(float)
        except (requests.RequestException, zipfile.BadZipFile):
            time.sleep(1 + attempt)
    raise RuntimeError(f"Binance download failed: {symbol} {ym}")


def binance_series(symbol: str) -> pd.Series:
    f = BIN / f"{symbol}.csv"
    if not f.exists():
        with ThreadPoolExecutor(12) as ex:
            parts = [p for p in ex.map(lambda m: kline_month(symbol, m), MONTHS) if p is not None]
        s = pd.concat(parts).sort_index() if parts else pd.Series(dtype=float)
        s = s[~s.index.duplicated()]
        s.rename("close").rename_axis("date").to_csv(f)
    s = pd.read_csv(f, index_col="date", parse_dates=["date"])["close"]
    return s


SYMS = set(SYMLIST.read_text(encoding="utf-8").split())


def token_price(sym: str):
    """Returns (USDT price series, source) or (None, reason)."""
    s = sym.upper()
    if s == "USDT":
        return "NUMERAIRE", "Numeraire (=1)"
    if s == "WETH":
        s = "ETH"
    if f"{s}USDT" in SYMS:
        return binance_series(f"{s}USDT"), f"{s}USDT"
    for q in ("BTC", "ETH"):
        if f"{s}{q}" in SYMS:
            a, b = binance_series(f"{s}{q}"), binance_series(f"{q}USDT")
            return (a * b).dropna(), f"{s}{q}*{q}USDT"
    return None, f"no Binance symbol for {sym}"


def contiguous_coverage(s: pd.Series):
    """Longest stretch without a gap > MAX_GAP_DAYS -> (start, end)."""
    if s is None or len(s) == 0:
        return None
    idx = s.dropna().index.sort_values()
    gaps = idx.to_series().diff().dt.days.fillna(1)
    seg = (gaps > MAX_GAP_DAYS).cumsum()
    best = idx.to_series().groupby(seg.values).agg(["min", "max"])
    best["len"] = (best["max"] - best["min"]).dt.days
    b = best.sort_values("len").iloc[-1]
    return b["min"], b["max"]


def main():
    pools = pd.DataFrame(json.load(open(SNAPSHOT)))
    e = pools[(pools.chain == "Ethereum") & pools.project.isin(["uniswap-v2", "uniswap-v3"])].copy()
    e = e[e.underlyingTokens.map(lambda x: isinstance(x, list) and len(x) == 2)]
    e["key"] = e.underlyingTokens.map(lambda x: tuple(sorted(a.lower() for a in x)))
    # Symbol per address from the pair symbol (order = underlyingTokens)
    addr_sym = {}
    for _, r in e.iterrows():
        parts = r.symbol.split("-")
        if len(parts) == 2:
            for a, s in zip(r.underlyingTokens, parts):
                addr_sym.setdefault(a.lower(), s)

    proj = e.groupby("key").project.agg(set)
    both = proj[proj.map(lambda s: s == {"uniswap-v2", "uniswap-v3"})].index
    only = proj[proj.map(lambda s: len(s) == 1)]
    only_rows = [{"pair": "-".join(addr_sym.get(a, a[:10]) for a in k),
                  "only": next(iter(v))} for k, v in only.items()]
    pd.DataFrame(only_rows).to_csv(DATA / "excluded_B2_single_pool.csv", index=False)

    included, excluded = [], []
    for k in both:
        sub = e[e.key == k]
        v2 = sub[sub.project == "uniswap-v2"].iloc[0]
        t0, t1 = (addr_sym.get(a, a[:10]) for a in k)
        pair = f"{t0}/{t1}"
        h2 = pool_history(v2.pool)
        p0, src0 = token_price(t0)
        p1, src1 = token_price(t1)
        cov = []
        for p in (p0, p1):
            if isinstance(p, str):           # numeraire: covered everywhere
                cov.append((pd.Timestamp("2000-01-01"), pd.Timestamp("2100-01-01")))
            else:
                cov.append(contiguous_coverage(p))
        for _, v3 in sub[sub.project == "uniswap-v3"].iterrows():
            h3 = pool_history(v3.pool)
            common = h2["apyBase"].dropna().index.intersection(h3["apyBase"].dropna().index)
            n_common = len(common)
            tvl_med = h3.loc[common, "tvlUsd"].median() if n_common else float("nan")
            if None in cov or p0 is None or p1 is None:
                n_px = 0
            else:
                lo = max(c[0] for c in cov); hi = min(c[1] for c in cov)
                n_px = int(((common >= lo) & (common <= hi)).sum())
            fails = []
            if n_common < MIN_DAYS:
                fails.append(f"B3 history {n_common} < 365 days")
            if not (tvl_med >= MIN_TVL):
                fails.append(f"B4 median TVL v3 ${tvl_med/1e6:.2f}M < $1M")
            if p0 is None or p1 is None:
                fails.append("B5 " + (src0 if p0 is None else src1))
            elif n_px < MIN_DAYS:
                fails.append(f"B5 price coverage only {n_px} common days")
            row = {
                "pair": pair, "token0": t0, "token1": t1,
                "v2_pool_id": v2.pool, "v3_pool_id": v3.pool, "v3_tier": v3.poolMeta,
                "common_days": n_common,
                "start": common.min().date() if n_common else None,
                "end": common.max().date() if n_common else None,
                "days_with_prices": n_px,
                "median_tvl_v3_musd": round(tvl_med / 1e6, 2) if n_common else None,
                "price_token0": src0, "price_token1": src1,
            }
            if fails:
                row["failed_on"] = "; ".join(fails)
                excluded.append(row)
            else:
                included.append(row)
        print(f"  checked: {pair}", file=sys.stderr)

    inc = pd.DataFrame(included).sort_values(["pair", "v3_tier"])
    exc = pd.DataFrame(excluded).sort_values(["pair", "v3_tier"])
    inc.to_csv(DATA / "included.csv", index=False)
    exc.to_csv(DATA / "excluded.csv", index=False)

    pd.set_option("display.width", 250)
    print(f"Candidates B1+B2 (Ethereum, v2 and v3): {len(both)} pairs, "
          f"{(e.key.isin(both) & (e.project == 'uniswap-v3')).sum()} v3 tiers")
    print(f"Failed on B2 (only v2 or only v3): {len(only)} pairs -> "
          f"data/excluded_B2_single_pool.csv")
    print(f"\n=== INCLUDED: {inc.pair.nunique()} pairs, {len(inc)} v3 tiers ===")
    print(inc[["pair", "v3_tier", "v2_pool_id", "v3_pool_id", "common_days", "start", "end",
               "days_with_prices", "median_tvl_v3_musd", "price_token0", "price_token1"]].to_string(index=False))
    print(f"\n=== EXCLUDED: {len(exc)} v3 tiers ===")
    print(exc[["pair", "v3_tier", "common_days", "median_tvl_v3_musd", "failed_on"]].to_string(index=False))


if __name__ == "__main__":
    main()
