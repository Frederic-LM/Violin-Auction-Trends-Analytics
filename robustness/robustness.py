#!/usr/bin/env python3
"""The checks of ../ROBUSTNESS.md, sections 1 to 6, violins and violin bows apart.

    python robustness.py <lots.csv> [resamples]        (default 5000 resamples; writes robustness_results.md here)

<lots.csv>: one line per lot in the schema of ../all_violin_sales_template.csv (maker_id, Sale Date Standard, USD, Type,
Auction House), counted lots only, plus these columns:
    press               yes = an auction report of the 1857-1911 trade press
    single_record       yes = the lot rests on a single secondary record
    hammer_ratio        hammer price / price paid (hammer.py)
    left_out_for_price  yes = not counted only because of its price (section 3); such lines are used there alone
A row whose column is missing is skipped. Maker file: ../makers_meta.json. Estimator: ../analyze.py, unchanged except
the thresholds (section 2) and the growth window (section 1). The order of the lines matters for the bootstrap draws.
Needs pandas, numpy, scipy, matplotlib.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import analyze                                              # its CPI only

MAJOR = {"Sotheby's", "Christie's", "Phillips", "Bonhams", "Skinner", "Tarisio", "Ingles & Hayday"}
FAMILIES = [("Violins", "Violin"), ("Violin bows", "Violin Bow")]
WINDOW = "1975"
LONG_MIN = 5
FLOOR_USD, FLOOR_YEAR = 1000, 2026
SEED = 20261104

# analyze.py run in a temporary folder; np.polyfit is wrapped to record each maker's fit
CHILD = r'''
import builtins, sys, matplotlib
matplotlib.use("Agg"); builtins.input = lambda *a, **k: ""
sys.path.insert(0, ".")
import numpy as np
from scipy import stats
import analyze
analyze.MIN_SALES_REQUIRED, analyze.MIN_SPAN_REQUIRED = int(sys.argv[1]), int(sys.argv[2])
if sys.argv[3] == "no-window":
    analyze.SALES_FROM_YEAR = None
fits, real_poly = [], np.polyfit
def wrapped(x, y, deg, *a, **k):
    out = real_poly(x, y, deg, *a, **k)
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    se = float("nan")
    if n > 2:
        r = y - (out[0] * x + out[1])
        se = float(np.sqrt((r @ r) / (n - 2) / ((x - x.mean()) ** 2).sum()))
    fits.append([float(out[0]), se, float(stats.theilslopes(y, x)[0])])
    return out
analyze.np.polyfit = wrapped
g = analyze.load_and_process_data()[0]
real = fits[0::2]                       # analyze fits the real price, then the nominal one, for each maker
g = g.reset_index(drop=True)
g["slope"], g["se"], g["ts"] = [[f[i] for f in real] for i in range(3)]
g.to_csv("out.csv", index=False)
'''


def run(x, min_sales=10, min_span=15, window=True):
    """analyze.py on the lots x (one family)"""
    with tempfile.TemporaryDirectory() as t:
        shutil.copy(ROOT / "analyze.py", t)
        shutil.copy(ROOT / "makers_meta.json", t)
        x = x.copy()
        x["Type"] = "Violin"                      # analyze.py drops 'bow' types; one family per file
        x.to_csv(os.path.join(t, "all_violin_sales.csv"), index=False, encoding="utf-8-sig")
        Path(t, "child.py").write_text(CHILD, encoding="utf-8")
        subprocess.run([sys.executable, "child.py", str(min_sales), str(min_span), "window" if window else "no-window"],
                       cwd=t, check=True, capture_output=True)
        return pd.read_csv(os.path.join(t, "out.csv"))


def table_row(label, g, lots, regions=False):
    c = g["Real_CAGR_%"]
    reg = g.groupby("country")["Real_CAGR_%"].agg(["median", "size"])
    f = lambda k: f"{reg['median'][k]:.2f}" if k in reg.index else "-"
    row = (f"| {label} | {lots:,} | {len(g)} | {c.median():.2f} | {(c < -1).mean():.0%} | {c.between(-1, 1).mean():.0%} | "
           f"{(c > 1).mean():.0%} | {f('Italy')} | {f('France')} |")
    if regions:
        big = reg[reg["size"] >= 10]["median"].sort_values()
        row += f" {f'{big.index[-1]} / {big.index[0]}' if len(big) else ''} |"
    return row


def floor(d):
    cpi = lambda y: analyze.get_index_value(y, analyze.CPI_INDEX)
    year = d["Sale Date Standard"].str[:4].astype(int)
    return d[pd.to_numeric(d["USD"], errors="coerce") * year.map(lambda y: cpi(FLOOR_YEAR) / cpi(y)) >= FLOOR_USD]


def hammer(d):
    d = d.copy()
    for c in ("USD", "EUR", "GBP"):
        if c in d:
            d[c] = (pd.to_numeric(d[c], errors="coerce") * pd.to_numeric(d["hammer_ratio"], errors="coerce")).round(2)
    return d


def long_run(d):
    early = d.loc[d["Sale Date Standard"].lt("1950"), "maker_id"].value_counts()
    return d[d["maker_id"].isin(set(early[early >= LONG_MIN].index))]


# label, column needed, first day used ('' = every sale), choice of lots
VERSIONS = [
    ("Counted lots (the results)", None, WINDOW, lambda d: d),
    ("Seven major houses only (" + ", ".join(sorted(MAJOR)) + ")", None, WINDOW, lambda d: d[d["Auction House"].isin(MAJOR)]),
    ("Without lots resting on a single secondary record", "single_record", WINDOW, lambda d: d[d["single_record"] != "yes"]),
    ("Hammer prices", "hammer_ratio", WINDOW, hammer),
    (f"Lots of {FLOOR_USD} USD or more (in {FLOOR_YEAR} dollars, US consumer prices)", None, WINDOW, floor),
    ("Sales from 1970 on", None, "1970", lambda d: d),
    ("Each maker from their first sale", "press", "", lambda d: d[d["press"] != "yes"]),
    ("Same, with press reports 1857-1911", None, "", lambda d: d),
    (f"Long run: makers with {LONG_MIN}+ sales before 1950, from their first sale (press included)", None, "", long_run)]


# --- sections 5 and 6: standard errors and the bootstrap over auction sales
def deceased(meta):
    """analyze.py's rule, maker -> first year of activity"""
    out = {}
    for i, x in meta.items():
        b = pd.to_numeric(x.get("birth"), errors="coerce")
        d = pd.to_numeric(x.get("death"), errors="coerce")
        c = pd.to_numeric(x.get("century"), errors="coerce")
        if pd.isna(c) and b > 0:
            c = (b + 35) // 100 + 1
        if c == 21:
            continue
        if not (b > 0):
            out[i] = 0
        elif d > 0 or b + 85 < 2026:
            out[i] = b + 25
    return out


