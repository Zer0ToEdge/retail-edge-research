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

None.
