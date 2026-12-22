#!/usr/bin/env python3
"""The rates of ../../ROBUSTNESS.md section 7, from the three pair files match_all.py writes:

    python match_all.py                  -> pairs.csv          (the real run)
    python match_all.py --chance-test    -> pairs_chance.csv   (one group of sources moved one year: all pairs false)
    python match_all.py --chance-test-2  -> pairs_chance2.csv  (the other group moved)
    python chance_rates.py
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
MOVED_1 = {"AMA", "MAE", "CHR", "IH"}
MOVED_2 = {"VIC", "TSC", "CHR", "IH", "MAE", "AGU", "SKN", "BON", "GH", "HOU", "AMY", "PRS"}


def main():
    r = pd.read_csv(HERE / "pairs.csv", usecols=["src_a", "src_b", "rule"], low_memory=False)
    c1 = pd.read_csv(HERE / "pairs_chance.csv", usecols=["src_a", "src_b"])
    c2 = pd.read_csv(HERE / "pairs_chance2.csv", usecols=["src_a", "src_b"])
    r = r[r["rule"] != "user link"]                       # links confirmed by hand
    key = lambda d: d[["src_a", "src_b"]].min(axis=1) + " x " + d[["src_a", "src_b"]].max(axis=1)
    rk, k1, k2 = key(r), key(c1), key(c2)
    tested = lambda q, moved: (q.split(" x ")[0] in moved) != (q.split(" x ")[1] in moved)
    rows = []
    for q, n in rk.value_counts().items():
        f = (k1 == q).sum() if tested(q, MOVED_1) else ((k2 == q).sum() if tested(q, MOVED_2) else None)
        if f is not None:
            rows.append((q, n, f))
    d = pd.DataFrame(rows, columns=["pair", "real", "chance"])
    d["pct"] = 100 * d["chance"] / d["real"]
    print(f"All pairs of sources tested: {100 * d['chance'].sum() / d['real'].sum():.2f} %")
    print(f"Largest pair of sources: {d.sort_values('real').iloc[-1]['pct']:.2f} %; highest among pairs with at least "
          f"1 000 accepted matches: {d[d['real'] >= 1000]['pct'].max():.2f} %")


if __name__ == "__main__":
    main()
