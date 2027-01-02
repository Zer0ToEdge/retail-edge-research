#!/usr/bin/env python3
"""
pools_4_calculate.py

Main result, verdict and additional versions for the 100 largest Uniswap v2
pools of 2022-03-27, as fixed in RULES.md, sections 3 to 6.

DETAILS NOT SPELLED OUT IN RULES.md (fixed before the first run)
----------------------------------------------------------------
- Fees of a day: growth of sqrt(r0 * r1) / (shares + uncollected shares).
- Frozen pools: once the ETH or dollar side stays below $100 until the end, the
  value of the position and of holding keep the last value from before.
- "Tokens printed": supply at least ten times the lowest supply of the 30 days
  before; the price then falls by 90% within 30 days, measured against the last
  day before the jump.
- "Liquidity pulled": 90% is measured against the day before the withdrawal.
- Suspected fraud uses the pool's exchange rate (token price in ETH or dollar
  coins).
- Dead pools, 30 days: reserves identical on the last 31 daily values.
- Worthless at the end: the other token counts as zero on the last day. If it is
  itself on the list of dollar coins, it keeps its value.

OUTPUT (results/)
  pools.csv, basket.csv, versions.csv, pools_report.txt
"""

from pathlib import Path

import numpy as np
import pandas as pd

from chain import FEE_SWITCH_BLOCK
from pools_1_select import bases

HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / "raw_data", HERE / "results"
DAYS = pd.date_range("2022-03-27", "2026-08-01", freq="D")
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 200)
LOG = []


def say(s=""):
    print(s)
    LOG.append(str(s))


def per_year(total):
    return (1 + total) ** (365.25 / (DAYS[-1] - DAYS[0]).days) - 1


def base_prices():
    d = pd.read_csv(RAW / "base_prices.csv")
    d["day"] = pd.to_datetime(d.timestamp, unit="s").dt.round("D")
    d["off"] = (pd.to_datetime(d.timestamp, unit="s") - d.day).abs()
    d = d.sort_values("off").drop_duplicates(["address", "day"])
    t = d.pivot(index="day", columns="address", values="price").reindex(DAYS)
    missing = t.isna().sum()
    return t.ffill(), missing


def fraud(price, shares, supply):
    """Patterns of RULES.md, section 6, on daily values."""
    out = []
    ch = price.diff().iloc[1:]
    if ((ch.ge(0).rolling(30).sum() == 30) & (ch.ne(0).rolling(30).sum() >= 10)).any():
        out.append("selling looks blocked")
    low = price[::-1].rolling(31, min_periods=1).min()[::-1]           # lowest price of this and the next 30 days
    before = price.shift(1)
    jump = supply / supply.shift(1).rolling(30, min_periods=1).min() >= 10
    if (jump & (low <= 0.1 * before)).any():
        out.append("tokens printed")
    if ((shares / shares.shift(1) <= 0.1) & (low <= 0.1 * before)).any():
        out.append("liquidity pulled")
    return out


