# Uniswap v2: the 100 largest pools of March 2022

**Status:** Final, 2027-01-01. Written before any calculation. Any later change is listed at the end with date and reason.

**Question:** My first test used 17 token pairs that still exist today. Does providing liquidity still beat holding when pools that later died are included?

## What I already know

These rules are not written blind.

- **The 17 pairs of today:** providing liquidity was better than holding in 14 of 17, by 24.1 percentage points at the median. At least some of them will be in the new list.
- **Same period, ETH/USDC:** +10.0% against −21.7% for holding (2022-03-27 to 2026-07-31).
- **Same period, MSCI World:** about 12.9% a year.
- While checking whether this test is possible, I looked up 67,640 existing pools on the start date, the prices of five tokens on three dates, and the supply of large stablecoins. I haven't seen a ranking of the pools or any result.

## 1. Selection

- **Time:** Ethereum block 14464915, the last one before 2022-03-27 00:00 UTC.
- **Candidates:** every pool created by the Uniswap v2 factory `0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f` up to that block.
- **Size (TVL):** the ETH or dollar side of the pool times two, in US dollars.
- **Selected:** the 100 pools with the highest TVL. Pools without an ETH or dollar side can't be selected.
- **Addresses only:** ETH, dollar coins and all other tokens are identified by their contract address, never by name or symbol. A fake token called "WETH" or "USDC" doesn't count.
- **If both sides qualify:** ETH counts first, otherwise the coin that comes first in the list below.

**ETH side:** WETH `0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2`

**Dollar side:** every dollar stablecoin with a supply of at least 100 million on Ethereum at that block. This includes coins that failed later. Leaving them out would use knowledge from after the start date. They count at their market price, not at $1.

| Coin | Address | Supply, million |
|---|---|---|
| USDC | `0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48` | 46,531 |
| USDT | `0xdac17f958d2ee523a2206206994597c13d831ec7` | 39,817 |
| BUSD | `0x4fabb145d64652a948d72533023f6e7a623c7c53` | 17,566 |
| DAI | `0x6b175474e89094c44da98b954eedeac495271d0f` | 9,242 |
| FRAX | `0x853d955acef822db058eb8505911ed77f175b99e` | 2,792 |
| MIM | `0x99d8a9c45b2eca8864373a26d1459e3dff1e17f3` | 2,785 |
| TUSD | `0x0000000000085d4780b73119b644ae5ecd22b376` | 1,097 |
| USDP | `0x8e870d67f660d95d5be530380d0ec0bd388289e1` | 962 |
| UST (Wormhole) | `0xa693B19d2931d498c5B318dF961919BB4aee87a5` | 698 |
| FEI | `0x956f47f50a910163d8bf957cf5846d573e7f87ca` | 560 |
| LUSD | `0x5f98805a4e8be255a32880fdec7f6728c6568ba0` | 469 |
| UST (Shuttle) | `0xa47c8bf37f92aBed4A126BDA807A7b7498661acD` | 366 |
| HUSD | `0xdf574c24545e5ffecb9a659c229253d4111d87e1` | 282 |
| GUSD | `0x056fd409e1d7a124bd7017459dfea2f387b6d5cd` | 213 |
| alUSD | `0xbc6da0fe9ad5f3b0d58160288917aa56653660e9` | 193 |
| USDN | `0x674C6Ad92Fd080e4004b2312b45f796a192D27a0` | 158 |
| OUSD | `0x2a8e1e676ec238d8a992307b495b45b3feaa5e86` | 144 |
| sUSD | `0x57ab1ec28d129707052df4df418d58a2d46d5f51` | 104 |

The candidates for this table come from DefiLlama's stablecoin list, the supply from the token contracts.

## 2. Excluded and marked pools

**Excluded: rebase tokens.** These change balances by themselves, so the formula doesn't work. A pool is excluded if its token balance changes by more than 0.01% without a matching transfer. Excluded pools are listed with their addresses and **not replaced**. The result then covers fewer than 100 pools.

