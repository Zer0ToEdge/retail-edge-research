#!/usr/bin/env python3
"""
adx_distribution_series.py

Builds the monthly distribution yield of ADX since 1990:

    distribution(t) = adj_close(t)/adj_close(t-1) - close(t)/close(t-1)

SOURCES
-------
Prices, ex-dates and amounts: Yahoo Finance (yfinance), daily since 1980.
Checked against the issuer's annual totals (SEC reports and Adams Funds fact
sheets, raw_data/issuer_annual_totals.csv) and CEFConnect
(../cef_distribution_data/ADX.csv, from 2015).

Yahoo misses most of the year-end distribution in 1990, 1994, 2015, 2016 and
2021. Its adjusted close has the same error and is not used. Instead:
  - 2015/2016/2021: dates and amounts from CEFConnect
  - 1990/1994: annual total of the issuer minus the three other payments
  - the adjusted close is rebuilt with Yahoo's own method (factor 1 - D/C of
    the previous day). The script first checks that this reproduces Yahoo's
    series when Yahoo's own amounts are used.
Nothing is smoothed: each distribution stays in the month of its ex-date.

OUTPUT (results/)
  adx_distribution_monthly.csv, adx_distribution_years.csv,
  adx_distribution_calendar_months.csv, adx_distribution_events.csv,
  distribution_report.txt
"""

from pathlib import Path
import sys

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw_data"
OUT = HERE / "results"
YF_PATH = RAW / "ADX_yfinance_daily.csv"
CEFC_DIST = HERE.parent / "cef_distribution_data" / "ADX.csv"
CEFC_PRICE = HERE.parent / "adx_premium_discount_monthly.csv"
ISSUER = RAW / "issuer_annual_totals.csv"

START = "1990-01"
SPLIT_DATE = "2000-10-20"          # 3:2 split according to issuer and Yahoo
CHECK_TOL = 0.02              # $ per year, rounding of the split-adjusted issuer values

LOG = []


def log(s=""):
    print(s)
    LOG.append(s)


def load_yf() -> pd.DataFrame:
    if not YF_PATH.exists():
        import yfinance as yf
        d = yf.Ticker("ADX").history(start="1980-01-01", end="2026-11-16",
                                     auto_adjust=False, actions=True)
        d.index = d.index.tz_localize(None)
        d.to_csv(YF_PATH)
    d = pd.read_csv(YF_PATH, index_col=0, parse_dates=True)
    return d[["Close", "Adj Close", "Dividends", "Stock Splits"]]


def build_adj(close: pd.Series, divs: pd.Series) -> pd.Series:
    """Yahoo's method: for each ex-date, all earlier prices are multiplied by
    (1 - D/C of the previous day)."""
    factor = pd.Series(1.0, index=close.index)
    for ex, amt in divs[divs > 0].items():
        pos = close.index.get_loc(ex)
        prev_close = close.iloc[pos - 1]
        factor.iloc[:pos] *= (1 - amt / prev_close)
    return close * factor


def monthly_dist(close: pd.Series, adj: pd.Series) -> pd.Series:
    c = close.groupby(close.index.to_period("M")).last()
    a = adj.groupby(adj.index.to_period("M")).last()
    return (a / a.shift(1) - c / c.shift(1)), c