def main():
    sel = pd.read_csv(OUT / "selected.csv").merge(
        pd.read_csv(OUT / "token_tests.csv")[["pool", "rebase", "tested", "transfer_fee", "swaps_read"]], on="pool")
    st = pd.read_csv(RAW / "pool_states.csv", dtype=str, parse_dates=["day"])
    px, missing = base_prices()
    dec = pd.read_csv(RAW / "start_prices.csv").set_index("address").decimals
    dollar = {a for _, a in bases()}
    rows, lps, holds = [], {}, {}
    for r in sel.itertuples():
        s = st[st.pool == r.pool].drop_duplicates("day").set_index("day").sort_index()
        assert list(s.index) == list(DAYS), f"{r.pool}: days missing"
        r0, r1, S, kl = (s[c].map(lambda v: float(int(v))) for c in ("r0", "r1", "supply", "klast"))
        b, o = (r0, r1) if r.base_side == 0 else (r1, r0)
        root, k = np.sqrt(r0) * np.sqrt(r1), np.sqrt(kl)
        pays = (s.block.astype(int) >= FEE_SWITCH_BLOCK) & (kl > 0) & (root > k)
        units = S + np.where(pays, S * (root - k) / (5 * root + k), 0.0)
        usd = px[r.base]
        side = b / 10 ** dec[r.base] * usd                                  # ETH or dollar side in dollars
        price = b / o                                                       # token price in ETH or dollar coins
        lp = (side / units) / (side.iloc[0] / units.iloc[0])
        hb, ht = usd / usd.iloc[0] / 2, (usd * price) / (usd.iloc[0] * price.iloc[0]) / 2
        hold = hb + ht
        fee = np.log(root / units).diff().fillna(0.0)
        ok = side[side >= 100].index.max()
        frozen = ok < DAYS[-1]
        tusd = usd * price
        if frozen:
            for x in (lp, hb, ht, hold, tusd):
                x[x.index > ok] = x[ok]
            fee[fee.index > ok] = 0.0
        best = fee.idxmax()
        tvl_end = 2 * side.iloc[-1]
        still = len(set(zip(s.r0.iloc[-31:], s.r1.iloc[-31:]))) == 1
        dead = tvl_end < 10_000 or still
        zero = dead and r.token not in dollar
        sup = s.token_supply.fillna("0").map(lambda v: float(int(v or 0)))
        lps[r.pool], holds[r.pool] = lp, hold
        rows.append(dict(
            rank=r.rank, pool=r.pool, symbol=r.symbol, base=r.base_name, tvl_start=r.tvl, tvl_end=tvl_end,
            rebase=r.rebase, transfer_fee=r.transfer_fee, tested=r.tested,
            return_lp=lp.iloc[-1] - 1, return_hold=hold.iloc[-1] - 1, excess=lp.iloc[-1] - hold.iloc[-1],
            fees=np.exp(fee.sum()) - 1, best_day=(best - pd.Timedelta(days=1)).date(), fee_best_day=np.exp(fee[best]) - 1,
            return_lp_without_best_day=lp.iloc[-1] / np.exp(fee[best]) - 1,
            return_lp_token_zero=lp.iloc[-1] * (0.5 if zero else 1) - 1,
            return_hold_token_zero=(hb.iloc[-1] if zero else hold.iloc[-1]) - 1,
            token_price_change=tusd.iloc[-1] / tusd.iloc[0] - 1, worthless=tusd.iloc[-1] <= 0.01 * tusd.iloc[0],
            dead=dead, no_change_30_days=still, frozen_since=ok.date() if frozen else "",
            suspected=", ".join(fraud(price, S, sup))))
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "pools.csv", index=False)
    L, H = pd.DataFrame(lps), pd.DataFrame(holds)
    msci = pd.read_csv(HERE.parent / "protocol_fee" / "results" / "msci_world.csv")
    msci = msci[(msci.start == "2022-03-27") & msci.series.str.startswith("MSCI")].iloc[0].return_per_year

    def version(name, d, lp="return_lp", hold="return_hold"):
        ex = d[lp] - d[hold]
        top = d.loc[d[lp].idxmax()]
        rest = d.drop(top.name)
        return dict(version=name, pools=len(d), better=int((ex > 0).sum()), share_better=(ex > 0).mean(),
                    median_excess=ex.median(), basket=d[lp].mean(), basket_per_year=per_year(d[lp].mean()),
                    basket_hold=d[hold].mean(), basket_hold_per_year=per_year(d[hold].mean()),
                    strongest=f"{top.symbol}/{top.base}", strongest_return=top[lp],
                    basket_without_strongest_per_year=per_year(rest[lp].mean()),
                    hold_without_this_pool_per_year=per_year(rest[hold].mean()))

    main_set = t[~t.rebase]
    v = [version("MAIN RESULT", main_set),
         version("1 without suspected fraud (hindsight)", main_set[main_set.suspected == ""]),
         version("2 token worthless in dead pools", main_set, "return_lp_token_zero", "return_hold_token_zero"),
         version("3 without transfer-fee tokens", main_set[~main_set.transfer_fee]),
         version("4 without the best day of each pool", main_set, "return_lp_without_best_day")]
    V = pd.DataFrame(v)
    V.to_csv(OUT / "versions.csv", index=False)
    bl, bh = L[main_set.pool].mean(axis=1), H[main_set.pool].mean(axis=1)
    pd.DataFrame({"liquidity": bl, "holding": bh}).rename_axis("day").to_csv(OUT / "basket.csv")
    m = V.iloc[0]
    yes = m.share_better > 0.5 and m.median_excess > 0
    say(f"Selected {len(t)}, excluded for rebase {t.rebase.sum()}, main result {len(main_set)} pools")
    say("\nMAIN RESULT\n" + m.to_string())
    say(f"Largest drawdown of the basket: liquidity {(bl / bl.cummax() - 1).min():.1%}, holding {(bh / bh.cummax() - 1).min():.1%}")
    say(f"MSCI World net: {msci:.2%} per year")
    say(f"\nVERDICT 1, liquidity beats holding: {'CONFIRMED' if yes else 'NOT CONFIRMED'}")
    beat, beat2 = m.basket_per_year > msci, m.basket_without_strongest_per_year > msci
    say(f"VERDICT 2, basket beats the MSCI World: {'YES' if beat else 'NO'}"
        + (" , only because of the strongest pool" if beat and not beat2 else ""))
    say("\nALL VERSIONS\n" + V.round(4).T.to_string())
    d = main_set
    say(f"\nDead pools: {d.dead.sum()} of {len(d)} (below $10,000: {(d.tvl_end < 10_000).sum()}, no change for 30 days: "
        f"{d.no_change_30_days.sum()}); worthless tokens: {d.worthless.sum()}; both: {(d.dead & d.worthless).sum()}")
    say(f"Transfer-fee tokens: {d.transfer_fee.sum()}, not testable: {(~d.tested).sum()}, suspected: {(d.suspected != '').sum()}, "
        f"frozen below $100: {(d.frozen_since != '').sum()}")
    for name, g in (("dead pools", d[d.dead]), ("living pools", d[~d.dead])):
        if len(g):
            say(f"{name}: better than holding {(g.excess > 0).sum()} of {len(g)}, median excess {g.excess.median():+.4f}, "
                f"median return {g.return_lp.median():+.4f}, holding {g.return_hold.median():+.4f}")
    say(f"Days without a price for ETH or a dollar coin, filled: {missing[missing > 0].to_dict()}")
    say("\nFOR INFORMATION, not part of RULES.md")
    known = set(pd.read_csv(RAW / "known_pairs.csv").address)
    info = [version("all 100, rebase pools included", t), version("without the Mirror and UST pools", d[~d.base.str.startswith("UST") & (d.symbol != "UST")]),
            version("pools of the earlier 17 pairs", d[d.pool.isin(known)]), version("all other pools", d[~d.pool.isin(known)]),
            version("excess of less than 0.5 points left out", d[d.excess.abs() >= 0.005])]
    I = pd.DataFrame(info)[["version", "pools", "better", "share_better", "median_excess", "basket_per_year", "basket_hold_per_year"]]
    I.to_csv(OUT / "information.csv", index=False)
    say(I.round(4).to_string(index=False))
    say("\nALL POOLS\n" + t[["rank", "symbol", "base", "tvl_start", "tvl_end", "return_lp", "return_hold", "excess", "fees",
                             "best_day", "fee_best_day", "rebase", "transfer_fee", "tested", "dead", "worthless", "suspected"]]
        .round(4).to_string(index=False))
    (OUT / "pools_report.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
