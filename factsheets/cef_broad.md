# Closed-end fund discounts: 283 funds

**Status:** Dropped. After costs, the rule returned less than simply holding all funds. (2026-09-07, recalculated 2026-12-30)

**Question:** Does it pay to buy closed-end funds when they are cheap compared with their own past?

**Data and source:** Daily prices, fund values and distributions from CEFConnect. 360 funds listed, 283 used: at least 2,000 days of data and no gap above 20 days [1]. September 2014 to August 2026, results from March 2015.

**Method:** The discount of each fund is compared with its own average over the past 252 trading days and with all other funds on that day. Every 21 trading days, hold the funds between the 40th and 80th percentile (0 = cheapest) in equal parts. Benchmark: all 283 funds in equal parts. Estimated cost: 0.5% for one swap, meaning one sale plus one purchase.

**Result**

| March 2015 to August 2026 | Return per year | Largest drawdown | Sharpe ratio | Source |
|---|---|---|---|---|
| Rule, before costs | 7.8% | −35.4% | 0.52 | [2] |
| **Rule, after costs** | **5.4%** | −35.6% | 0.32 | [3] |
| All funds, no costs | 7.2% | −39.4% | 0.45 | [4] |

**Compared with the market**

| Same period | Return per year | Largest drawdown | Sharpe ratio | Source |
|---|---|---|---|---|
| S&P 500 | 14.0% | −33.8% | 0.71 | [5] |
| MSCI World | 11.2% | −25.4%, month-end values only | 0.66 | [6] |

The MSCI World is the yardstick of this project's main question, and the rule is far below it. For the rule itself, holding all funds is the fair comparison. The S&P 500 is not, because many of these funds hold bonds: at least 108 of 283, judging by their names [7].

On average, 38% of the portfolio is swapped each time, 12 times a year [8]. That costs more than the rule gains. The result doesn't depend on the day of the swap: with all 21 possible days, the rule made 4.8% to 5.5% after costs, all funds 7.1% [9]. It was behind in both halves of the period [10].

**Mistakes along the way**
- Costs were charged twice, once for the fund sold and once for the fund bought. That alone lowered the result by 2.4 points a year. With all corrections, it is 5.4% instead of 2.3% [11]. The conclusion stays the same.
- The first version also credited each fund with the return of the signal day itself, which was already over. Now the funds are bought on the next trading day.
- The rule was built on a misleading comparison. The first test mixed all days and all funds, so it compared good and bad market phases as well as cheap and expensive funds.

**Untested observation, found afterwards:** When funds are compared only within the same day, the cheapest fifth did best in this data [12]. I noticed this after seeing the results. It was not planned, not tested on other data, and closed funds are missing. It is not a result.

**Limits**
- **Closed and merged funds are missing.** The list contains only funds that existed at the download in September 2026, and the data of every fund used runs to the end [1]. Holding all funds probably looks different in reality. In which direction is not known.
- The range from 40 to 80% was chosen on the same data it was tested on.
- The cost of 0.5% is an estimate, not measured. Taxes are not included.
- 4 funds have no distribution data and count with their price return only [1].
- 49 of 3,084 days are left out because fewer than 100 funds reported, mostly holidays [1].

Sharpe ratio, T-bills, S&P 500 and MSCI World are defined as in the [ADX fact sheet](adx.md). Drawdowns use daily values unless stated otherwise.

**Sources** (in `projects/cef_broad/results/` unless stated otherwise)
[1] `console_report.txt:1-6` · [2] `key_figures.csv:11` · [3] `key_figures.csv:13` · [4] `key_figures.csv:14` · [5] `key_figures.csv:15` · [6] `console_report.txt:62` · [7] `console_report.txt:63` · [8] `console_report.txt:52` · [9] `console_report.txt:54` · [10] `key_figures.csv:26-27` and `:39-40` · [11] `key_figures.csv:3` and `:12-13`, original in `projects/cef_broad/cef_portfolio_stats.csv:3` · [12] `console_report.txt:60`