**Kept, but marked: tokens with a transfer fee.** They stay in the main result. Many of them were short-lived, and leaving them out would probably make the result look better than it was. A token is marked if, at the median of purchases or of sales, at least 0.1% of the tokens sent do not arrive.

Both tests use only the 30 days before the start block, and up to 200 of the latest swaps per pool. Pools with fewer than 5 swaps in that time can't be tested. They stay in and are marked as not tested.

## 3. Calculation

- **Period:** 2022-03-27 00:00 UTC to 2026-07-31 24:00 UTC (block 25656292). One value per day, at the last block before 00:00 UTC.
- **Position:** so small that it doesn't move the pool. Opened at the start, closed at the end, nothing in between.
- **Not included:** gas, taxes, and transfer fees of tokens when opening and closing the position (see section 8).

With the pool's reserves, its number of shares *S* and the protocol's uncollected shares *m*:

| | Formula |
|---|---|
| Value of the position | TVL / (*S* + *m*), relative to the start |
| Fees earned | growth of √(reserve 0 × reserve 1) / (*S* + *m*) |
| Holding | half the starting value in each token, never changed |
| Excess | return of the position minus return of holding, in percentage points |

- **Token price:** the exchange rate in the pool itself.
- **ETH and stablecoins in dollars:** DefiLlama, closest price within 12 hours. A missing price is filled with the last one before it and counted.
- **Protocol fee:** switched on at block 24106378 (2025-12-27). *m* follows the formula of the pool contract (`_mintFee`) and is read from the blockchain. A pool pays nothing until someone adds or removes liquidity for the first time after the switch. This is more exact than the flat 5/6 used for the 17 pairs.
- **Almost empty pools:** once the ETH or dollar side stays below $100 until the end, the position and the token keep their last value from before that.

## 4. Main result

All selected pools except those with rebase tokens. Pools with transfer fees and with suspected fraud are included.

1. Share of pools in which providing liquidity was better than holding
2. Median excess
3. Return of a basket: the same amount in every pool at the start, no rebalancing. Total and per year.

The same basket is calculated for holding.

**How it is decided, fixed in advance**

- **Liquidity beats holding** is confirmed if more than 50% of the pools were better than holding **and** the median excess is above zero. Otherwise it is not confirmed.
- **Main question of the project:** the basket of all pools has to return more per year than the MSCI World (Net Total Return, USD) in the same period. If it only does so because of the pool that contributed most, I will say so in the same sentence.
- **Only the main result decides.** All additional versions are shown, but don't change the verdict.

Always shown next to it: largest drawdown of the basket, the pool that contributed most, and the basket without that pool.

## 5. Dead pools

- **Dead pool:** on 2026-07-31 the TVL is below $10,000, or the reserves have not changed for 30 days.
- **Worthless token:** its price in dollars fell by at least 99% since the start.

Both numbers are reported. They are different things: a pool can die because its liquidity moved elsewhere while the token does well. Neither changes the main result.

## 6. Additional versions

All of them are shown. None of them changes the verdict.

1. **Without suspected fraud. Chosen with hindsight,** because it uses what happened later. A pool is removed if one of these applies:
   - *Selling looks blocked:* for 30 days in a row the token price does not fall on any day, although it changes on at least 10 of them.
   - *Tokens printed:* the token supply grows at least tenfold, and the price falls by at least 90% within 30 days.
   - *Liquidity pulled:* at least 90% of the pool's shares are withdrawn within one day, and the price falls by at least 90% within 30 days.

   This marks suspicious patterns. It doesn't prove fraud.
2. **Worthless at the end:** in dead pools, the token that isn't ETH or a dollar coin counts as zero at the end. This applies to the position in the pool and to holding in the same way. The token probably couldn't have been sold.
3. **Without transfer-fee tokens:** only pools whose tokens are not marked in section 2.

## 7. Check before the calculation

The formula is first tested on the 17 known pairs, with the same start and end dates as before.

The pool addresses of the 17 pairs come from the token addresses and the Uniswap factory.

**Check A, against single swaps:** 3 pairs (USDC/WETH, COMP/WETH, SHIB/WETH), 5 random days each, random seed 20270101. The daily fee from the formula must match 0.30% of all swaps of that day. Allowed difference: 2% of the fee. Only days before the protocol fee.

