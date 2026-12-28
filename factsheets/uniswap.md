# Uniswap: is it worth providing liquidity?

**Status:** Only as an add-on for tokens held anyway. Not a standalone strategy. (2026-11-11)

**Question:** Does a liquidity position over the full price range return more than simply holding both tokens?

**Data and source:** Fees and pool size from DefiLlama, prices from the Binance archive. 17 token pairs on Ethereum, 2.0 to 4.6 years each [1].

**Method:** The pool selection was fixed before the calculation. Fees come from the v2 pool, because all liquidity there covers the full range. The loss from price divergence is calculated exactly. Benchmark: holding 50/50.

**Result**

| | Value | Source |
|---|---|---|
| Pairs where providing liquidity was better | 14 of 17 | [2] |
| Median excess over the whole period | +24.7 percentage points | [2] |
| Excess with the typical instead of the daily fee | +9.5 percentage points, 11 of 17 | [3] |
| Share of the strongest 2% of days in total fees (COMP) | 81% | [4] |
| Pairs where the divergence loss exceeds the fees | 2 of 17 | [5] |
| USDC/USDT, the only pair with almost no price risk | +7.9% vs. +2.2% in 3.6 years | [6] |

**Mistake along the way:** The first version used the fee rate of the v3 pool. At the median, that rate was too high by a factor of 3.6 [7], because capital there is concentrated in narrow ranges. For ETH/USDC, the correction reduced the result from +179.7% to **+10.6%**, and the largest drawdown rose to −44.5% [8].

**Limits**
- For most pairs, the position was down 67 to 82% at some point [9].
- How much money a pool can absorb was not determined.
- Pools that no longer exist are missing. 14 of the 17 pairs are against ETH.
- Transaction costs and taxes are not included.
- For [3] and [4], only the result table exists, no script.

**Sources** (in `projects/uniswap/cross_section/results/` unless stated otherwise; [7] and [8] in `projects/uniswap/`)
[1] `F2_full_range_vs_hold.csv`, column `years` · [2] `console_report.txt:142` · [3] `F2_fee_spike_diagnosis.csv`, column `excess_median_rate` · [4] same file, line 3 · [5] `console_report.txt:170` · [6] `F2_full_range_vs_hold.csv:12` · [7] `fee_check/console_output.txt:17` · [8] `lp_backtest_stats.csv:2` (old) and `fee_check/A4_run_v2/lp_backtest_stats.csv:2` · [9] `F2_full_range_vs_hold.csv`, column `maxdd_lp`
