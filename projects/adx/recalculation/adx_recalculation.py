#!/usr/bin/env python3
"""
adx_recalculation.py

Final numbers for the ADX fact sheet. New script; the trading rule is
unchanged from ../adx_discount_portfolio_backtest.py.

RULE
----
Signal at the end of month t: the discount is in the lowest 10% (or 20%) of
the previous 36 months. The position then earns the returns of months t+1 to
t+13. A new signal extends it. Otherwise the money is in cash.

WHAT IS CALCULATED
------------------
1. Signal, fixed share and buy and hold, for four periods. Two versions:
     A  cash earns 0% (as in the first tests)
     B  cash earns the 3-month US Treasury bill rate (FRED, DTB3)
   Fixed share: always invested with the average share of the signal over the
   whole period, reset every month.
2. MSCI World (net total return, USD) and S&P 500 (total return, before taxes
   on dividends) for the same periods.
3. Random comparison: the real investment phases are placed at random within
   the period. Same number, same lengths, same time in the market.
4. Execution: same close as the signal, next trading day, one month later.

CONVENTIONS
-----------
- Share prices from 1994-10 to 1998-01 are divided by 1.5, because the source
  did not adjust them for a split.
- February 2021 is missing in the source. The row for 2021-03 covers two
  months, including the distribution of February.
- sharpe_raw:    annualized mean / volatility of log returns, nothing deducted.
  sharpe_excess: the same with simple returns above the Treasury bill rate.
- max_drawdown is measured on month-end values. The starting value of the
  period counts as a possible high.
  max_drawdown_old leaves it out, as in the first tests.

INPUT
-----
  ../adx_premium_discount_monthly.csv
  ../distributions/results/adx_distribution_monthly.csv
  ../distributions/results/adx_distribution_events.csv
  ../distributions/raw_data/ADX_yfinance_daily.csv
  raw_data/DTB3.csv, raw_data/msci_world_net_usd.csv and
  raw_data/sp500_total_return.csv (downloaded if missing)

OUTPUT (results/)
  key_figures.csv, random_comparison.csv, execution.csv, signal_details.csv,
  msci_check.csv, console_report.txt
"""

from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
ADX = HERE.parent
RAW = HERE / "raw_data"
OUT = HERE / "results"
DIST = ADX / "distributions"

LOOKBACK, HOLDING = 36, 12
QUANTILES = [0.1, 0.2]
PERIODS = {"total": ("1993-01", "2026-07"), "until 2007": ("1993-01", "2007-12"),
           "crisis 2008-2011": ("2008-01", "2011-12"), "from 2012": ("2012-01", "2026-07")}
RUNS, SEED = 10_000, 20261230
# Official net returns, MSCI factsheets of 2015-03-31 (2001-2011) and 2026-11-30 (2012-2025)
MSCI_OFFICIAL = {2001: -16.82, 2002: -19.89, 2003: 33.11, 2004: 14.72, 2005: 9.49, 2006: 20.07,
                 2007: 9.04, 2008: -40.71, 2009: 29.99, 2010: 11.76, 2011: -5.54, 2012: 15.83,
                 2013: 26.68, 2014: 4.94, 2015: -0.87, 2016: 7.51, 2017: 22.40, 2018: -8.71,
                 2019: 27.67, 2020: 15.90, 2021: 21.82, 2022: -18.14, 2023: 23.79, 2024: 18.67,
                 2025: 21.09}
LOG = []


def log(s=""):
    print(s)
    LOG.append(str(s))


# ------------------------------------------------------------------ data
def load_tbill():
    path = RAW / "DTB3.csv"
    if not path.exists():
        r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": "DTB3"}, timeout=60)
        r.raise_for_status()
        path.write_bytes(r.content)
    d = pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
    d = pd.to_numeric(d, errors="coerce").dropna() / 100
    return 365 * d / (360 - 91 * d)                      # discount rate -> investment yield


def load_msci():
    """Month-end levels as shown in the chart on curvo.eu, checked against MSCI's annual figures."""
    path = RAW / "msci_world_net_usd.csv"
    if not path.exists():
        r = requests.get("https://curvo.eu/backtest/en/market-index/msci-world?currency=usd", timeout=60)
        r.raise_for_status()
        hits = {}                                        # the page has several curves, the first is the index
        for day, level in re.findall(r'\\"date\\":\\"(\d{4}-\d\d-\d\d)\\",\\"value\\":([\d.]+)', r.text):
            hits.setdefault(day, level)
        pd.Series(hits, name="level").rename_axis("date").to_csv(path)
    s = pd.read_csv(path, index_col=0, parse_dates=True)["level"].astype(float)
    s.index = s.index.to_period("M")
    return s.sort_index()


