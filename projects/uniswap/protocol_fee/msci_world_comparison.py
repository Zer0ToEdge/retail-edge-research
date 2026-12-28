#!/usr/bin/env python3
"""
msci_world_comparison.py

Approximates the MSCI World (Net Total Return, USD) for the periods used in
the Uniswap results. These are calculated values, not official MSCI figures.

METHOD
------
- Calendar years: official net returns from the MSCI factsheet of 2026-11-30
  https://www.msci.com/documents/10199/255599/msci-world-index-usd-net.pdf
- Within a year: MSCI World price index (Yahoo Finance, ^990100-USD-STRD) plus
  the net dividends of that year, spread evenly over the days. Net dividends =
  official net return minus price return.
- Cross-check: two MSCI World ETFs, URTH (dividends reinvested, Yahoo adjusted
  close) and IWDA (accumulating, London). Both include fund costs.
- If a date is not a trading day, the last value before it is used.

OUTPUT
------
  results/msci_world.csv
"""

from pathlib import Path

import pandas as pd
import requests

OUT = Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)
NET = {2022: -0.1814, 2023: 0.2379, 2024: 0.1867, 2025: 0.2109}
NET_2026_TO_NOV = 0.0741
PERIODS = [("2022-03-27", "2026-07-31"), ("2023-03-11", "2026-10-31"), ("2023-04-01", "2026-10-31")]


def yahoo(symbol, adjusted):
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
                     params={"period1": 1640000000, "period2": 1796200000, "interval": "1d"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
    r.raise_for_status()
    d = r.json()["chart"]["result"][0]
    ind = d["indicators"]
    v = ind["adjclose"][0]["adjclose"] if adjusted else ind["quote"][0]["close"]
    s = pd.Series(v, index=pd.to_datetime(d["timestamp"], unit="s").normalize()).dropna()
    return s[~s.index.duplicated()]


def main():
    px = yahoo("%5E990100-USD-STRD", False)
    etf = {"URTH": yahoo("URTH", True), "IWDA": yahoo("IWDA.L", True)}

    def at(s, day):
        return s[:day].iloc[-1]

    def level(day):
        """Net index level, end of 2021 = 1."""
        day = pd.Timestamp(day)
        lv = 1.0
        for y in range(2022, day.year):
            lv *= 1 + NET[y]
        base = at(px, f"{day.year - 1}-12-31")
        year_end = "2026-11-30" if day.year == 2026 else f"{day.year}-12-31"
        net = NET_2026_TO_NOV if day.year == 2026 else NET[day.year]
        dividends = net - (at(px, year_end) / base - 1)
        first = pd.Timestamp(f"{day.year - 1}-12-31")
        share = (day - first).days / (pd.Timestamp(year_end) - first).days
        return lv * (at(px, day) / base + dividends * share)

    rows = []
    for a, b in PERIODS:
        years = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
        values = {"MSCI World net (approximation)": level(b) / level(a),
                  **{k: at(s, b) / at(s, a) for k, s in etf.items()}}
        for k, v in values.items():
            rows.append({"start": a, "end": b, "series": k, "total_return": v - 1,
                         "return_per_year": v ** (1 / years) - 1})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "msci_world.csv", index=False)
    print(t.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
