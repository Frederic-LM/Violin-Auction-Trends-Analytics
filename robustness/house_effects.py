#!/usr/bin/env python3
"""Does the change in the mix of auction houses after 2000 pull the makers' rates down?

Put this file in the robustness/ folder of Violin-Auction-Trends-Analytics, next to robustness.py, and run:

    python house_effects.py <lots.csv>          (the same counted-lots file as robustness.py; about a minute)

It prints, for violins sold from 1975 on (writes house_effects_results.md here):
  1. the principal result (a check: it must give 656 makers, median 0.57, Italy 1.65, France -0.28);
  2. the same with auction-house effects common to all makers: log real price = maker + maker's trend + house;
  3. the slope inside each house only: every maker's lots compared with the same maker's lots at the same house
     (makers keeping at least 15% of the spread of their sale years), and the same makers without house effects;
  4. the upper tail: lots over 10 times the median of the maker's other sales within 10 years AND over twice the dearest
     of them left out (at least five such sales), the mirror of the rule for implausibly cheap lots.
"""
import json
import sys

import numpy as np
import pandas as pd

from robustness import HERE, ROOT, WINDOW, agg, eligible, fit_lots, rates

MIN_SPREAD = 0.15


def pct(b):
    return (np.exp(b) - 1) * 100


def common_house(d, tol=1e-7, rounds=2000):
    """maker effect + maker slope + one effect per house, by alternating least squares"""
    x = d["year"] - d.groupby("mid")["year"].transform("mean")
    sxx = (x * x).groupby(d["mid"]).sum()
    n = d["house"].value_counts()
    h = pd.Series(0.0, index=n.index)
    for _ in range(rounds):
        y = d["y"] - d["house"].map(h)
        ym = y.groupby(d["mid"]).transform("mean")
        b = (x * (y - ym)).groupby(d["mid"]).sum() / sxx
        new = (d["y"] - ym - d["mid"].map(b) * x).groupby(d["house"]).mean().reindex(n.index)
        new -= np.average(new, weights=n)
        done = (new - h).abs().max() < tol
        h = new
        if done:
            return pct(b), h, n
    sys.exit("house effects: no convergence")


def within_house(d):
    key = [d["mid"], d["house"]]
    x = d["year"] - d["year"].groupby(key).transform("mean")
    y = d["y"] - d["y"].groupby(key).transform("mean")
    sxx = (x * x).groupby(d["mid"]).sum()
    full = ((d["year"] - d.groupby("mid")["year"].transform("mean")) ** 2).groupby(d["mid"]).sum()
    keep = sxx / full > MIN_SPREAD
    return pct((x * y).groupby(d["mid"]).sum()[keep] / sxx[keep])


def too_dear(d):
    out = pd.Series(False, index=d.index)
    for _, g in d.groupby("mid"):
        if len(g) < 6:
            continue
        year, y = g["year"].to_numpy(), g["y"].to_numpy()
        for i, idx in enumerate(g.index):
            near = np.abs(year - year[i]) <= 10
            near[i] = False
            if near.sum() >= 5 and y[i] > np.log(10) + np.median(y[near]) and y[i] > np.log(2) + y[near].max():
                out[idx] = True
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    m = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False, encoding="utf-8-sig")
    m = m[m["maker_id"].str.fullmatch(r"\d+") & (m["Type"] == "Violin") & m["Sale Date Standard"].ge(WINDOW)]
    if "left_out_for_price" in m:
        m = m[m["left_out_for_price"] != "yes"]
    meta = {int(x["maker_id"]): x for x in json.load(open(ROOT / "makers_meta.json", encoding="utf-8-sig"))
            if x.get("maker_id") is not None}
    country = pd.Series({i: x.get("country") for i, x in meta.items()})
    pool = fit_lots(m, meta)
    pool["house"] = pool["sale"].str.split("|").str[0]
    d = pool[pool["mid"].isin(eligible(pool))]

    L = ["| Data | Lots | Makers | Median | Lost > 1 % | Within 1 % | Gained > 1 % | Italy | France |", "|" + "---|" * 9]

    def row(label, r, lots):
        a = agg(r, country)
        L.append(f"| {label} | {lots:,} | {a['makers']} | {a['median']:.2f} | {a['lost']:.0f}% | {a['held']:.0f}% | "
                 f"{a['gained']:.0f}% | {a['Italy']:.2f} | {a['France']:.2f} |")

    base = rates(d)
    row("Counted lots (the results)", base, len(d))
    r, h, n = common_house(d)
    row("Auction-house effects", r, len(d))
    w = within_house(d)
    row("Slope inside each house", w, int(d["mid"].isin(w.index).sum()))
    row("  the same makers, no house effect", base.reindex(w.index), int(d["mid"].isin(w.index).sum()))
    dear = too_dear(pool)
    e = pool[~dear]
    e = e[e["mid"].isin(eligible(e))]
    row(f"Without {int(dear.sum())} implausibly dear lots", rates(e), len(e))
    L += ["", "House effects (log points, houses with 300 lots or more): "
          + ", ".join(f"{k} {v:+.2f}" for k, v in h[n >= 300].sort_values().items())]
    text = "\n".join(L)
    print(text)
    (HERE / "house_effects_results.md").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