def load_sp500():
    """Daily closing levels of the S&P 500 Total Return index (Yahoo Finance, ^SP500TR)."""
    path = RAW / "sp500_total_return.csv"
    if not path.exists():
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/%5ESP500TR",
                         params={"period1": 567993600, "period2": 1788500000, "interval": "1d"},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        r.raise_for_status()
        d = r.json()["chart"]["result"][0]
        s = pd.Series(d["indicators"]["quote"][0]["close"], name="level",
                      index=pd.to_datetime(d["timestamp"], unit="s").normalize())
        s.dropna().rename_axis("date").to_csv(path)
    return pd.read_csv(path, index_col=0, parse_dates=True)["level"]


def load_adx():
    m = pd.read_csv(ADX / "adx_premium_discount_monthly.csv", parse_dates=["date"]).sort_values("date")
    m = m.reset_index(drop=True)
    fix = (m.date >= "1994-10") & (m.date <= "1998-01-28")
    m.loc[fix, "share_price"] /= 1.5
    m.loc[fix, "premium_discount"] = m.loc[fix, "share_price"] / m.loc[fix, "nav"] - 1
    m["month"] = m.date.dt.to_period("M")
    m["months"] = np.r_[1, [(b - a).n for a, b in zip(m.month[:-1], m.month[1:])]]
    d = pd.read_csv(DIST / "results" / "adx_distribution_monthly.csv")
    d = d.set_index(pd.PeriodIndex(d["month"], freq="M"))["distribution_yield"]
    m["dist"] = [d.reindex(pd.period_range(p - k + 1, p, freq="M")).fillna(0).sum()
                 for p, k in zip(m.month, m.months)]
    m["invested"] = m.share_price.pct_change() + m.dist
    return m


def signals(m, q):
    pdv = m.premium_discount.to_numpy()
    return [t for t in range(LOOKBACK, len(m)) if pdv[t] <= np.quantile(pdv[t - LOOKBACK:t], q)]


def active_rows(sig, n, delay=1, holding=HOLDING):
    a = np.zeros(n, bool)
    for t in sig:
        if t + delay < n:
            a[t + delay:t + delay + holding + 1] = True
    return a


# ------------------------------------------------------------------ key figures
def figures(R, months, rf):
    """R: (runs, rows) simple returns."""
    R = np.atleast_2d(R)
    years = months.sum() / 12
    eq = np.cumprod(1 + R, axis=1)
    per_year = eq[:, -1] ** (1 / years) - 1
    lr = np.diff(np.log(eq), axis=1)
    raw = lr.mean(axis=1) * 12 / (lr.std(axis=1, ddof=1) * np.sqrt(12))
    ex = R - rf
    excess = ex.mean(axis=1) * 12 / (ex.std(axis=1, ddof=1) * np.sqrt(12))
    dd_old = (eq / np.maximum.accumulate(eq, axis=1) - 1).min(axis=1)
    dd = np.minimum((eq / np.maximum(np.maximum.accumulate(eq, axis=1), 1) - 1).min(axis=1), 0)
    return dict(return_per_year=per_year, max_drawdown=dd, sharpe_excess=excess,
                sharpe_raw=raw, max_drawdown_old=dd_old)


def phases(a, rows):
    out, run = [], 0
    for i in rows:
        if a[i]:
            run += 1
        elif run:
            out.append(run)
            run = 0
    return out + [run] if run else out


def place_at_random(lengths, width, rng):
    """Random order and random gaps; at least one month between two phases."""
    k = len(lengths)
    spare = width - sum(lengths) - (k - 1)
    cuts = np.sort(rng.choice(spare + k, k, replace=False))
    gaps = np.diff(np.concatenate([[-1], cuts, [spare + k]])) - 1
    gaps[1:k] += 1
    a, pos = np.zeros(width, bool), gaps[0]
    for i, length in enumerate(rng.permutation(lengths)):
        a[pos:pos + length] = True
        pos += length + gaps[i + 1]
    return a


