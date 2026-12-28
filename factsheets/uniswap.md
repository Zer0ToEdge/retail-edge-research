# Uniswap: is it worth providing liquidity?

**Status:** Only as an add-on for tokens held anyway. Not a standalone strategy. (2026-11-11, recalculated 2026-12-28)

**Question:** Does a liquidity position over the full price range return more than simply holding both tokens?

**Data and source:** Fees and pool size from DefiLlama, prices from the Binance archive. 17 token pairs on Ethereum, 2.0 to 4.6 years each [1].

**Method:** The pool selection was fixed before the calculation. Fees come from the v2 pool, because all liquidity there covers the full range. Since 2025-12-27, liquidity providers in v2 keep 0.25% instead of 0.30%; this protocol fee is included. The loss from price divergence is calculated exactly. Benchmark: holding 50/50.

**Result**

| | Value | Source |
|---|---|---|
| ETH/USDC, 2022-03-27 to 2026-07-31 | **+10.0%** (2.2% per year), holding −21.7% | [2] |
| ETH/USDC, largest drawdown | −44.5%, holding −40.2% | [2] |
| Pairs where providing liquidity was better | 14 of 17 | [3] |
| Median excess over the whole period | +24.1 percentage points | [3] |
| Excess with the typical instead of the daily fee | +9.5 percentage points, 11 of 17 | [4] |
| Share of the strongest 2% of days in total fees (COMP) | 82% | [5] |
| USDC/USDT, the only pair with almost no price risk | +7.9% vs. +2.2% in 3.6 years | [6] |

For 3 of 17 pairs, the fees were not enough to offset the divergence loss [3].

**Compared with the MSCI World** (Net Total Return, USD)

| Period | Liquidity position, per year | MSCI World, per year |
|---|---|---|
| 2022-03-27 to 2026-07-31 | ETH/USDC 2.2% | about 12.9% |
| 2023-03-11 to 2026-10-31 | ETH/USDC 15.0% | about 19.7% |

The MSCI values are a calculated approximation, not official figures: annual net returns from the [MSCI factsheet](https://www.msci.com/documents/10199/255599/msci-world-index-usd-net.pdf), partial years from the [price index on Yahoo Finance](https://finance.yahoo.com/quote/%5E990100-USD-STRD) plus estimated dividends. Cross-check with two ETFs: URTH 13.0% and 20.0%, IWDA 12.9% and 19.4% [7].

**Start date:** ETH/USDC and USDC/USDT start on 2023-03-11 in the comparison of the 17 pairs. USDC closed at $0.96 that day. Starting on 2023-04-01 instead, the excess falls from +37.6 to +33.9 points for ETH/USDC (11.1% per year, MSCI World about 18.4%) and from +5.7 to +5.0 points for USDC/USDT [6] [7].

**Mistakes along the way**
- The first version used the fee rate of the v3 pool. At the median, that rate was too high by a factor of 3.6 [8], because capital there is concentrated in narrow ranges. For ETH/USDC, the correction reduced the result from +179.7% to +10.6% [9].
- The +10.6% was still too high. It ignored the protocol fee, because DefiLlama's data used the full 0.30% until its [fix of 2026-11-17](https://github.com/DefiLlama/yield-server/commit/834760d37fb3c7285f4810396ae6944fb466e740). Our data is from 2026-11-11.

**Limits**
- For most pairs, the position was down 67 to 82% at some point [3].
- How much money a pool can absorb was not determined.
- Pools that no longer exist are missing. 14 of the 17 pairs are against ETH.
- Transaction costs and taxes are not included.
- For ETH/USDC, 28 days have no fee data and count as zero. With the previous day's fee, the result would be +10.6% instead of +10.0% [2].

**Sources** (in `projects/uniswap/protocol_fee/results/` unless stated otherwise; [1], [8] and [9] in `projects/uniswap/`)
[1] `cross_section/results/F2_full_range_vs_hold.csv`, column `years` · [2] `eth_usdc.csv:3-4`, `console_report.txt:6-7` · [3] `console_report.txt:29-31` and `:35` · [4] `console_report.txt:32-33` · [5] `console_report.txt:34` · [6] `alternative_start.csv` · [7] `msci_world.csv` · [8] `fee_check/console_output.txt:17` · [9] `lp_backtest_stats.csv:2` and `fee_check/A4_run_v2/lp_backtest_stats.csv:2`