**Check B, against DefiLlama:** total fees over the whole period, on days for which DefiLlama has a value, without the protocol fee on both sides.

- Median difference of the 17 pairs: at most 5% of the fees
- Each single pair: at most 15% of the fees

**If a pair is outside the limit:** the days with the largest differences are counted swap by swap as in check A. If the swaps confirm the formula, the difference is explained by the DefiLlama data and documented. Otherwise the test stops.

## 8. Known limits

- One start date, close to high crypto prices. Another date can give another result.
- Most pools contain ETH, so the 100 results are not independent.
- Largest pools only. Nothing follows for small ones.
- **Transfer fees of tokens are missing when the position is opened and closed.** With such tokens, a liquidity provider pays them on the way into the pool and out of it. Someone who simply holds doesn't. This makes the result for liquidity look **too good**.
- The pool price of a token that can't be sold isn't real.
- Tokens given to a pool without a trade count as fees.
- Backward-looking. Nobody would have held all these pools.

## Changes after publication

None until 2027-01-01.

### 2027-01-02: result of the check in section 7

The 100 pools have not been calculated.

- **Check A passed:** all 15 random days within 2%, largest difference 1.6%.
- **Check B failed:** the median difference to DefiLlama is 7.8%, the limit was 5%. Five pairs are above the limit of 15%: AAVE/WETH (−57.0%), COMP/WETH (−56.8%), MATIC/WETH (−23.0%), USDC/USDT (+21.0%) and WBTC/USDC (+16.0%).
- **Swap count of the days with the largest differences:** 34 of 51 days within 2%. On the other 17 days, the formula shows more than the 0.30% fee. Strictly by section 7, the test had to stop here, and it did.

**Explanation**

1. DefiLlama has outliers and gaps. On normal days both sources agree: the median daily ratio is between 0.99 and 1.00 for every pair. On 2023-03-08, DefiLlama shows a fee of 142% for COMP/WETH in one day. The 10 swaps of that day add up to 0.013%.
2. Some traders take out less than the pool allows. The rest stays in the pool and belongs to the liquidity providers. I call it **money left in the pool**.

**Breakdown test, added afterwards:** each change of the reserves on the 17 days was split into the 0.30% fee and money left in the pool. Together they match the formula on all 17 days. This test was written after the differences were known, so it isn't independent evidence.

### 2027-01-02: additional test, fixed before it was run

**Reason:** the breakdown test was written afterwards and only covers unusual days.

- **60 new random days:** 15 each for AAVE/WETH, COMP/WETH and WETH/CRV. The other 15 come from the other 14 pairs, one for each pair and one more from a randomly chosen pair.
- **Random seed:** 20270102. Only days within the known periods and before the protocol fee, as in check A.
- **Not allowed:** days that were already counted. A day without any swap can't be tested and is replaced by the next random day.
- **A day matches** if the 0.30% fee plus the money left in the pool differs from the formula by at most 2% of the formula.
- **Passed** if at least 57 of 60 days match. Otherwise the work stops and the result is reported.
- **What this test can't show:** money left in the pool is measured as what remains of a swap after the fee. The test therefore shows that nothing outside of swaps distorts the formula and that the data is complete. It doesn't show why traders leave money behind.

### 2027-01-02: clarification and one more version

- **"Fees" in this file include money left in the pool.** The formula in section 3 always counted it. The calculation doesn't change.
- **New additional version 4, without the best day:** for each pool, the day with the highest fees counts as a day without fees. Reason: for COMP/WETH and WETH/CRV, one day made up more than a quarter of all fees. Like all additional versions, it doesn't change the verdict.

### 2027-01-02: result of the additional test

**Passed:** 60 of 60 days match, 57 were needed. The differences are only rounding.

The more useful result, because it doesn't depend on how money left in the pool is measured: on all 60 random days, the 0.30% fee alone already matches the formula within 2%. Money left in the pool made up 0.06% of the fees on these days. It matters only on rare, extreme days.

### 2027-01-02: what I know now

