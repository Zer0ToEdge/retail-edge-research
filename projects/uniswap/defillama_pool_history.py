#!/usr/bin/env python3
"""
defillama_pool_history.py

Step 2: downloads the full history of one selected pool through the free
DefiLlama endpoint and checks which fields are actually filled. In the
live snapshot from defillama_pool_discovery.py, il7d and volumeUsd were
empty/NaN; the history may differ.

Endpoint: GET https://yields.llama.fi/chart/{pool_id}

REQUIREMENTS
------------
  py -m pip install requests pandas

OUTPUT
------
  pool_history_<pool_id>.csv
"""

import requests
import pandas as pd

# USDC-WETH, Ethereum, 0.05% fee tier -- from the discovery step
POOL_ID = "665dc8bc-c79d-4800-97f7-304bf368e547"
CHART_URL = f"https://yields.llama.fi/chart/{POOL_ID}"


def main():
    print(f"Requesting history for pool {POOL_ID} ...")
    resp = requests.get(CHART_URL, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    if "data" not in data:
        print("Unexpected response structure -- first 500 characters of raw data:")
        print(str(data)[:500])
        return

    df = pd.DataFrame(data["data"])
    print(f"\n{len(df)} rows (days) received.")
    print(f"Columns: {list(df.columns)}\n")

    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        print(f"Period: {df['timestamp'].min()} to {df['timestamp'].max()}\n")

    # For each column, check how many values are actually filled:
    # does the history provide more than the empty live snapshot?
    print("=== Fill rate per column ===")
    for col in df.columns:
        non_null = df[col].notna().sum()
        print(f"  {col:<20} {non_null}/{len(df)} filled ({non_null/len(df):.1%})")

    print("\n=== First 5 rows ===")
    print(df.head().to_string(index=False))

    print("\n=== Last 5 rows ===")
    print(df.tail().to_string(index=False))

    df.to_csv(f"pool_history_{POOL_ID}.csv", index=False)
    print(f"\nSaved: pool_history_{POOL_ID}.csv")


if __name__ == "__main__":
    main()