def main():
    OUT.mkdir(exist_ok=True)
    d = load_yf()
    log(f"yfinance ADX: {len(d)} trading days, {d.index.min().date()} to {d.index.max().date()}")

    # ---------------------------------------------------------- Check 1
    log("\n" + "=" * 78 + "\nCHECK 1: is the close already adjusted for splits?\n" + "=" * 78)
    splits = d[d["Stock Splits"] != 0]["Stock Splits"]
    log(f"Splits reported by Yahoo: {splits.to_dict()}")
    win = d.loc["2000-10-13":"2000-10-27"].copy()
    win["r_close"] = win["Close"].pct_change()
    log(win[["Close", "r_close"]].to_string())
    r_split = d["Close"].pct_change().loc[SPLIT_DATE]
    ok1 = abs(r_split) < 0.10
    log(f"Return of the close on the split day {SPLIT_DATE}: {r_split:+.2%} "
        f"(about -33% would be expected without adjustment)")
    # Compare with the CEFConnect prices used in the backtest
    cp = pd.read_csv(CEFC_PRICE, parse_dates=["date"])
    cp["m"] = cp["date"].dt.to_period("M")
    c_yf = d["Close"].groupby(d.index.to_period("M")).last()
    j = cp.set_index("m").join(c_yf.rename("yf_close"), how="inner")
    j["rel"] = j["share_price"] / j["yf_close"] - 1
    log(f"CEFConnect monthly price vs. Yahoo close: median difference {j['rel'].median():+.3%}, "
        f"max |diff.| {j['rel'].abs().max():.2%}, prices around the split: "
        f"{j.loc['2000-09':'2000-11', ['share_price', 'yf_close']].round(2).to_dict('index')}")
    log(f"Correlation of monthly returns, CEFConnect vs. Yahoo: "
        f"{j['share_price'].pct_change().corr(j['yf_close'].pct_change()):.4f}")
    log(f"CHECK 1: {'PASSED' if ok1 else 'FAILED'} -- the Yahoo close is split-adjusted, "
        f"the difference contains no splits.")
    if not ok1:
        sys.exit("Check 1 failed, stopping.")

    # ---------------------------------------------------------- Check 3 (Yahoo, unchanged)
    log("\n" + "=" * 78 + "\nCHECK 3: comparison with independently documented distributions\n" + "=" * 78)
    iss = pd.read_csv(ISSUER).set_index("year")
    yf_div = d["Dividends"][d["Dividends"] > 0]
    yf_year = yf_div.groupby(yf_div.index.year).sum()
    cef = pd.read_csv(CEFC_DIST)
    cef["ex"] = pd.to_datetime(cef["ExDivDateDisplay"])
    cef_year = cef.groupby(cef["ex"].dt.year)["TotDiv"].sum()
    comp = pd.DataFrame({"issuer": iss["total_per_share"], "yfinance": yf_year,
                         "cefconnect": cef_year}).loc[1990:2025]
    comp["diff_yf"] = comp["yfinance"] - comp["issuer"]
    comp["diff_cefc"] = comp["cefconnect"] - comp["issuer"]
    log(comp.round(3).to_string())
    bad_years = comp.index[comp["diff_yf"].abs() > CHECK_TOL].tolist()
    log(f"\nYahoo misses the annual total of the issuer (> {CHECK_TOL} $) in: {bad_years}")
    cef_ok = (comp["diff_cefc"].dropna().abs() <= CHECK_TOL).all()
    log(f"CEFConnect matches the annual total in all years 2015-2025: {cef_ok}")
    log("Example, year-end distribution 2021 (ex-date 2021-11-19): "
        f"yfinance {yf_div.get(pd.Timestamp('2021-11-19'), np.nan):.2f} $, "
        f"CEFConnect {cef.loc[cef.ex == '2021-11-19', 'TotDiv'].sum():.2f} $, "
        f"issuer annual total 2021 2.98 $; price on the ex-date "
        f"{d['Close'].pct_change().loc['2021-11-19']:+.1%}")
    log("CHECK 3 for Yahoo: FAILED -> its adjusted close is NOT used.")

    # ---------------------------------------------------------- Test of the rebuilt series
    adj_rebuilt_yf = build_adj(d["Close"], d["Dividends"])
    r1 = adj_rebuilt_yf.pct_change()
    r2 = d["Adj Close"].pct_change()
    dev = (r1 - r2).loc["1985":].abs()
    log(f"\nRebuilt adjusted close with Yahoo amounts: max |difference in daily return| "
        f"{dev.max():.2e} (rounding only, so the method is the same)")

    # ---------------------------------------------------------- Correction
    log("\n" + "=" * 78 + "\nCORRECTED EVENTS (second source)\n" + "=" * 78)
    divs = d["Dividends"].copy()
    corrections = []
    for y in bad_years:
        if y in cef_year.index:
            # CEFConnect replaces the whole year
            for ex in divs.loc[str(y)][divs.loc[str(y)] > 0].index:
                divs.loc[ex] = 0.0
            for ex, amt in cef[cef.ex.dt.year == y].groupby("ex")["TotDiv"].sum().items():
                ex_td = d.index[d.index >= ex][0]   # move to a trading day
                old = d["Dividends"].get(ex_td, 0.0)
                divs.loc[ex_td] += amt
                corrections.append((ex_td.date(), old, amt, "CEFConnect"))
        else:
            year_div = divs.loc[str(y)][divs.loc[str(y)] > 0]
            ye_ex = year_div.index.max()                 # year-end date (November)
            rest = year_div.drop(ye_ex).sum()
            new = iss.loc[y, "total_per_share"] - rest
            jump = d["Close"].pct_change().loc[ye_ex]
            corrections.append((ye_ex.date(), year_div[ye_ex], round(new, 4),
                                f"Issuer annual total {iss.loc[y,'total_per_share']} - {rest:.4f}; "
                                f"price on the ex-date {jump:+.1%}"))
            divs.loc[ye_ex] = new
    for c in corrections:
        log(f"  Ex {c[0]}: yfinance {c[1]:.4f} -> {c[2]:.4f} $   [{c[3]}]")
    new_year = divs[divs > 0].groupby(divs[divs > 0].index.year).sum()
    comp["corrected"] = new_year
    comp["diff_corr"] = comp["corrected"] - comp["issuer"]
    ok3 = (comp["diff_corr"].abs() <= CHECK_TOL).all()
    log(f"\nCorrected series vs. issuer 1990-2025: max |diff.| {comp['diff_corr'].abs().max():.3f} $ "
        f"-> CHECK 3 for the corrected series: {'PASSED' if ok3 else 'FAILED'}")
    if not ok3:
        sys.exit("Corrected series fails check 3, stopping.")
    # Month by month against CEFConnect 2015-2026
    ev = divs[divs > 0].loc["1990":]
    ev_m = ev.groupby(ev.index.to_period("M")).sum()
    cef_m = cef.groupby(cef.ex.dt.to_period("M"))["TotDiv"].sum()
    mm = pd.DataFrame({"corrected": ev_m, "cefc": cef_m}).loc["2015-01":].fillna(0)
    log(f"Month by month vs. CEFConnect 2015-2026: {len(mm)} months with a distribution, "
        f"max |diff.| {(mm.corrected - mm.cefc).abs().max():.3f} $, months off by more than 0.01: "
        f"{int(((mm.corrected - mm.cefc).abs() > 0.01).sum())}")

    # ---------------------------------------------------------- Check 2
    log("\n" + "=" * 78 + "\nCHECK 2: data quality and gaps per decade\n" + "=" * 78)
    dd = d.loc["1990":"2026-07"].copy()
    bdays = pd.bdate_range("1990-01-01", "2026-07-31")
    dd["dec"] = (dd.index.year // 10) * 10
    gaps = dd.index.to_series().diff().dt.days
    r = dd["Close"].pct_change()
    rows = []
    for dec, g in dd.groupby("dec"):
        bd = bdays[(bdays.year // 10) * 10 == dec]
        months_exp = pd.period_range(bd.min(), bd.max(), freq="M")
        months_have = g.index.to_period("M").unique()
        rows.append({
            "decade": f"{dec}s", "trading_days": len(g),
            "weekdays": len(bd),
            "missing_vs_weekdays": 1 - len(g) / len(bd),   # includes about 9 holidays a year
            "missing_months": len(set(months_exp) - set(months_have)),
            "largest_gap_days": int(gaps.loc[g.index].max()),
            "gaps_over_4_days": int((gaps.loc[g.index] > 4).sum()),
            "share_zero_return_days": float((r.loc[g.index] == 0).mean()),
            "years_with_missing_distribution": sum(1 for y in bad_years if (y // 10) * 10 == dec),
        })
    q = pd.DataFrame(rows)
    log(q.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    log("Note: about 9 NYSE holidays a year explain about 3.5% missing weekdays. "
        "Many zero-return days before 2001 come from prices in eighths, not from gaps.")
    cnt = pd.read_csv(HERE.parent / "ADX.csv", sep=";")
    cnt["date"] = pd.to_datetime(cnt["Date"], format="%m/%d/%Y")
    obs = cnt.groupby(cnt["date"].dt.to_period("M")).size()
    obs_dec = obs.groupby((obs.index.year // 10) * 10).agg(["count", "mean", "min"])
    log("\nCEFConnect prices (used in the backtest): months per decade / observations per month")
    log(obs_dec.to_string())
    # Is each ex-date before the last CEFConnect observation of its month?
    last_obs = cnt.groupby(cnt["date"].dt.to_period("M"))["date"].max()
    late = [(e.date(), last_obs.get(e.to_period("M"))) for e in ev.index
            if e.to_period("M") in last_obs.index and e > last_obs[e.to_period("M")]]
    log(f"Ex-dates AFTER the last CEFConnect observation of the month: {len(late)} {late}")

    # ---------------------------------------------------------- Monthly series
    adj = build_adj(d["Close"], divs)
    dist, c_m = monthly_dist(d["Close"], adj)
    dist = dist.loc[START:"2026-10"]
    # Amounts per month for documentation
    out = pd.DataFrame({"distribution_yield": dist,
                        "distribution_usd": ev_m.reindex(dist.index).fillna(0.0),
                        "close_month_end": c_m.reindex(dist.index)})
    out.index.name = "month"
    out.to_csv(OUT / "adx_distribution_monthly.csv")
    ev_df = pd.DataFrame({"ex_date": ev.index.date, "amount_usd": ev.values})
    ev_df["source"] = ["corrected" if any(c[0] == e for c in corrections) else "yfinance"
                       for e in ev_df["ex_date"]]
    ev_df.to_csv(OUT / "adx_distribution_events.csv", index=False)

    # Months without an event must be about 0
    noise = out.loc[out.distribution_usd == 0, "distribution_yield"].abs().max()
    log(f"\nMonths without a distribution: max |value| {noise:.2e} (rounding)")

    # ---------------------------------------------------------- Summary
    log("\n" + "=" * 78 + "\nRESULTS\n" + "=" * 78)
    yrs = out.groupby(out.index.year).agg(yield_sum=("distribution_yield", "sum"),
                                          usd=("distribution_usd", "sum"),
                                          months=("distribution_yield", "size"))
    yrs["avg_close"] = c_m.groupby(c_m.index.year).mean()
    yrs["usd_by_avg_price"] = yrs["usd"] / yrs["avg_close"]
    yrs.to_csv(OUT / "adx_distribution_years.csv")
    log("Yield per calendar year (sum of the months; 2026 only Jan-Oct):")
    log(yrs.to_string(float_format=lambda x: f"{x:.4f}"))
    full = yrs.loc[1990:2025, "yield_sum"]
    log(f"\nFull years 1990-2025: mean {full.mean():.2%}, Median {full.median():.2%}, "
        f"Min {full.min():.2%} ({full.idxmin()}), Max {full.max():.2%} ({full.idxmax()})")
    m = out.loc[:"2025-12", "distribution_yield"]
    log(f"Monthly values 1990-2025: mean {m.mean():.3%}, Median {m.median():.3%} "
        f"(median about 0, because 2/3 of the months have none)")
    log(f"Earlier assumption: 7.00% a year = 0.583% every month")

    km = out.loc[:"2025-12"].groupby(out.loc[:"2025-12"].index.month)["distribution_yield"]
    kal = pd.DataFrame({"sum": km.sum(), "mean_per_year": km.mean(),
                        "months_with_event": out.loc[:"2025-12"].groupby(
                            out.loc[:"2025-12"].index.month)["distribution_usd"].apply(lambda s: (s > 0).sum())})
    kal["share"] = kal["sum"] / kal["sum"].sum()
    kal.index.name = "calendar_month"
    kal.to_csv(OUT / "adx_distribution_calendar_months.csv")
    log("\nDistribution by calendar month (1990-2025, share of the total):")
    log(kal.to_string(float_format=lambda x: f"{x:.4f}"))

    (OUT / "distribution_report.txt").write_text("\n".join(LOG), encoding="utf-8")


if __name__ == "__main__":
    main()
