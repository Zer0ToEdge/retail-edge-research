#!/usr/bin/env python3
"""
cef_broad_recalculation.py

Final numbers for the broad closed-end fund test. New script. The rule is
unchanged from cef_portfolio_backtest.py: every 21 trading days, hold the funds
between the 40th and 80th percentile of the adjusted discount, equal weight.
Benchmark: all funds, equal weight, every day.

It first reproduces the original numbers, then changes three things:
  - timing: the original selects funds with the closing discount of a day and
    credits them with the return of that same day, which was over by then.
    Here the funds are bought at the closing price of the signal day, or of the
    next trading day (main version).
  - costs: the original charges the round-trip cost of 0.5% once for the fund
    sold and once for the fund bought. Here one swap costs 0.5%.
  - days on which fewer than 100 funds report are left out (mostly holidays
    with a single fund), and years are counted by calendar.

INPUT
  cef_total_return_panel.csv, cef_universe.csv, cef_data_quality.csv
  ../adx/recalculation/raw_data/DTB3.csv, msci_world_net_usd.csv and
  sp500_total_return.csv
OUTPUT (results/)
  key_figures.csv, console_report.txt
"""

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
SHARED = HERE.parent / "adx" / "recalculation" / "raw_data"
WINDOW, MIN_PERIODS, STEP = 252, 126, 21
LOW, HIGH, COST, MIN_FUNDS = 0.40, 0.80, 0.005, 100
LOG = []


def log(s=""):
    print(s)
    LOG.append(str(s))


def portfolio(signal, ret, step, lag, cost_per_side, low=LOW, high=HIGH):
    """Daily returns of the selected funds, plus the turnover per rebalancing.
    lag 0: return of the signal day included (original), 1: bought at the close
    of the signal day, 2: bought at the close of the next trading day."""
    held, cost, out, turn = np.zeros(ret.shape[1], bool), 0.0, [], []
    S, R = signal.to_numpy(), ret.to_numpy()
    pending = {}
    for i in range(len(R)):
        cost = 0.0
        if i in pending:
            held, cost = pending.pop(i)
        if i % step == 0 and np.isfinite(S[i]).sum() >= 10:
            s = S[i]
            lo, hi = np.nanquantile(s, [low, high])
            new = (s >= lo) & (s <= hi)
            sides = (new != held).sum() / max(new.sum(), 1)      # sold plus bought, share of the portfolio
            turn.append((i, sides))
            if lag:
                pending[i + lag] = (new, sides * cost_per_side)
            else:
                held, cost = new, sides * cost_per_side
        x = R[i][held]
        x = x[np.isfinite(x)]
        out.append((x.mean() if len(x) else 0.0) - cost)
    return pd.Series(out, index=ret.index), turn


def figures(x, years, rf=None):
    eq = (1 + x).cumprod()
    lr = np.log(eq).diff().dropna()
    f = dict(return_per_year=eq.iloc[-1] ** (1 / years) - 1, max_drawdown=(eq / eq.cummax() - 1).min(),
             sharpe_raw=lr.mean() * 252 / (lr.std() * np.sqrt(252)))
    if rf is not None:
        ex = x - rf.reindex(x.index)
        f["sharpe_excess"] = ex.mean() * 252 / (ex.std() * np.sqrt(252))
    return f


