# ADX: buying a fund only when it is cheap

**Status:** Good entry points until 2007, no clear advantage since 2012. (2026-11-16, recalculated 2026-12-30)

**Question:** Is it better to buy the US fund ADX only when it trades unusually far below the value of its shares?

**Data and source:** Share price and fund value from CEFConnect. Distributions from Yahoo Finance and CEFConnect, checked against SEC reports and the issuer's fact sheets. January 1993 to July 2026, monthly.

**Method:** Buy when the discount is in the lowest 10% or 20% of the previous 36 months, then hold for 13 months. The rules are compared with buy and hold, with a fixed share (always invested with the same average share as the signal) and with 10,000 random placements of the same holding phases.

**Result, whole period**

| | Return per year | Largest drawdown | Sharpe ratio | Source |
|---|---|---|---|---|
| 10% rule, cash earns 0% | 9.6% | −35.4% | 0.66 | [1] |
| Fixed share 56%, cash earns 0% | 6.1% | −33.7% | 0.43 | [1] |
| 10% rule, cash in T-bills | **10.6%** | −33.4% | 0.74 | [2] |
| Fixed share 56%, cash in T-bills | 7.3% | −31.6% | 0.56 | [2] |
| 20% rule, cash earns 0% | 9.8% | −48.6% | 0.61 | [3] |
| Fixed share 69%, cash earns 0% | 7.5% | −39.9% | 0.48 | [3] |
| 20% rule, cash in T-bills | **10.5%** | −48.6% | 0.66 | [4] |
| Fixed share 69%, cash in T-bills | 8.3% | −38.6% | 0.56 | [4] |
| ADX, buy and hold | 10.5% | −52.9% | 0.56 | [5] |

**Result by period, cash in T-bills** (return per year / largest drawdown / Sharpe ratio)

| | 1993 to 2007 | 2008 to 2011 | 2012 to July 2026 |
|---|---|---|---|
| 10% rule | 13.1% / −7.7% / 0.94 | 0.6% / −33.4% / 0.09 | 10.9% / −12.0% / 0.88 |
| Fixed share 56% | 6.9% / −31.6% / 0.37 | −1.3% / −30.0% / −0.08 | 10.3% / −13.8% / 1.02 |
| 20% rule | 13.0% / −18.3% / 0.80 | −0.8% / −48.6% / 0.03 | 11.3% / −12.8% / 0.88 |
| Fixed share 69% | 7.4% / −38.6% / 0.37 | −1.9% / −36.0% / −0.08 | 12.2% / −17.0% / 1.02 |
| ADX, buy and hold | 8.6% / −52.9% / 0.37 | −3.6% / −48.6% / −0.08 | **16.8%** / −24.3% / 1.02 |

**Time invested**

| | Whole period | 1993 to 2007 | 2008 to 2011 | 2012 to July 2026 |
|---|---|---|---|---|
| 10% rule | 56% | 66% | 46% | 50% |
| 20% rule | 69% | 75% | 83% | 59% |

The fixed share is the average over the whole period, so within a single period it can differ from the time the rule was invested [16].

The period table with 0% on cash is in [6]. It leads to the same conclusion.

**Compared with the market** (return per year / largest drawdown / Sharpe ratio)

| | Since 1993 | Since 2012 |
|---|---|---|
| 10% rule, cash in T-bills | 10.6% / −33.4% / 0.74 | 10.9% / −12.0% / 0.88 |
| 20% rule, cash in T-bills | 10.5% / −48.6% / 0.66 | 11.3% / −12.8% / 0.88 |
| **S&P 500**, the fair comparison | 10.9% / −50.9% / 0.61 | 15.1% / −23.9% / 0.96 |
| **MSCI World**, the yardstick of my main question | 8.9% / −54.0% / 0.48 | 12.1% / −25.4% / 0.78 |

- **S&P 500:** ADX holds US shares, so this index shows whether the rule adds anything. Since 1993, both rules returned slightly less than the index, with a better Sharpe ratio. Since 2012, they were clearly behind on return and slightly behind on the Sharpe ratio.
- **MSCI World:** This project asks whether a small account can beat it. Since 1993, both rules did. A large part of that comes from US shares doing better than the rest of the world, not from the rule. Since 2012, both rules returned less than the MSCI World.

