# Uniswap: is it worth providing liquidity?

**Status:** Not confirmed: beat holding in only 19 of 89 pools from March 2022. (2026-11-11, last recalculated 2027-01-02)

**Question:** Does a liquidity position over the full price range return more than simply holding both tokens?

## Main test: the largest pools of March 2022

My first test used 17 pairs that still exist today. A reader on X suggested starting from a past date instead, so that pools that later died are included.

**Method:** The 100 largest Uniswap v2 pools on Ethereum on 2022-03-27, chosen only with what was known that day, held until 2026-07-31. 11 pools are excluded, 89 remain. The [rules](../projects/uniswap/historical_pools/RULES.md) were published before the calculation. Details fixed later, but before the first result, are listed there with their date. Reserves and fees come from the blockchain. Benchmark: holding both tokens 50/50.

| 89 pools | Result | Needed |
|---|---|---|
| Better than holding | **19 of 89 (21%)** | more than 50% |
| Median excess | **−16.0 percentage points** | above 0 |
| Same amount in every pool, per year | **−22.6%** | more than 12.9% (MSCI World) |

Holding the same tokens returned −16.5% per year. The largest drawdown was −71.9% with liquidity and −66.3% with holding [1].

**Why:** In 60 of 89 pools, the token lost at least 90%. A pool keeps exchanging into the falling token. Fees of 13% at the median didn't make up for that [2].

**Dead pools are not the only reason.** 33 of 89 pools were dead at the end of July 2026. But of the 56 living ones, only 15 were better than holding [3].