def fit_lots(d, meta):
    m = d.copy()
    m["mid"] = m["maker_id"].astype(int)
    start = deceased(meta)
    m = m[m["mid"].isin(start)]
    m["year"] = pd.to_numeric(m["Sale Date Standard"].str[:4], errors="coerce")
    m = m[(m["year"] >= 1975) & (m["year"] >= m["mid"].map(start))]
    usd = pd.to_numeric(m["USD"].str.replace(",", ""), errors="coerce")
    cpi = m["year"].map(lambda y: analyze.get_index_value(y, analyze.CPI_INDEX))
    m["y"] = np.log(usd * analyze.get_index_value(2026, analyze.CPI_INDEX) / cpi)
    m = m[(usd > 0) & np.isfinite(m["y"])]
    m["sale"] = m["Auction House"] + "|" + m["Sale Date Standard"]
    return m[["mid", "year", "y", "sale"]].reset_index(drop=True)


def fit(g):
    x, y = g["year"].to_numpy(float), g["y"].to_numpy(float)
    n = len(x)
    xc = x - x.mean()
    sxx = (xc ** 2).sum()
    b = (xc * (y - y.mean())).sum() / sxx
    u = y - y.mean() - b * xc
    se = np.sqrt((u @ u) / (n - 2) / sxx)
    # CR1, clusters = sales: Var(b) = sum_g (sum_i xc_i u_i)^2 / sxx^2 * G/(G-1) * (n-1)/(n-2)
    s = pd.Series(xc * u).groupby(g["sale"].to_numpy()).sum().to_numpy()
    G = len(s)
    cr = np.sqrt((s ** 2).sum() / sxx ** 2 * G / (G - 1) * (n - 1) / (n - 2)) if G > 1 else np.nan
    return b, se, cr


def rates(b):
    xc = b["year"] - b.groupby("mid")["year"].transform("mean")
    yc = b["y"] - b.groupby("mid")["y"].transform("mean")
    sl = (xc * yc).groupby(b["mid"]).sum() / (xc ** 2).groupby(b["mid"]).sum()
    return (np.exp(sl) - 1) * 100


def eligible(b):
    g = b.groupby("mid")["year"]
    n, span = g.size(), g.max() - g.min()
    return n[(n >= 10) & (span >= 15)].index