def main():
    OUT.mkdir(exist_ok=True)
    p = pd.read_csv(HERE / "cef_total_return_panel.csv", parse_dates=["DataDate"]).sort_values(["ticker", "DataDate"])
    p["own_mean"] = p.groupby("ticker")["DiscountData"].transform(
        lambda s: s.shift(1).rolling(WINDOW, min_periods=MIN_PERIODS).mean())
    p["signal"] = p.DiscountData - p.own_mean - p.groupby("DataDate")["DiscountData"].transform("mean")
    sig = p.pivot(index="DataDate", columns="ticker", values="signal")
    ret = p.pivot(index="DataDate", columns="ticker", values="total_return")

    universe, quality = pd.read_csv(HERE / "cef_universe.csv"), pd.read_csv(HERE / "cef_data_quality.csv")
    last = p.groupby("ticker").DataDate.max()
    log(f"Funds listed by CEFConnect when downloaded: {len(universe)}; with prices: {len(quality)}; "
        f"used: {ret.shape[1]} (at least 2,000 days, no gap above 20 days)")
    log(f"Left out for a short history: {(quality.n_days < 2000).sum()}, for gaps: "
        f"{((quality.n_days >= 2000) & (quality.max_gap_days > 20)).sum()}")
    log(f"First day {ret.index[0].date()}, last day {ret.index[-1].date()}")
    log(f"Funds whose data ends before 2026-08-15: {(last < '2026-08-15').sum()} of {len(last)}")
    log(f"Funds without any distribution data: {(p.groupby('ticker').distribution.sum() == 0).sum()}")
    days = ret.notna().sum(axis=1)
    log(f"Days with fewer than {MIN_FUNDS} funds: {(days < MIN_FUNDS).sum()} of {len(days)}")

    rows = []
    start = ret.index[MIN_PERIODS]
    for name, cost in [("original, before costs", 0), ("original, after costs", COST)]:
        x, _ = portfolio(sig, ret, STEP, 0, cost)
        x = x[start:]
        rows.append(dict(version=name, period="total", start=x.index[0].date(), end=x.index[-1].date(),
                         **figures(x, len(x) / 252)))
    b = ret.mean(axis=1)[start:]
    rows.append(dict(version="original, all funds", period="total", start=b.index[0].date(), end=b.index[-1].date(),
                     **figures(b, len(b) / 252)))

    ok = days >= MIN_FUNDS
    sig2, ret2 = sig[ok], ret[ok]
    d = pd.read_csv(SHARED / "DTB3.csv", index_col=0, parse_dates=True).iloc[:, 0]
    d = pd.to_numeric(d, errors="coerce").dropna() / 100
    y = (365 * d / (360 - 91 * d)).reindex(ret2.index, method="ffill").shift(1)
    rf = y * ret2.index.to_series().diff().dt.days / 365
    # evaluation starts on the first day the lagged portfolio is invested
    series, turns = {}, {}
    for lag, bought in [(0, "signal day counted"), (1, "bought at signal close"), (2, "bought next day")]:
        for cname, side in [("before costs", 0), ("cost charged twice", COST), ("cost charged once", COST / 2)]:
            key = f"{bought}, {cname}"
            series[key], turns[key] = portfolio(sig2, ret2, STEP, lag, side)
    first = max(s[s != 0].index[0] for s in series.values())
    series["all funds"] = ret2.mean(axis=1)
    # S&P 500 total return on the same days
    sp = pd.read_csv(SHARED / "sp500_total_return.csv", index_col=0, parse_dates=True)["level"]
    series["S&P 500 total return"] = sp.reindex(ret2.index, method="ffill").pct_change()
    # chosen after seeing the data, not a tested rule
    for cname, side in [("before costs", 0), ("after costs", COST / 2)]:
        key = f"EXPLORATORY cheapest fifth, bought next day, {cname}"
        series[key], turns[key] = portfolio(sig2, ret2, STEP, 2, side, 0.0, 0.2)
    end = ret2.index[-1]
    mid = ret2[first:].index[len(ret2[first:]) // 2]
    for per, a, z in [("total", first, end), ("first half", first, mid), ("second half", mid, end)]:
        for key, s in series.items():
            s = s[(s.index > a) & (s.index <= z)]
            rows.append(dict(version=key, period=per, start=a.date(), end=z.date(),
                             **figures(s, (z - a).days / 365.25, rf)))
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "key_figures.csv", index=False)
    log("\n" + t.round(4).to_string(index=False))
    tv = [v for i, v in turns["bought next day, before costs"] if ret2.index[i] > first]
    log(f"\nShare of the portfolio swapped per rebalancing: {np.mean(tv) / 2:.1%} on average, "
        f"{len(tv) / ((end - first).days / 365.25):.1f} rebalancings a year")

    te = [v for i, v in turns["EXPLORATORY cheapest fifth, bought next day, before costs"] if ret2.index[i] > first]
    log(f"Cheapest fifth: {np.mean(te) / 2:.1%} swapped per rebalancing")

    # same selection, 21 possible starting days
    res = []
    for off in range(STEP):
        x, _ = portfolio(sig2[off:], ret2[off:], STEP, 2, COST / 2)
        g, _ = portfolio(sig2[off:], ret2[off:], STEP, 2, 0)
        a = first + pd.Timedelta(days=45)
        yrs = (end - a).days / 365.25
        c, _ = portfolio(sig2[off:], ret2[off:], STEP, 2, COST / 2, 0.0, 0.2)
        res.append([figures(v[v.index > a], yrs)["return_per_year"] for v in (g, x, series["all funds"], c)])
    res = np.array(res)
    log(f"All 21 possible rebalancing days, bought next day, from {a.date()}: before costs {res[:,0].min():.2%} to "
        f"{res[:,0].max():.2%}, after costs {res[:,1].min():.2%} to {res[:,1].max():.2%}, all funds {res[0,2]:.2%}")
    log(f"EXPLORATORY cheapest fifth, same comparison, after costs: {res[:,3].min():.2%} to {res[:,3].max():.2%}")

    # does a low discount value (= cheap) lead to higher returns? five groups on the same day
    S, R = sig2.to_numpy(), ret2.to_numpy()
    log(f"\nAverage return over {STEP} trading days, before costs, periods without overlap:")
    for lag, bought in [(1, "bought at signal close"), (2, "bought next day")]:
        groups, rank_corr = [], []
        for i in range(0, len(S) - STEP - 2, STEP):
            window = R[i + lag:i + lag + STEP]
            good = np.isfinite(S[i]) & np.isfinite(window).all(axis=0)
            if good.sum() < MIN_FUNDS:
                continue
            fwd = pd.Series(np.prod(1 + window[:, good], axis=0) - 1)
            rank = pd.Series(S[i][good]).rank(pct=True)
            groups.append(fwd.groupby(np.ceil(rank * 5).to_numpy()).mean())
            rank_corr.append(rank.corr(fwd.rank()))
        g, rc = pd.DataFrame(groups), np.array(rank_corr)
        log(f"  {bought}, {len(g)} periods, cheapest to most expensive fifth: " + ", ".join(f"{v:.2%}" for v in g.mean()))
        log(f"    rank correlation of the discount with the return {rc.mean():+.3f} on average, "
            f"t = {rc.mean() / (rc.std(ddof=1) / np.sqrt(len(rc))):.1f} (negative = cheap funds did better)")

    ms = pd.read_csv(SHARED / "msci_world_net_usd.csv", index_col=0, parse_dates=True)["level"].astype(float)
    a, z = ms[:first].index[-1], ms[:end].index[-1]
    r_m = ms[a:z].pct_change().dropna()
    level = d.reindex(ms[a:z].index, method="ffill")
    r_f = (365 * level / (360 - 91 * level)).shift(1).dropna() / 12
    ex = r_m - r_f
    log(f"MSCI World net, month-end values, {a.date()} to {z.date()}: "
        f"{(ms[z] / ms[a]) ** (365.25 / (z - a).days) - 1:.2%} per year, largest drawdown "
        f"{(ms[a:z] / ms[a:z].cummax() - 1).min():.1%}, sharpe_excess {ex.mean() / ex.std() * np.sqrt(12):.2f}")
    names = universe.set_index("Ticker").Name.reindex(ret.columns)
    bonds = names.str.contains("muni|bond|credit|loan|floating|fixed|high yield|duration|mortgage|debt|tax.free|rate",
                               case=False, na=False)
    log(f"Funds with a debt-related word in their name: {bonds.sum()} of {len(names)}")
    (OUT / "console_report.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
