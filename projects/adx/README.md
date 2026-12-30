# ADX: code and results

Summary of the findings: [fact sheet](../../factsheets/adx.md).

## Data sources

| Data | Source | File |
|---|---|---|
| Share price, fund value, discount | [CEFConnect](https://www.cefconnect.com), pricing history of ADX, copied by hand | `ADX.csv`, separator `;`, columns `Date`, `Share Price`, `NAV`, `Premium / Discount` |
| Distributions from 2015 | CEFConnect, distribution history of ADX | `cef_distribution_data/ADX.csv`, columns used: `TotDiv`, `ExDivDateDisplay` |
| Daily prices and distributions | Yahoo Finance, loaded by the script | `distributions/raw_data/ADX_yfinance_daily.csv` |
| Annual distributions 1990 to 2025 | SEC reports of the fund (N-CSR 2004, 2009, 2014) and Adams Funds fact sheets of 2022-03-31 and 2025-12-31, copied by hand | `distributions/raw_data/issuer_annual_totals.csv`, columns `year`, `total_per_share`, `source`. The values are printed in `distributions/results/distribution_report.txt`, column `issuer`. |
| 3-month T-bill rate | [FRED, DTB3](https://fred.stlouisfed.org/series/DTB3), loaded by the script | `recalculation/raw_data/DTB3.csv` |
| S&P 500 Total Return | [Yahoo Finance, ^SP500TR](https://finance.yahoo.com/quote/%5ESP500TR), loaded by the script | `recalculation/raw_data/sp500_total_return.csv` |
| MSCI World, Net Total Return, USD | [Curvo](https://curvo.eu/backtest/en/market-index/msci-world?currency=usd), loaded by the script and checked against MSCI's annual figures | `recalculation/raw_data/msci_world_net_usd.csv` |

## Order

Run in this folder:

1. `adx_mean_reversion_test.py` builds the monthly series
2. `adx_discount_portfolio_backtest.py`, the first version of the test (optional)
3. `distributions/adx_distribution_series.py`
4. `recalculation/adx_recalculation.py` produces the final numbers

## What cannot be fully reproduced

- Two scripts from the first round, which varied the parameters, are lost. No number in the fact sheet comes from them.
- Three intermediate scripts are not included. `adx_recalculation.py` covers the parts used in the fact sheet. With 0% on cash, it gives the same key figures as they did, except for the crisis drawdown, see the fact sheet.
- `adx_mean_reversion_test.py` works with prices that still contain the split error. Its correlations are not used.

## Changes from the original scripts

Comments, output, file names, column names and a few variable names were translated from German. The calculations are unchanged. `adx_recalculation.py` is new.
