#!/usr/bin/env python3
"""
defillama_pool_discovery.py

Step 1: finds Uniswap v3 pools through the free, public DefiLlama API.
No API key is needed (unlike the official Uniswap subgraph, which is
now a paid service).

Endpoints (both public, no authentication):
  GET https://yields.llama.fi/pools            -- all pools, current figures
  GET https://yields.llama.fi/chart/{pool_id}  -- history of one pool

This script only uses the first endpoint to find suitable pools (for
example ETH/USDC on Uniswap v3) and their pool IDs. The history is
fetched in the next step, once it is clear which pools are usable
(liquidity, trading volume).

REQUIREMENTS
------------
  py -m pip install requests pandas

OUTPUT
------
  defillama_pools_uniswap_v3.csv -- all Uniswap v3 pools found,
  sorted by TVL (largest first)
"""

import requests
import pandas as pd

POOLS_URL = "https://yields.llama.fi/pools"

# Rough preselection of symbols, can be adjusted
INTERESTING_SYMBOLS = ["ETH", "USDC", "USDT", "WBTC", "DAI"]


def main():
    print("Requesting all pools from DefiLlama (may take a few seconds) ...")
    resp = requests.get(POOLS_URL, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    if "data" not in data:
        print("Unexpected response structure -- first 500 characters of raw data:")
        print(str(data)[:500])
        return

    df = pd.DataFrame(data["data"])
    print(f"\n{len(df)} pools received from DefiLlama.")
    print(f"Columns: {list(df.columns)}\n")

    uni_v3 = df[df["project"] == "uniswap-v3"].copy()
    print(f"Of these, {len(uni_v3)} on Uniswap v3.")

    # Only pools whose symbol contains at least one of the selected tokens
    mask = uni_v3["symbol"].str.upper().apply(
        lambda s: any(sym in s for sym in INTERESTING_SYMBOLS)
    )
    relevant = uni_v3[mask].sort_values("tvlUsd", ascending=False)

    print(f"\nThe {min(30, len(relevant))} largest relevant Uniswap v3 pools "
          f"(by TVL):\n")
    display_cols = ["pool", "symbol", "chain", "tvlUsd", "apy", "apyBase",
                     "apyReward", "volumeUsd1d", "volumeUsd7d", "il7d"]
    display_cols = [c for c in display_cols if c in relevant.columns]
    print(relevant[display_cols].head(30).to_string(index=False))

    relevant.to_csv("defillama_pools_uniswap_v3.csv", index=False)
    print(f"\nAll {len(relevant)} relevant pools saved to "
          f"defillama_pools_uniswap_v3.csv")


if __name__ == "__main__":
    main()