def main():
    RAW.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    m, tb, msci = load_adx(), load_tbill(), load_msci()
    n = len(m)

    # last trading day of each month in the source = signal day
    src = pd.read_csv(ADX / "ADX.csv", sep=";")
    day = pd.to_datetime(src["Date"], format="%m/%d/%Y")
    m["day"] = m.month.map(day.groupby(day.dt.to_period("M")).max())
    m["rf"] = 0.0
    for i in range(1, n):
        m.loc[i, "rf"] = tb[:m.day[i - 1]].iloc[-1] * m.months[i] / 12
    rows_of = {k: np.where((m.month >= a) & (m.month <= b))[0] for k, (a, b) in PERIODS.items()}
    r, rf, mon = m.invested.to_numpy(), m.rf.to_numpy(), m.months.to_numpy()

    # ---------------------------------------------------------- MSCI World
    log("MSCI WORLD, NET, USD: calculated annual returns against MSCI factsheets")
    ann = msci[msci.index.month == 12].pct_change() * 100
    ann.index = ann.index.year
    chk = pd.DataFrame({"series": ann.round(2), "official": pd.Series(MSCI_OFFICIAL)}).loc[1993:2025]
    chk["difference"] = (chk.series - chk.official).round(2)
    chk.rename_axis("year").to_csv(OUT / "msci_check.csv")
    if not chk.difference.abs().max() <= 0.02:
        raise SystemExit("The MSCI series does not match the official annual returns.")
    log(f"  {chk.official.notna().sum()} official years, largest difference "
        f"{chk.difference.abs().max():.2f} points. 1993-2000: no official figure available.")
    lv = msci.reindex(m.month)
    m["msci"] = lv.to_numpy() / np.r_[np.nan, lv.to_numpy()[:-1]] - 1
    sp = load_sp500()
    lv = sp.groupby(sp.index.to_period("M")).last().reindex(m.month)
    m["sp500"] = lv.to_numpy() / np.r_[np.nan, lv.to_numpy()[:-1]] - 1

    # ---------------------------------------------------------- key figures
    table, details, act = [], [], {}
    for q in QUANTILES:
        sig = signals(m, q)
        a = act[q] = active_rows(sig, n)
        share = (a * mon)[rows_of["total"]].sum() / mon[rows_of["total"]].sum()
        new = [t for t in sig if not a[t]]
        details.append(dict(rule=q, signal_months=len(sig), entries_from_cash=len(new), share_invested=share,
                            entries=" ".join(str(m.month[t + 1]) for t in new if t + 1 < n)))
        for cash, c in [("0%", 0 * rf), ("T-bill", rf)]:
            for p, idx in rows_of.items():
                sp = (a * mon)[idx].sum() / mon[idx].sum()
                for name, x in [("signal", np.where(a, r, c)), ("fixed share", share * r + (1 - share) * c),
                                ("fixed share of the period", sp * r + (1 - sp) * c)]:
                    f = figures(x[idx], mon[idx], rf[idx])
                    table.append(dict(rule=f"{q:.0%}", cash=cash, period=p, strategy=name,
                                      share_invested=sp if name != "fixed share" else share,
                                      **{k: v[0] for k, v in f.items()}))
    for p, idx in rows_of.items():
        for name, x in [("ADX buy and hold", r), ("MSCI World net", m.msci.to_numpy()),
                        ("S&P 500 total return", m.sp500.to_numpy())]:
            f = figures(x[idx], mon[idx], rf[idx])
            table.append(dict(rule="-", cash="-", period=p, strategy=name, share_invested=1.0,
                              **{k: v[0] for k, v in f.items()}))
        table.append(dict(rule="-", cash="-", period=p, strategy="T-bill", share_invested=0.0,
                          return_per_year=np.prod(1 + rf[idx]) ** (12 / mon[idx].sum()) - 1))
    t = pd.DataFrame(table)
    t.to_csv(OUT / "key_figures.csv", index=False)
    pd.DataFrame(details).to_csv(OUT / "signal_details.csv", index=False)
    log("\nKEY FIGURES")
    log(t.round(4).to_string(index=False))
    log("\nSIGNALS")
    log(pd.DataFrame(details).round(4).to_string(index=False))

    # ---------------------------------------------------------- random comparison
    log("\nRANDOM COMPARISON (percentile = share of random runs that did worse, ties not counted)")
    rng, out = np.random.default_rng(SEED), []
    for q in QUANTILES:
        for p in ["until 2007", "from 2012"]:
            idx = rows_of[p]
            # the first evaluated month (1993-01) cannot be reached by a signal
            idx_t = idx[idx > LOOKBACK]
            ph = phases(act[q], idx_t)
            A = np.array([place_at_random(ph, len(idx_t), rng) for _ in range(RUNS)])
            for cash, c in [("0%", 0 * rf), ("T-bill", rf)]:
                real = figures(np.where(act[q], r, c)[idx_t], mon[idx_t], rf[idx_t])
                rand = figures(np.where(A, r[idx_t], c[idx_t]), mon[idx_t], rf[idx_t])
                row = dict(rule=f"{q:.0%}", period=p, cash=cash, phases=len(ph),
                           share_invested=(act[q][idx_t] * mon[idx_t]).sum() / mon[idx_t].sum(),
                           share_random=(A * mon[idx_t]).sum(axis=1).mean() / mon[idx_t].sum())
                for k in ["return_per_year", "max_drawdown", "sharpe_excess"]:
                    row |= {k: real[k][0], f"{k}_random_median": np.median(rand[k]),
                            f"{k}_percentile": 100 * (rand[k] < real[k][0] - 1e-12).mean()}
                out.append(row)
    rc = pd.DataFrame(out)
    rc.to_csv(OUT / "random_comparison.csv", index=False)
    log(rc.round(4).T.to_string())

    # ---------------------------------------------------------- execution
    log("\nEXECUTION (cash earns the T-bill rate)")
    y = pd.read_csv(DIST / "raw_data" / "ADX_yfinance_daily.csv", index_col=0, parse_dates=True)["Close"]
    ev = pd.read_csv(DIST / "results" / "adx_distribution_events.csv", parse_dates=["ex_date"])
    pos = np.array([y.index.searchsorted(d, side="right") - 1 for d in m.day])

    def daily_based(shift):
        k = pos + shift
        c, days = y.to_numpy()[k], y.index[k]
        x = np.full(n, np.nan)
        for i in range(1, n):
            e = ev[(ev.ex_date > days[i - 1]) & (ev.ex_date <= days[i])]
            grown = c[i] / c[i - 1]
            for _, z in e.iterrows():                     # reinvested at the close before the ex-date
                before = y.iloc[y.index.searchsorted(z.ex_date) - 1]
                grown /= 1 - z.amount_usd / before
            x[i] = grown - 1
        return x

    out = []
    for q in QUANTILES:
        sig = signals(m, q)
        for name, x, a in [("same close, as in the test", r, act[q]),
                           ("same close, Yahoo prices", daily_based(0), act[q]),
                           ("next trading day, Yahoo prices", daily_based(1), act[q]),
                           ("one month later", r, active_rows(sig, n, delay=2)),
                           ("held 12 instead of 13 months", r, active_rows(sig, n, holding=11))]:
            for p, idx in rows_of.items():
                f = figures(np.where(a, x, rf)[idx], mon[idx], rf[idx])
                out.append(dict(rule=f"{q:.0%}", execution=name, period=p, **{k: v[0] for k, v in f.items()}))
    ex = pd.DataFrame(out)
    ex.to_csv(OUT / "execution.csv", index=False)
    log(ex.pivot_table(index=["rule", "execution"], columns="period", values="return_per_year",
                       sort=False).round(4).to_string())
    log(ex.pivot_table(index=["rule", "execution"], columns="period", values="sharpe_excess",
                       sort=False).round(2).to_string())

    # ---------------------------------------------------------- the narrow miss of 2007
    i = m.index[m.month == "2007-11"][0]
    w = m.premium_discount[i - LOOKBACK:i]
    log(f"\n2007-11: discount {m.premium_discount[i]:.2%}, threshold 20% rule {w.quantile(.2):.2%}, "
        f"10% rule {w.quantile(.1):.2%}")
    a, z = (m.set_index("month").premium_discount[k] for k in ["2011-12", "2026-07"])
    log(f"Discount at the end of 2011-12: {a:.2%}, 2026-07: {z:.2%}. The change adds "
        f"{((1 + z) / (1 + a)) ** (12 / 175) - 1:.2%} per year to buy and hold since 2012")
    (OUT / "console_report.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
