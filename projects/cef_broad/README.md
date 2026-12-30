# Closed-end funds, broad test: code and results

Summary of the findings: [fact sheet](../../factsheets/cef_broad.md).

## Data sources

All fund data comes from [CEFConnect](https://www.cefconnect.com), downloaded in early September 2026.

| Data | File |
|---|---|
| List of all funds | `cef_universe.csv`, columns `Ticker`, `Name` |
| Prices, fund values and discounts per day | `cef_price_data/<TICKER>.csv`, columns `DataDate`, `NAVData`, `Data` (price), `DiscountData` (percent) |
| Distributions | `cef_distribution_data/<TICKER>.csv`, columns used: `TotDiv`, `ExDivDateDisplay` |

The T-bill rate, the S&P 500 and the MSCI World are read from `../adx/recalculation/raw_data/`. Run the ADX recalculation first.

## Order

Run in this folder:

1. `check_cef_data_quality.py`
2. `build_cef_total_return_panel.py`
3. `cef_broad_mean_reversion_test.py`, the first test
4. `cef_portfolio_backtest.py`, the first version of the portfolio
5. `cef_broad_recalculation.py` produces the final numbers

## What cannot be fully reproduced

- **Fund list:** A new download contains the funds that exist then, not those of September 2026.
- **Download:** The download scripts are not included. The interface they used is no longer open.

## Changes from the original scripts

Comments, output, file names and column names were translated from German. The calculations are unchanged. `cef_broad_recalculation.py` is new.
