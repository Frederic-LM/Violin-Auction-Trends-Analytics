#!/usr/bin/env python3
"""Hammer price / price paid for each lot, from the house's own figures first (column hammer_ratio of robustness.py).

Per lot, the first that applies:
  house hammer        the house gives the hammer
  sale measured       the sale's own premium factor, measured on its prices: the factor (FACTORS) that turns most of
                      them into round hammers (multiples of 50 from 1 000, of 10 from 100, of 5 below), >= 5 lots with
                      the price in the sale currency, >= 60 % of them round and 20 points above the next factor
  house nearby        the same house's factor measured on its nearest clear sale (within 3 years)
  general schedule    the big houses' lower-tier premium of the year
Needs, per lot: Price Native (price paid, sale currency), Hammer Price (when the house gives it), Auction House,
Sale Date Standard, Currency. The factors are measured on every lot of a sale, counted or not.
"""
import numpy as np
import pandas as pd

FACTORS = [1.0, 1.10, 1.12, 1.15, 1.17, 1.175, 1.18, 1.195, 1.2, 1.2392, 1.24, 1.25, 1.258, 1.26, 1.264, 1.27, 1.276,
           1.28, 1.3]
NEAR_YEARS = 3


def premium(year):
    """Big houses' lower-tier buyer's premium: none before Sept. 1975, 10 %, 15 % from 1993, 17.5 % assumed 2000-01,
    20 % from 2002, 25 % from 2008, 27 % from 2025."""
    if year < 1975:
        return 0.0
    for last, p in ((1992, 0.10), (1999, 0.15), (2001, 0.175), (2007, 0.20), (2024, 0.25)):
        if year <= last:
            return p
    return 0.27


def _num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.replace(" ", ""), errors="coerce")


def _round(h):
    step = np.where(h >= 1000, 50, np.where(h >= 100, 10, 5))
    return np.abs(h - np.round(h / step) * step) <= 0.6


def sale_factors(m):
    """{(house, day, currency): factor} for the sales whose factor is clear."""
    pn = _num(m["Price Native"])
    ok = (pn > 0) & m["Currency"].ne("") & m["Auction House"].ne("")
    res = {}
    for key, v in pn[ok].groupby([m.loc[ok, "Auction House"], m.loc[ok, "Sale Date Standard"], m.loc[ok, "Currency"]]):
        v = v.values
        if len(v) < 5:
            continue
        sc = {f: float(_round(v / f).mean()) for f in FACTORS}
        best = max(sc, key=sc.get)
        if sc[best] >= 0.6 and sc[best] >= max(s for f, s in sc.items() if f != best) + 0.2:
            res[key] = best
    return res


def hammer_ratio(x, factors):
    """(hammer / price paid per lot of x, how it was found)"""
    pn, ham = _num(x["Price Native"]), _num(x["Hammer Price"])
    house_r = (ham / pn).where((ham > 0) & (pn > 0) & (ham <= pn))
    day = pd.to_datetime(x["Sale Date Standard"], errors="coerce")
    by_house = {}
    for (h, d, c), f in factors.items():
        by_house.setdefault(h, []).append((pd.Timestamp(d), f))
    ratio, how = [], []
    for hr, h, d, ds, c in zip(house_r, x["Auction House"], day, x["Sale Date Standard"], x["Currency"]):
        if hr == hr:
            ratio.append(hr); how.append("house hammer"); continue
        f = factors.get((h, ds, c))
        if f:
            ratio.append(1 / f); how.append("sale measured"); continue
        near = [(abs((t - d).days), g) for t, g in by_house.get(h, []) if d == d and abs((t - d).days) <= NEAR_YEARS * 365]
        if near:
            ratio.append(1 / min(near)[1]); how.append("house nearby"); continue
        ratio.append(1 / (1 + premium(d.year)) if d == d else 1.0); how.append("general schedule")
    return pd.Series(ratio, index=x.index), pd.Series(how, index=x.index)
