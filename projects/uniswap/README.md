# Uniswap: code and results

Summary of the findings: [fact sheet](../../factsheets/uniswap.md).

## Data sources

| Data | Source | Script |
|---|---|---|
| Fee rate (`apyBase`) and pool size per day | `https://yields.llama.fi/pools` and `https://yields.llama.fi/chart/<pool_id>` | `defillama_*.py`, `cross_section/block1_pool_selection.py` |
| Pool reserves and shares per day, single swaps | Ethereum blockchain, free public archive nodes, no key needed | `historical_pools/chain.py`, `check_1_download.py` |
| Prices | `data.binance.vision` | `download_eth_history.py`, `cross_section/block1_pool_selection.py` |

## Order

**First test and fee check** (run in this folder)

1. `defillama_pool_discovery.py`
2. `defillama_pool_history.py` for the v3 pool
3. The same script with `POOL_ID` set to the v2 pool (`V2_ID` in `lp_fee_rate_check.py`). Move the file to `fee_check/`.
4. `download_eth_history.py`
5. `uniswap_lp_backtest.py`, optionally `uniswap_lp_concentrated_backtest.py`
6. `lp_fee_rate_check.py`

**17 pairs** (run in `cross_section/`)

1. `block1_pool_selection.py`
2. `block2to5_cross_section.py`

**Protocol fee and MSCI World** (run in `protocol_fee/`, after the steps above)

1. `recalculate_protocol_fee.py` adds the v2 protocol fee since 2025-12-27
2. `msci_world_comparison.py`

**Fees from the blockchain** (run in the folder named, after the steps above)

1. `historical_pools/check_1_download.py`
2. `historical_pools/check_2_compare.py` with `A`, then `B` and `C` with the folder `cross_section/data/pool_history`
3. `historical_pools/check_3_explain.py` and `check_4_random_days.py`
4. `onchain_fees/recalculate_onchain_fees.py` produces the **final numbers**

The results in `fee_check/`, `cross_section/` and `protocol_fee/` use DefiLlama's fees and are out of date. They are kept as intermediate results. `protocol_fee/results/msci_world.csv` is still used.

**The 100 largest pools of March 2022, the main test** (run in `historical_pools/`, after `check_1_download.py`)

1. `pools_1_select.py`
2. `pools_2_tokens.py`
3. `pools_3_states.py`
4. `pools_4_calculate.py`

The rules are in `historical_pools/RULES.md`. Steps 1 to 3 read from free public nodes and can take a while.

## What cannot be fully reproduced

- **Pool selection:** It is based on a DefiLlama snapshot of 2026-11-11, which is not included. The resulting selection is in `cross_section/data/`.
- **Symbol list:** Both scripts in `cross_section/` read `data/binance_spot_symbols.txt`, a list of Binance spot symbols separated by whitespace. It is not included, and there is no script for it.
- **Fee spikes:** The original script for `cross_section/results/F2_fee_spike_diagnosis.csv` is missing. `recalculate_protocol_fee.py` reproduces the columns used in the fact sheet.
- **Protocol fee:** Data downloaded after DefiLlama's fix of 2026-11-17 may already include the fee for later days. It must not be deducted twice.

## Changes from the original scripts

Comments, output, file names and column names were translated from German. The calculations are unchanged. The scripts in `protocol_fee/`, `historical_pools/` and `onchain_fees/` are new.
