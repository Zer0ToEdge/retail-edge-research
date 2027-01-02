# Uniswap: is it worth providing liquidity?

**Status:** Only as an add-on for tokens held anyway. Not a standalone strategy. (2026-11-11, recalculated 2026-12-28 and 2027-01-02)

**Question:** Does a liquidity position over the full price range return more than simply holding both tokens?

**Data and source:** Fees from the Ethereum blockchain, prices from the Binance archive. 17 token pairs on Ethereum, 2.0 to 4.6 years each [1].

**Method:** The pool selection was fixed before the calculation. Fees come from the v2 pool, because all liquidity there covers the full range. Since 2025-12-27, liquidity providers in v2 keep 0.25% instead of 0.30%; this protocol fee is included. Fees include money that traders leave in the pool: some take out less than the pool allows, and the rest belongs to the liquidity providers. The loss from price divergence is calculated exactly. Benchmark: holding 50/50.

**Result**

| | Value | Source |
|---|---|---|
| ETH/USDC, 2022-03-27 to 2026-07-31 | **+12.0%** (2.7% per year), holding −21.7% | [2] |
| ETH/USDC, largest drawdown | −44.5%, holding −40.2% | [2] |
| Pairs where providing liquidity was better | 15 of 17 | [3] |
| Median excess over the whole period | +21.9 percentage points | [3] |
| The same without each pair's best day | +19.3 percentage points, 14 of 17 | [3] |
| The same with the typical instead of the daily fee | +9.6 percentage points, 11 of 17 | [3] |
| USDC/USDT, the only pair with almost no price risk | +9.3% vs. +2.2% in 3.6 years | [4] |

For 2 of 17 pairs, the fees were not enough to offset the divergence loss [3].

**A few days matter a lot.** For COMP, one day (2025-10-10) brought 45% of all fees, for CRV one day (2023-07-30) brought 38%. Most of that was money left in the pool, not trading fees [5] [6]. Without that day, the excess falls from +18 to +4 points for COMP and from +22 to +6 points for CRV [4].

**Compared with the MSCI World** (Net Total Return, USD)

| Period | Liquidity position, per year | MSCI World, per year |
|---|---|---|
| 2022-03-27 to 2026-07-31 | ETH/USDC 2.7% | about 12.9% |
| 2023-03-11 to 2026-10-31 | ETH/USDC 15.5% | about 19.7% |

The MSCI values are a calculated approximation, not official figures: annual net returns from the [MSCI factsheet](https://www.msci.com/documents/10199/255599/msci-world-index-usd-net.pdf), partial years from the [price index on Yahoo Finance](https://finance.yahoo.com/quote/%5E990100-USD-STRD) plus estimated dividends. Cross-check with two ETFs: URTH 13.0% and 20.0%, IWDA 12.9% and 19.4% [7].

**Start date:** ETH/USDC and USDC/USDT start on 2023-03-11 in the comparison of the 17 pairs. USDC closed at $0.96 that day. Starting on 2023-04-01 instead, the excess falls from +40.2 to +36.2 points for ETH/USDC (11.6% per year, MSCI World about 18.4%) and from +7.1 to +6.5 points for USDC/USDT [4] [7].

**Mistakes along the way**
- The first version used the fee rate of the v3 pool. At the median, that rate was too high by a factor of 3.6 [8], because capital there is concentrated in narrow ranges. For ETH/USDC, the correction reduced the result from +179.7% to +10.6% [9].
- The +10.6% was still too high. It ignored the protocol fee, because DefiLlama's data used the full 0.30% until its [fix of 2026-11-17](https://github.com/DefiLlama/yield-server/commit/834760d37fb3c7285f4810396ae6944fb466e740). Our data is from 2026-11-11. Corrected result: +10.0%.
- **DefiLlama's fees have outliers and gaps.** On normal days they match the blockchain almost exactly. On 2023-03-08, however, they show a fee of 142% for COMP in one day. The 10 swaps of that day add up to 0.013%. Other days were missing or far too low. With fees from the blockchain, COMP's total fees fall from 286% to 81% and AAVE's from 81% to 32%, while ETH/USDC rises from +10.0% to +12.0%. The published 14 of 17 pairs and +24.1 points become 15 of 17 and +21.9 points [3] [4]. The blockchain fees were checked against single swaps: on 60 of 60 new random days, they match within 2%. All checks, including the limits that were not met, are in the [rules](../projects/uniswap/historical_pools/RULES.md).

**Limits**
- For most pairs, the position was down 67 to 82% at some point [3].
- How much money a pool can absorb was not determined.
- Pools that no longer exist are missing. 14 of the 17 pairs are against ETH.
- Transaction costs and taxes are not included.
- Two results are close: WBTC/USDC was better by only 1.7 points, and worse without its best day. WBTC/WETH was worse by 1.2 points [4].

**Sources** (in `projects/uniswap/`)
[1] `cross_section/results/F2_full_range_vs_hold.csv`, column `years` · [2] `onchain_fees/results/eth_usdc.csv` · [3] `onchain_fees/results/console_report.txt:49-56` · [4] `onchain_fees/results/pairs.csv` and `alternative_start.csv` · [5] `onchain_fees/results/pairs.csv`, column `share_best_day` · [6] `historical_pools/results/check_C_explained.csv` · [7] `protocol_fee/results/msci_world.csv` · [8] `fee_check/console_output.txt:17` · [9] `lp_backtest_stats.csv:2` and `fee_check/A4_run_v2/lp_backtest_stats.csv:2`