**Other versions** (fixed in advance, they don't change the verdict) [4]

| Version | Better than holding | Median excess |
|---|---|---|
| Without suspected fraud (chosen with hindsight) | 19 of 83 | −12.0 |
| Tokens in dead pools count as worthless | 18 of 89 | −17.3 |
| Without tokens that charge a transfer fee | 18 of 86 | −15.1 |
| Without the best day of each pool | 19 of 89 | −17.2 |

**What to know about these numbers**
- **The exclusion hit almost only tokens with a transfer fee,** although I wanted to keep those. 10 of the 11 excluded tokens charge one. They were excluded because their balance in the pool also changes by itself. With all 100 pools, it is 20 of 100 and −18.9 points. This was calculated afterwards [5].
- **One pool counts as "better" without a single trade in the 30 days before the start:** "USD"/WETH. Its difference to holding is practically zero [2].
- 13 pools depend on the stablecoin UST, which collapsed in May 2022. Without them, it is 17 of 76, also calculated afterwards [5].

## Earlier test: 17 pairs that survived

**This is a favorable selection.** These pairs still existed in November 2026 and were large enough to be picked then. 7 of them are also in the main test, and all 7 beat holding there. Of the other 82 pools, only 12 did [5].

**Method:** 17 pairs on Ethereum, 2.0 to 4.6 years each [6]. Fees from the blockchain, prices from the Binance archive. Since 2025-12-27, liquidity providers in v2 keep 0.25% instead of 0.30%; this protocol fee is included. Fees include money that traders leave in the pool: some take out less than the pool allows, and the rest belongs to the liquidity providers.

| | Value | Source |
|---|---|---|
| ETH/USDC, 2022-03-27 to 2026-07-31 | **+12.0%** (2.7% per year), holding −21.7% | [7] |
| ETH/USDC, largest drawdown | −44.5%, holding −40.2% | [7] |
| Pairs where providing liquidity was better | 15 of 17 | [8] |
| Median excess over the whole period | +21.9 percentage points | [8] |
| The same without each pair's best day | +19.3 percentage points, 14 of 17 | [8] |
| The same with the typical instead of the daily fee | +9.6 percentage points, 11 of 17 | [8] |
| USDC/USDT, the only pair with almost no price risk | +9.3% vs. +2.2% in 3.6 years | [9] |

For 2 of 17 pairs, the fees were not enough to offset the divergence loss [8].

**A few days matter a lot.** For COMP, one day (2025-10-10) brought 45% of all fees, for CRV one day (2023-07-30) brought 38%. Most of that was money left in the pool, not trading fees [10] [11]. Without that day, the excess falls from +18 to +4 points for COMP and from +22 to +6 points for CRV [9].

**Compared with the MSCI World, 17 pairs** (Net Total Return, USD)

| Period | Liquidity position, per year | MSCI World, per year |
|---|---|---|
| 2022-03-27 to 2026-07-31 | ETH/USDC 2.7% | about 12.9% |
| 2023-03-11 to 2026-10-31 | ETH/USDC 15.5% | about 19.7% |

The MSCI values are a calculated approximation, not official figures: annual net returns from the [MSCI factsheet](https://www.msci.com/documents/10199/255599/msci-world-index-usd-net.pdf), partial years from the [price index on Yahoo Finance](https://finance.yahoo.com/quote/%5E990100-USD-STRD) plus estimated dividends. Cross-check with two ETFs: URTH 13.0% and 20.0%, IWDA 12.9% and 19.4% [12].

**Start date:** ETH/USDC and USDC/USDT start on 2023-03-11 in the comparison of the 17 pairs. USDC closed at $0.96 that day. Starting on 2023-04-01 instead, the excess falls from +40.2 to +36.2 points for ETH/USDC (11.6% per year, MSCI World about 18.4%) and from +7.1 to +6.5 points for USDC/USDT [9] [12].

## Mistakes along the way
- **The selection.** Testing only pairs that exist today made liquidity look good. I concluded that it is useful as an add-on for tokens held anyway. For most pools of March 2022, even that was worse than just holding.
- The first version used the fee rate of the v3 pool. At the median, that rate was too high by a factor of 3.6 [13], because capital there is concentrated in narrow ranges. For ETH/USDC, the correction reduced the result from +179.7% to +10.6% [14].
- The +10.6% was still too high. It ignored the protocol fee, because DefiLlama's data used the full 0.30% until its [fix of 2026-11-17](https://github.com/DefiLlama/yield-server/commit/834760d37fb3c7285f4810396ae6944fb466e740). Our data is from 2026-11-11. Corrected result: +10.0%.
- **DefiLlama's fees have outliers and gaps.** On normal days they match the blockchain almost exactly. On 2023-03-08, however, they show a fee of 142% for COMP in one day. The 10 swaps of that day add up to 0.013%. Other days were missing or far too low. With fees from the blockchain, COMP's total fees fall from 286% to 81% and AAVE's from 81% to 32%, while ETH/USDC rises from +10.0% to +12.0%. The published 14 of 17 pairs and +24.1 points become 15 of 17 and +21.9 points [8] [9]. The blockchain fees were checked against single swaps: on 60 of 60 new random days, they match within 2%. All checks, including the limits that were not met, are in the [rules](../projects/uniswap/historical_pools/RULES.md).
- **The first test for excluded tokens was wrong.** It took transfer fees for balances that change by themselves. I corrected this before I had seen a result.

## Limits
- One start date, close to high crypto prices. Most pools contain ETH, so the results are not independent.
- Transfer fees when opening and closing a position are missing. This makes liquidity look too good.
- Prices in almost empty pools aren't reliable. 15 pools keep their last value from before they fell below $100 [3].
- Gas and taxes are not included. How much money a pool can absorb was not determined.
- Among the 17 pairs, two results are close: WBTC/USDC was better by only 1.7 points, and worse without its best day. WBTC/WETH was worse by 1.2 points [9].

**Sources** (in `projects/uniswap/`)
[1] `historical_pools/results/pools_report.txt:3-21` · [2] `historical_pools/results/pools.csv` and `token_tests.csv` · [3] `historical_pools/results/pools_report.txt:39-42` · [4] `historical_pools/results/versions.csv` · [5] `historical_pools/results/information.csv` · [6] `cross_section/results/F2_full_range_vs_hold.csv`, column `years` · [7] `onchain_fees/results/eth_usdc.csv` · [8] `onchain_fees/results/console_report.txt:49-56` · [9] `onchain_fees/results/pairs.csv` and `alternative_start.csv` · [10] `onchain_fees/results/pairs.csv`, column `share_best_day` · [11] `historical_pools/results/check_C_explained.csv` · [12] `protocol_fee/results/msci_world.csv` · [13] `fee_check/console_output.txt:17` · [14] `lp_backtest_stats.csv:2` and `fee_check/A4_run_v2/lp_backtest_stats.csv:2`