def agg(r, country):
    reg = r.groupby(country.reindex(r.index)).median()
    it, fr = reg.get("Italy", np.nan), reg.get("France", np.nan)
    return dict(makers=len(r), median=r.median(), lost=(r < -1).mean() * 100, held=r.between(-1, 1).mean() * 100,
                gained=(r > 1).mean() * 100, Italy=it, France=fr, diff=it - fr)


def precision(d, meta, country, rng, reps, violin):
    """(lines of section 5, lines of section 6) for one family"""
    d = fit_lots(d, meta)
    elig = eligible(d)
    base_lots = d[d["mid"].isin(elig)]
    f = pd.DataFrame({mid: fit(g) for mid, g in base_lots.groupby("mid")}, index=["b", "se", "cr"]).T
    rate = (np.exp(f["b"]) - 1) * 100
    se, cr = np.exp(f["b"]) * f["se"] * 100, np.exp(f["b"]) * f["cr"] * 100
    z_ols = ((rate - 1.96 * se) <= 0) & ((rate + 1.96 * se) >= 0)
    z_cr = ((rate - 1.96 * cr) <= 0) & ((rate + 1.96 * cr) >= 0)
    five = [f"- Standard error, median: conventional OLS {se.median():.2f} points, cluster-robust by sale {cr.median():.2f} "
            f"(ratio {np.nanmedian(cr / se):.2f}).",
            f"- 95 % interval includes zero: OLS {z_ols.sum()} makers ({z_ols.mean():.0%}), cluster-robust {z_cr.sum()} "
            f"({z_cr.mean():.0%})."]
    base = agg(rate, country)
    codes, uniq = pd.factorize(d["sale"].to_numpy())
    order = np.argsort(codes, kind="stable")
    starts = np.searchsorted(codes[order], np.arange(len(uniq)))
    ends = np.append(starts[1:], len(order))
    A, B = [], []
    in_base = d["mid"].isin(elig).to_numpy()
    for _ in range(reps):
        pick = rng.integers(0, len(uniq), len(uniq))
        rows = np.concatenate([order[starts[i]:ends[i]] for i in pick])
        b = d.iloc[rows]
        ra = rates(b[in_base[rows]])
        ra = ra[b[in_base[rows]].groupby("mid")["year"].nunique().reindex(ra.index) >= 2]
        A.append(agg(ra, country))
        B.append(agg(rates(b[b["mid"].isin(eligible(b))]), country))
    A, B = pd.DataFrame(A), pd.DataFrame(B)
    q = lambda s: f"{s.quantile(.025):.2f} to {s.quantile(.975):.2f}"
    row = lambda lbl, k, fmt=".2f": (f"| {lbl} | {base[k]:{fmt}} | ± {A[k].std():.2f} ({q(A[k])}) | "
                                     f"± {B[k].std():.2f} ({q(B[k])}) |")
    six = ["| Figure | Result | A: makers kept, SD (2.5-97.5 %) | B: selection rerun, SD (2.5-97.5 %) |", "|---|---|---|---|",
           f"| Makers measured | {base['makers']} | {base['makers']} | ± {B['makers'].std():.0f} ({q(B['makers'])}) |",
           row("Median growth (% a year)", "median"), row("Lost more than 1 % a year (% of makers)", "lost", ".1f"),
           row("Within 1 % (% of makers)", "held", ".1f"), row("Gained more than 1 % (% of makers)", "gained", ".1f")]
    if violin:
        six += [row("Italy, median", "Italy"), row("France, median", "France"), row("Italy minus France", "diff"),
                f"| Italy above France | | in {(A['diff'] > 0).mean():.1%} of resamples | in {(B['diff'] > 0).mean():.1%} |"]
    else:
        six += [row("France, median", "France")]
    return five, six


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 5000
    m = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False, encoding="utf-8-sig")
    m = m[m["maker_id"].str.fullmatch(r"\d+")]
    left = m["left_out_for_price"] == "yes" if "left_out_for_price" in m else pd.Series(False, index=m.index)
    meta = {int(x["maker_id"]): x for x in json.load(open(ROOT / "makers_meta.json", encoding="utf-8-sig"))
            if x.get("maker_id") is not None}
    country = pd.Series({i: x.get("country") for i, x in meta.items()})
    rng = np.random.default_rng(SEED)
    head = ["| Data | Lots | Makers | Median | Lost > 1 %/yr | Within 1 % | Gained > 1 % | Italy | France | Top / bottom region |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    head2 = ["| Data | Lots | Makers | Median | Lost > 1 % | Within 1 % | Gained > 1 % | Italy | France |",
             "|---|---|---|---|---|---|---|---|---|"]
    S = {k: [] for k in range(1, 7)}
    results, dec = {}, []
    for fam, typ in FAMILIES:
        d = m[~left & (m["Type"] == typ)]
        S[1] += [f"### {fam}", ""] + head
        for label, col, start, choose in VERSIONS:
            if col and col not in m:
                continue
            x = choose(d[d["Sale Date Standard"].ge(start)])
            S[1].append(table_row(label, run(x, window=False), len(x), regions=True))
            print(fam, "-", label, flush=True)
        S[1].append("")

        base = d[d["Sale Date Standard"].ge(WINDOW)]
        S[2] += [f"### {fam}", ""] + head2
        for ms, sp in ((5, 10), (10, 15), (15, 15), (20, 20)):
            g = run(base, ms, sp)
            S[2].append(table_row(f"{ms} sales over {sp} years" + (" (the results)" if (ms, sp) == (10, 15) else ""),
                                  g, len(base)))
            if (ms, sp) == (10, 15):
                g0 = results[typ] = g
        S[2].append("")

        ex = m[(m["Type"] == typ) & m["Sale Date Standard"].ge(WINDOW)]
        g = run(ex)
        j = g0.merge(g, on="maker_id")
        move = j["Real_CAGR_%_y"] - j["Real_CAGR_%_x"]
        S[3] += [f"### {fam}", ""] + head2 + [
            table_row("Counted lots (the results)", g0, len(base)),
            table_row(f"+ {len(ex) - len(base)} lots left out for their price", g, len(ex)), "",
            f"Makers in both: {len(j)}; median change of a maker's rate {move.median():+.3f} points; "
            f"{(move.abs() > 0.5).sum()} makers move by more than 0.5 point.", ""]

        five, six = precision(d, meta, country, rng, reps, typ == "Violin")
        hi, lo = (g0["slope"] + 1.96 * g0["se"]) * 100, (g0["slope"] - 1.96 * g0["se"]) * 100
        lost, gained = g0["Real_CAGR_%"] < -1, g0["Real_CAGR_%"] > 1
        ts = (np.e ** g0["ts"] - 1) * 100
        five += [f"- 'Lost more than 1 %': {lost.sum()} makers, of whom {(lost & (hi < 0)).sum()} have the whole interval below "
                 f"zero; 'gained more than 1 %': {gained.sum()}, of whom {(gained & (lo > 0)).sum()} have it above zero.",
                 f"- Theil-Sen (robust slope): median {ts.median():.2f} (OLS {g0['Real_CAGR_%'].median():.2f}); lost / within / "
                 f"gained {(ts < -1).mean():.0%} / {ts.between(-1, 1).mean():.0%} / {(ts > 1).mean():.0%}; rank correlation "
                 f"with OLS {ts.corr(g0['Real_CAGR_%'], method='spearman'):.2f}."]
        S[5] += [f"### {fam}", ""] + five + [""]
        S[6] += [f"### {fam}", ""] + six + [""]

    S[4] = ["| Makers | Violins: makers | Median | Lost / within / gained | Italy | France | Violin bows: makers | Median |",
            "|---|---|---|---|---|---|---|---|"]
    for label, keep in [("All measured (the results)", lambda x: True),
                        ("Birth or death year known (no-date makers out)", lambda x: bool(x.get("birth") or x.get("death"))),
                        ("Death year known only", lambda x: bool(x.get("death")))]:
        out = []
        for _, typ in FAMILIES:
            g = results[typ]
            g = g[g["maker_id"].map(lambda i: keep(meta.get(i, {})))]
            r = g["Real_CAGR_%"]
            reg = g.groupby("country")["Real_CAGR_%"].median()
            out.append((len(g), r.median(), f"{(r < -1).mean():.0%} / {r.between(-1, 1).mean():.0%} / {(r > 1).mean():.0%}",
                        reg.get("Italy", float("nan")), reg.get("France", float("nan"))))
        v, b = out
        S[4].append(f"| {label} | {v[0]} | {v[1]:.2f} | {v[2]} | {v[3]:.2f} | {v[4]:.2f} | {b[0]} | {b[1]:.2f} |")

    titles = {1: "The results under other data choices", 2: "Eligibility threshold", 3: "Implausibly cheap lots put back",
              4: "Which makers count as deceased", 5: "Precision of each maker's rate", 6: "Precision of the summary figures"}
    L = []
    for k in range(1, 7):
        L += [f"## {k}. {titles[k]}", ""] + S[k] + [""]
    (HERE / "robustness_results.md").write_text("\n".join(L), encoding="utf-8", newline="\n")
    print("->", HERE / "robustness_results.md")


if __name__ == "__main__":
    main()