The 17 pairs were recalculated with fees from the blockchain before the 100 pools. Providing liquidity was better in 15 of 17, by 21.9 points at the median. ETH/USDC made +12.0% in the main period. These numbers replace the ones at the top of this file.

### 2027-01-02: details fixed in the script, before the first result

Sections 1 to 6 leave some details open. They were fixed in `pools_2_tokens.py` and `pools_4_calculate.py` before the first result:

- **Tokens printed:** the supply is at least ten times the lowest supply of the 30 days before. The fall in price is measured against the last day before the jump.
- **Liquidity pulled:** the fall in price is measured against the day before the withdrawal.
- **Selling looks blocked:** uses the exchange rate in the pool.
- **Dead pools:** "not changed for 30 days" means identical reserves on the last 31 daily values.
- **Worthless at the end:** a token that is itself on the list of dollar coins keeps its value.
- **Rebase test:** measured over the 30 days, or since the pool was created, relative to the larger of the two balances.

### 2027-01-02: token test corrected, before the first result

The first version of `pools_2_tokens.py` measured the rebase rule wrongly. With a transfer fee, less arrives than was sent, and the script took this for a balance that changes by itself. That would have excluded tokens only because of their fee. Now everything that enters and leaves is checked against the pool's own events.

- **Effect:** APOLLO/WETH is no longer excluded, MRI/WETH is. The number of excluded pools stays at 11.
- **Rule:** unchanged. Only the measurement was corrected.

### 2027-01-02: result

**Excluded for rebase, 11 pools, not replaced:**

| Pool | Address | Also has a transfer fee |
|---|---|---|
| SHINJA/WETH | `0x63b61e73d3fa1fb96d51ce457cabe89fffa7a1f1` | yes |
| TERA/WETH | `0x2b788a7b1a0ee0da8cb1d2769825198d9c95d19d` | yes |
| SAITAMA/WETH | `0x9cbfb60a09a9a33a10312da0f39977cbdb7fde23` | yes |
| 10SET/WETH | `0x5f6fbe81171d0f52cc58d6a2ac6ee1a9e52d18d2` | yes |
| ShibDoge/WETH | `0x3016a43b482d0480460f6625115bd372fe90c6bf` | yes |
| BigSB/USDC | `0x149148acc3b06b8cc73af3a10e84189243a35925` | yes |
| AMPL/WETH | `0xc5be99a02c6857f9eac67bbce58df5572498f40c` | no |
| FEG/WETH | `0x854373387e41371ac6e307a1f29603c6fa10d872` | yes |
| VOLT/WETH | `0xfe796ba940256e65048d1e6b52ec8755067c7145` | yes |
| PEEPS/WETH | `0x6cbcd84abcfbb411426dc21a621fe9a68b985bf4` | yes |
| MRI/WETH | `0xaae64809138f576b0b50f1d898dd99055327c2d3` | yes |

**Main result, 89 pools**

| | Result | Needed |
|---|---|---|
| Better than holding | 19 of 89 (21.3%) | more than 50% |
| Median excess | −16.0 points | above 0 |
| Basket, per year | −22.6% | more than 12.9% (MSCI World) |

- **Liquidity beats holding: not confirmed.**
- **Basket beats the MSCI World: no.** Strongest pool: TEMPLE/FRAX with +143%. Without it, the basket returned −24.0% per year.
- **Dead pools:** 33 of 89. **Worthless tokens:** 39. Both: 19.
- **A pool without trades:** "USD"/WETH had no swap in the 30 days before the start and couldn't be tested. It counts as better, although its difference to holding is practically zero.
- All additional versions are in `results/versions.csv`. None of them would change the verdict.

**Calculated afterwards, with hindsight. Not part of the rules:**

- The exclusion hit almost only tokens with a transfer fee, 10 of 11, although section 2 says that such tokens should stay. They met the rebase rule because their balance also changes by itself. With all 100 pools, 20 of 100 were better than holding, with a median excess of −18.9 points.
- 7 of the earlier 17 pairs are among the 89 pools. All 7 beat holding. Of the other 82, 12 did.
- After the first run, the label of the best day was corrected by one day. No result changed.
