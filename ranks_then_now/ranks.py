#!/usr/bin/env python3
"""Makers' rank by median real price: London salerooms 1893-1911 against all houses 2010-26.

    python ranks.py                    checks the published result: counts from ranks_lots.csv, rho from the ranks in
                                       ranks_table.csv and ranks_table_dated.csv
    python ranks.py priced_lots.csv    rebuilds both tables from your own prices: ranks_lots.csv with a column
                                       price_usd added (price in US dollars of the sale date)

A maker is ranked with at least 3 lots in the first period and 5 in the second. Rank 1 = highest median; ties share
the higher rank. The 95% interval is a percentile bootstrap over makers (10,000 resamples, fixed seed).
"""
import ast
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
MIN_THEN, MIN_NOW = 3, 5
BASE_YEAR = 2023        # the ranks do not depend on it
N_BOOT, SEED = 10000, 20261109

# the CPI table of analyze.py, read without running it
src = (HERE.parent / 'analyze.py').read_text(encoding='utf-8')
CPI = ast.literal_eval(re.sub(r'#.*', '', re.search(r'CPI_INDEX\s*=\s*(\{.*?\})', src, re.S).group(1)))
years = sorted(CPI)


def cpi(y):
    if y in CPI:
        return CPI[y]
    lo, hi = max(k for k in years if k < y), min(k for k in years if k > y)
    return CPI[lo] + (CPI[hi] - CPI[lo]) * (y - lo) / (hi - lo)


def spearman(a, b):
    return np.corrcoef(pd.Series(a).rank(), pd.Series(b).rank())[0, 1]


def ranks(lots):
    """the ranked makers, sorted by rank in 2010-26; lots needs the column real (deflated price)"""
    then = lots[lots['period'] == '1893-1911'].groupby('maker_id')['real'].agg(['size', 'median'])
    now = lots[lots['period'] == '2010-2026'].groupby('maker_id')['real'].agg(['size', 'median'])
    t = then.join(now, lsuffix='_then', rsuffix='_now', how='inner')
    t = t[(t['size_then'] >= MIN_THEN) & (t['size_now'] >= MIN_NOW)].copy()
    t.columns = ['lots_1893_1911', 'median_1893_1911', 'lots_2010_2026', 'median_2010_2026']
    for c in ('1893_1911', '2010_2026'):
        t['rank_' + c] = t['median_' + c].rank(ascending=False, method='min').astype(int)
    t['change'] = t['rank_1893_1911'] - t['rank_2010_2026']        # + = rose
    t = t.sort_values('rank_2010_2026')
    return t


NAMES = ['All lots', 'Without the lots dated only to the month']
FILES = ['ranks_table.csv', 'ranks_table_dated.csv']
KEEP = ['maker_name', 'lots_1893_1911', 'rank_1893_1911', 'lots_2010_2026', 'rank_2010_2026', 'change']


def interval(a, b):
    """Spearman's rho of the two columns and its bootstrap 95% interval over makers (rows in table order)"""
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(N_BOOT):
        i = rng.integers(0, len(a), len(a))
        if len(set(a[i])) > 1 and len(set(b[i])) > 1:
            boot.append(spearman(a[i], b[i]))
    return spearman(a, b), np.percentile(boot, [2.5, 97.5])


def main():
    priced = sys.argv[1] if len(sys.argv) > 1 else None
    d = pd.read_csv(priced or HERE / 'ranks_lots.csv', dtype={'lot': str})
    if priced:
        d['real'] = d['price_usd'] * cpi(BASE_YEAR) / d['sale_date'].str[:4].astype(int).map(cpi)
    for label, name, lots in zip(NAMES, FILES, (d, d[d['date_to_month_only'] == 'no'])):
        if priced:
            t = ranks(lots)
            t.insert(0, 'maker_name', d.drop_duplicates('maker_id').set_index('maker_id')['maker_name'].reindex(t.index))
            t[KEEP].to_csv(HERE / name, encoding='utf-8', lineterminator='\n')
        else:
            t = pd.read_csv(HERE / name)
        rho, (lo, hi) = interval(t['rank_1893_1911'].to_numpy(), t['rank_2010_2026'].to_numpy())
        n = lots['period'].value_counts()
        print(f"{label}: {n['1893-1911']:,} lots in 1893-1911, {n['2010-2026']:,} in 2010-2026; "
              f"{len(t)} makers; Spearman's rho {rho:.2f} (95% {lo:.2f} to {hi:.2f}); "
              f"moved ten places or more: {(t['change'] >= 10).sum()} up, {(t['change'] <= -10).sum()} down")


if __name__ == '__main__':
    main()
