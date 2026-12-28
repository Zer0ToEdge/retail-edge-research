# Uniswap: code and results

Summary of the findings: [fact sheet](../../factsheets/uniswap.md).

## Data sources

| Data | Source | Script |
|---|---|---|
| Fee rate (`apyBase`) and pool size per day | `https://yields.llama.fi/pools` and `https://yields.llama.fi/chart/<pool_id>` | `defillama_*.py`, `cross_section/block1_pool_selection.py` |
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

1. `recalculate_protocol_fee.py` produces the final numbers, with the v2 protocol fee since 2025-12-27
2. `msci_world_comparison.py`

The results in `fee_check/` and `cross_section/` do not include the protocol fee. They are kept as intermediate results.

## What cannot be fully reproduced

- **Pool selection:** It is based on a DefiLlama snapshot of 2026-11-11, which is not included. The resulting selection is in `cross_section/data/`.
- **Symbol list:** Both scripts in `cross_section/` read `data/binance_spot_symbols.txt`, a list of Binance spot symbols separated by whitespace. It is not included, and there is no script for it.
- **Fee spikes:** The original script for `cross_section/results/F2_fee_spike_diagnosis.csv` is missing. `recalculate_protocol_fee.py` reproduces the columns used in the fact sheet.
- **Protocol fee:** Data downloaded after DefiLlama's fix of 2026-11-17 may already include the fee for later days. It must not be deducted twice.

## Changes from the original scripts

Comments, output, file names and column names were translated from German. The calculations are unchanged. The scripts in `protocol_fee/` are new.