ADX itself beat the S&P 500 since 2012 (16.8% against 15.1%). About 1.2 points a year of that come from the discount shrinking from 16.5% to 0.9% [15]. With the discount almost gone, that is unlikely to repeat.

**Compared with chance:** share of random placements with a lower return, cash in T-bills

| | 1993 to 2007 | 2012 to July 2026 |
|---|---|---|
| 10% rule | 98% | 90% |
| 20% rule | 97% | 80% |

At 95% or more, I count the signal as useful. It passes until 2007 and fails since 2012 [7].

**Execution:** The test buys at the same closing price that gives the signal, which is not possible in practice. Buying on the next trading day changes little: 10.5% instead of 10.6% for the 10% rule, 10.5% for the 20% rule [8].

**Why ADX?** The discounts of closed-end funds came up as an idea where small investors may have an advantage. Why exactly this fund was chosen is not documented. There is no sign that other funds were tested first. The broad test over 283 funds came two weeks later and has [its own page](cef_broad.md). The 10% rule was added after the 20% rule had been seen, on the same data.

**Mistakes along the way**
- The first version assumed distributions of 7% a year. The real average is 8.15% [9]. The first conclusion, that the rule mainly reduces losses, was wrong: a fixed share fell less.
- Three silent data errors: Yahoo misses most of five year-end distributions (2021: $0.07 instead of $2.83 [10]), 40 months of prices were not adjusted for a split, and one month is missing.
- Cash earned 0%. With T-bills, both rules gain 0.7 to 1.0 points a year.
- The crisis drawdown was too small. It ignored the loss in the first month, January 2008. Correct is −48.6% instead of −44.6% for buy and hold and the 20% rule [11].
- The holding period was described as 12 months. The code holds for 13.

**Limits**
- One fund, chosen with hindsight: it has existed since 1929.
- Only 7 to 8 entries in 33 years [12]. One close call matters: in November 2007 the 20% rule bought by a margin of 0.02 points and was then invested through the whole crash [13].
- No costs, no taxes, no data held back for a final test.

**How the numbers are defined**
- Sharpe ratio = return above T-bills divided by volatility, annualized. Drawdowns use month-end values.
- T-bills: 3-month rate, [FRED DTB3](https://fred.stlouisfed.org/series/DTB3).
- **S&P 500:** Total Return, dividends reinvested before taxes, from [Yahoo Finance](https://finance.yahoo.com/quote/%5ESP500TR). All 33 annual returns from 1993 to 2025 match [Slickcharts](https://www.slickcharts.com/sp500/returns).
- **MSCI World:** Net Total Return in USD, after withholding tax on dividends, month-end values from [Curvo](https://curvo.eu/backtest/en/market-index/msci-world?currency=usd). They match MSCI's official annual returns for all 25 years from 2001 to 2025 [14] ([fact sheet 2026](https://www.msci.com/documents/10199/255599/msci-world-index-usd-net.pdf), [fact sheet 2015](https://www.msci.com/documents/1296102/1636401/ACWI+factsheet/d5d4e6b0-3957-4938-a4aa-dbc956ae93af)). I found no official figures for 1993 to 2000.

**Sources** (in `projects/adx/recalculation/results/` unless stated otherwise)
[1] `key_figures.csv:2-3` · [2] `key_figures.csv:14-15` · [3] `key_figures.csv:26-27` · [4] `key_figures.csv:38-39` · [5] `key_figures.csv:50`; S&P 500 and MSCI World: `:51-52` and `:63-64` · [6] `key_figures.csv`, column `cash` · [7] `random_comparison.csv`, column `return_per_year_percentile` · [8] `execution.csv:10` and `:30` · [9] `projects/adx/distributions/results/distribution_report.txt:159` · [10] same file, line 68 · [11] `key_figures.csv:32` and `:58`, columns `max_drawdown` and `max_drawdown_old` · [12] `signal_details.csv` · [13] `console_report.txt:120` · [14] `msci_check.csv` · [15] `console_report.txt:121` · [16] `key_figures.csv`, column `share_invested`
