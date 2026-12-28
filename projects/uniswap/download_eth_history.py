#!/usr/bin/env python3
"""
download_eth_history.py

Downloads the full ETHUSDT price history from Binance for the Uniswap LP
simulation. Standalone script. Uses the public S3 archive and detects
ms/us timestamps automatically.

Finds the first available month in the archive, then downloads all months
up to today.

REQUIREMENTS
------------
  py -m pip install requests pandas pyarrow

OUTPUT
------
  eth_data/ETHUSDT.parquet
"""

import time
from pathlib import Path
from datetime import date

import requests
import pandas as pd

BASE_URL = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
KLINES_PREFIX = "data/spot/monthly/klines"
INTERVAL = "1h"
SYMBOL = "ETHUSDT"
OUTPUT_DIR = Path("eth_data")

REQUEST_TIMEOUT = 30
MAX_RETRIES = 3

KLINE_COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_asset_volume", "number_of_trades",
    "taker_buy_base_asset_volume", "taker_buy_quote_asset_volume", "ignore",
]
S3_NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"


def to_datetime_auto(ts_series: pd.Series) -> pd.Series:
    """Detects millisecond vs. microsecond timestamps (Binance switched on
    2025-01-01). Tolerates single invalid values."""
    if len(ts_series) == 0:
        return pd.to_datetime(ts_series, unit="ms", utc=True)
    numeric_series = pd.to_numeric(ts_series, errors="coerce")
    valid = numeric_series.dropna()
    if len(valid) == 0:
        return pd.to_datetime(pd.Series([pd.NaT] * len(ts_series), index=ts_series.index))
    sample = valid.iloc[0]
    unit = "us" if sample > 1e14 else "ms"
    return pd.to_datetime(numeric_series, unit=unit, utc=True, errors="coerce")


def month_range(start_yyyymm: str, n_months: int) -> list:
    year, month = map(int, start_yyyymm.split("-"))
    out = []
    for _ in range(n_months):
        out.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1
    return out


def _request_with_retry(url, params=None):
    last_err = None
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            last_err = e
            time.sleep(1 + attempt)
    raise last_err


def list_s3(prefix: str, delimiter: str = "/"):
    """S3 ListObjectsV2 with pagination."""
    import xml.etree.ElementTree as ET
    prefixes, contents = [], []
    continuation_token = None
    while True:
        params = {"list-type": "2", "prefix": prefix, "delimiter": delimiter}
        if continuation_token:
            params["continuation-token"] = continuation_token
        resp = _request_with_retry(BASE_URL, params)
        root = ET.fromstring(resp.content)
        for cp in root.findall(f"{S3_NS}CommonPrefixes"):
            el = cp.find(f"{S3_NS}Prefix")
            if el is not None:
                prefixes.append(el.text)
        for c in root.findall(f"{S3_NS}Contents"):
            el = c.find(f"{S3_NS}Key")
            if el is not None:
                contents.append(el.text)
        is_trunc = root.find(f"{S3_NS}IsTruncated")
        if is_trunc is None or is_trunc.text != "true":
            break
        token_el = root.find(f"{S3_NS}NextContinuationToken")
        if token_el is None or not token_el.text:
            break
        continuation_token = token_el.text
    return prefixes, contents


def find_first_month(symbol: str) -> str:
    prefix = f"{KLINES_PREFIX}/{symbol}/{INTERVAL}/"
    _, contents = list_s3(prefix, delimiter="")
    months = []
    for key in contents:
        if not key.endswith(".zip"):
            continue
        name = key.rsplit("/", 1)[-1]
        parts = name.replace(".zip", "").split("-")
        if len(parts) >= 2:
            months.append("-".join(parts[-2:]))
    if not months:
        raise RuntimeError(f"No month found for {symbol} -- check the symbol name.")
    return min(months)


def download_month_klines(symbol: str, yyyymm: str) -> pd.DataFrame:
    url = f"{BASE_URL}/{KLINES_PREFIX}/{symbol}/{INTERVAL}/{symbol}-{INTERVAL}-{yyyymm}.zip"
    import io
    import zipfile
    last_err = None
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 404:
                return pd.DataFrame(columns=KLINE_COLUMNS)
            resp.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                csv_name = zf.namelist()[0]
                with zf.open(csv_name) as f:
                    return pd.read_csv(f, header=None, names=KLINE_COLUMNS)
        except (requests.RequestException, zipfile.BadZipFile) as e:
            last_err = e
            time.sleep(1 + attempt)
    raise RuntimeError(f"Download failed for {symbol} {yyyymm}: {last_err}")


def main():
    print(f"Looking up first available month for {SYMBOL} ...")
    first_month = find_first_month(SYMBOL)
    print(f"First month: {first_month}")

    today = date.today()
    year, month = map(int, first_month.split("-"))
    n_months = (today.year - year) * 12 + (today.month - month) + 1

    print(f"Downloading {SYMBOL}: {first_month} to today ({n_months} months) ...")

    months = month_range(first_month, n_months)
    frames = []
    for i, ym in enumerate(months):
        df = download_month_klines(SYMBOL, ym)
        if len(df) > 0:
            # Convert timestamps PER MONTH (ms/us switch on 2025-01-01)
            df["open_time"] = to_datetime_auto(df["open_time"])
            frames.append(df)
        if (i + 1) % 12 == 0:
            print(f"  {i + 1}/{len(months)} months downloaded ...")

    if not frames:
        print("No data received.")
        return

    full = pd.concat(frames, ignore_index=True)
    full = full.sort_values("open_time").drop_duplicates(subset="open_time")

    keep_cols = ["open_time", "open", "high", "low", "close", "volume", "number_of_trades"]
    full = full[keep_cols].set_index("open_time")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / f"{SYMBOL}.parquet"
    full.to_parquet(out_path, engine="pyarrow")

    print(f"\nDone: {len(full):,} rows, {full.index.min()} to {full.index.max()}")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
