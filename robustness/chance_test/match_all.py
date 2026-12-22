"""Cross-check EVERY source against every other (lots_long.csv, one line per source and lot), then group the copies of
each real lot and choose the main line: the house's own data first. Reads only. Run: python match_all.py
(--chance-test / --chance-test-2: same run with one group's dates moved by one year; every pair found then is false).

Two lines of two sources are the same lot when (same kind: bow / instrument; a house line with lot + price only,
kind 'any', pairs with either kind, by the LOT rule only):
  house  same house key when both give one (one side without house is allowed)
  date   both exact days: within 5 days; one side month only: same month, or one month off
  and one of:
  LOT    same lot number, both houses known and equal, AND the price ratio within 1.5 % of the sale's main
         ratio (3 % when the maker is also the same). A lot number alone is not enough: some houses restart their
         numbering every sale
  PRICE  the house's own line names NO maker and the other record names one: same exact day, same type, price on the
         sale's ratio, and only one such candidate on each side. Weakest rule
  MAKER  same maker (same ID, or names alike >= 85) AND a price that fits the sale: ratio = price A / price B in a
         currency both give. Ratio 1 (+-0.5 %) is accepted; any other ratio must be shared by 3 different makers of
         the same sale (4 when one month off), counted on clean pairs (one candidate each side)
  MONTH  a record with no house and the month only x a line with a house and an exact day (same month, same type):
         EXACTLY the same price (same currency, not converted) + one word of the maker's SURNAME in common, and one
         such candidate each side. The line joined this way is only a copy, never the main line
Each line is used once per pair of sources (best evidence first; a partner of the same type before one of another
type). Groups = lines linked directly or through other sources. Order of the main line: sources.py.
Outputs here: pairs.csv, groups.csv, summary.txt, conflicts.csv.
"""
import itertools, os, re, sys, unicodedata
from collections import defaultdict

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
CHANCE = any(a.startswith('--chance-test') for a in sys.argv)
NAME_SIM, DAYS = 85, 5
EXACT, LEVEL_TOL, SUPPORT, SUPPORT_OFF = 0.005, 0.004, 3, 4
LOT_MAKER_DEV, LOT_DEV = 0.03, 0.015      # lot-number pairs: price within 3 % / 1.5 % of the sale's ratio
sys.path.insert(0, HERE)
from sources import PRIORITY, NATIVE_CUR, HOUSE_SOURCES as HOUSE_SRC   # noqa: E402  the table of sources: sources.py
# PRIORITY: VIC, IH, AGU, SKN, BON, GH, HOU, CHR, TSC, TAR*, AMA* (* = native line of TAR / AMA), AMY, TAR, AMA, PRS, MAE
# HOUSE_SRC: the houses' own files (for the PRICE rule)
CURR = ['GBP', 'USD', 'EUR']
YB_FIRST_HOUSES = {'sothebys', 'christies', 'skinner', 'bonhams', 'phillips', 'gardiner_houlgate', 'butterfield_butterfield'}    # yearbook currency GBP / USD
# words of a maker name that do not name the maker (MONTH rule): the usual first names (the part after the comma of
# Tarisio's 'Surname, First', when more often a first name than a surname), and trade words
NAME_STOP = {'workshop', 'school', 'attributed', 'circle', 'family', 'studio', 'sons', 'figli', 'filles', 'brothers', 'bros',
             'violin', 'viola', 'cello', 'bow', 'italian', 'french', 'german', 'english', 'manner', 'after', 'copy'}
FIRST_NAMES = set()


def ascii_words(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    return re.findall(r'[a-z]{4,}', s)


def name_tokens(s):
    return frozenset(set(ascii_words(s)) - NAME_STOP - FIRST_NAMES)
DROP = re.compile(r'\b(attributed to|ascribed to|school of|workshop of|circle of|probably|possibly|labell?ed|'
                  r'bearing the label of|for|by|firm|the|and sons?|& sons?|& son|a|an|violin|viola|cello|bow|'
                  r'silver[- ]mounted|gold[- ]mounted|nickel[- ]mounted|mounted)\b')


def fold(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z& ]+', ' ', s.replace('&', ' & '))
    return ' '.join(DROP.sub(' ', s).split())


def load():
    d = pd.read_csv(os.path.join(HERE, 'lots_long.csv'), dtype=str, keep_default_na=False)
    d = d[d['sold'].eq('True') & d['kind'].ne('') & d['drop_reason'].eq('')].copy()
    for c in CURR + ['hammer']:
        d[c] = pd.to_numeric(d[c], errors='coerce')
    d['dt'] = pd.to_datetime(d['date'], errors='coerce')
    d = d[d['dt'].notna()].copy()
    d['nat'] = d['native'].eq('True')
    d['prio'] = [PRIORITY.index(s + '*') if n and s in ('TAR', 'AMA') else PRIORITY.index(s)
                 for s, n in zip(d['source'], d['nat'])]
    # The yearbook outranks the mixed sources' records only for the houses where it prints the price in GBP or USD (the
    # house's price with its premium). For French / Austrian / Italian houses it prints the price without the buyer's VAT,
    # so there the other record comes first
    yb_late = d['source'].eq('AMY') & ~d['house_key'].isin(YB_FIRST_HOUSES)
    d.loc[yb_late, 'prio'] = PRIORITY.index('AMA') + 0.5
    d['name_f'] = d['maker_name'].map(fold)
    first, sur = defaultdict(int), defaultdict(int)
    for n in d.loc[d['source'].eq('TAR'), 'maker_name'].unique():
        if ',' in n:
            a_, b_ = n.split(',', 1)
            for t in ascii_words(b_):
                first[t] += 1
            for t in ascii_words(a_):
                sur[t] += 1
    FIRST_NAMES.update(t for t in first if first[t] >= 3 and first[t] > sur[t])
    d['tok'] = d['maker_name'].map(name_tokens)
    # proven name -> Tarisio ID links for Amati and Maestronet
    nl = pd.read_csv(os.path.join(ROOT, '2_match', 'tarisio_x_amati', 'name_links_amati_to_tarisio.csv'), dtype=str,
                     keep_default_na=False)
    nl = nl[nl['link'].isin(['name', 'price+name', 'price']) & nl['tarisio_id'].ne('')]
    ama = {}
    for r in nl.itertuples():
        ama.setdefault(fold(r.amati_name_fixed), set()).add(r.tarisio_id)
    mp = pd.read_csv(os.path.join(ROOT, '2_match', 'maestronet_x_tarisio', 'pairs.csv'), dtype=str, keep_default_na=False)
    mae = mp.groupby(mp['m_maker'].map(fold))['t_maker_id'].agg(lambda s: set(s[s != '']))
    d['ids'] = [{i} if i else (ama.get(f, set()) if s == 'AMA' else mae.get(f, set()) if s == 'MAE' else set())
                for i, f, s in zip(d['maker_id'], d['name_f'], d['source'])]
    # monthly exchange rates from Tarisio's own triple prices (USD and EUR per GBP): last-resort comparison
    t = d[(d['source'] == 'TAR') & (d['GBP'] > 0)]
    ym = t['dt'].dt.year * 12 + t['dt'].dt.month
    fx_usd = (t['USD'] / t['GBP']).groupby(ym).median()
    fx_eur = (t['EUR'] / t['GBP']).groupby(ym).median()
    m0 = d['dt'].dt.year * 12 + d['dt'].dt.month
    fu = m0.map(fx_usd).ffill().bfill()
    fe = m0.map(fx_eur).ffill().bfill()
    d['GBPx'] = d['GBP'].where(d['GBP'] > 0, (d['USD'] / fu).where(d['USD'] > 0, d['EUR'] / fe))
    if CHANCE:   # move the dates of one side (Amati, Maestronet, Christie's, I&H) by one year
        moved = ['VIC', 'TSC', 'CHR', 'IH', 'MAE', 'AGU', 'SKN', 'BON', 'GH', 'HOU', 'AMY', 'PRS'] if '--chance-test-2' in sys.argv else ['AMA', 'MAE', 'CHR', 'IH']
        sh = d['source'].isin(moved)     # test 2 moves the other sources, so every pair of sources is tested once
        d.loc[sh, 'dt'] = d.loc[sh, 'dt'] + pd.DateOffset(years=1)
    d['month'] = d['dt'].dt.year * 12 + d['dt'].dt.month
    return d.reset_index(drop=True)


def price_pair(a, b):
    """Price ratio a / b in the currency both give (the native side's currency first)."""
    order = [c for c in (NATIVE_CUR.get(a.source), NATIVE_CUR.get(b.source)) if c] + CURR
    for c in order:
        pa, pb = getattr(a, c), getattr(b, c)
        if pa == pa and pb == pb and pa > 0 and pb > 0:
            return c, pa / pb, min(pa, pb)
    return '', np.nan, np.nan


COLS = ['house_key', 'dt', 'date_prec', 'month', 'lot', 'name_f', 'ids', 'source', 'type', 'kind', 'tok', 'tf'] + CURR + ['GBPx']
# tf = type_f(type), added by main() before candidates (once per line)


def candidates(A, B):
    """Candidate pairs between source frames A and B (same kind, house, date window), vectorised per month."""
    out = []
    for kind in ('bow', 'instrument'):
        # kind 'any' = a house line with lot + price only: it has no maker name
        # and no type, so only the LOT rule (same lot, price on the sale's ratio) can pair it, with either kind
        a_k, b_k = A[A['kind'].isin([kind, 'any'])], B[B['kind'].isin([kind, 'any'])]
        b_by_m = {m: g for m, g in b_k.groupby('month')}
        for m, ga in a_k.groupby('month'):
            parts = [b_by_m[x] for x in (m - 1, m, m + 1) if x in b_by_m]
            if not parts:
                continue
            gb = pd.concat(parts)
            na, nb = ga['name_f'].unique(), gb['name_f'].unique()
            sim = process.cdist(na, nb, scorer=fuzz.token_set_ratio, workers=-1)
            ia_n = pd.Series(range(len(na)), index=na)
            ib_n = pd.Series(range(len(nb)), index=nb)
            x = ga[COLS].reset_index().merge(gb[COLS].reset_index(), how='cross', suffixes=('_a', '_b'))
            hk_a, hk_b = x['house_key_a'], x['house_key_b']
            x = x[(hk_a == '') | (hk_b == '') | (hk_a == hk_b)]
            if x.empty:
                continue
            both_day = (x['date_prec_a'] == 'day') & (x['date_prec_b'] == 'day')
            gap = (x['dt_a'] - x['dt_b']).abs().dt.days
            off = (x['month_a'] - x['month_b']).abs()
            x = x.assign(off=np.where(both_day, 0, off))[np.where(both_day, gap <= DAYS, off <= 1)]
            if x.empty:
                continue
            s = sim[ia_n[x['name_f_a']].values, ib_n[x['name_f_b']].values]
            s = np.where((x['name_f_a'] == '') | (x['name_f_b'] == ''), 0, s)
            same_id = np.array([bool(p & q) for p, q in zip(x['ids_a'], x['ids_b'])])
            diff_id = np.array([bool(p and q) for p, q in zip(x['ids_a'], x['ids_b'])]) & ~same_id
            maker = same_id | ((s >= NAME_SIM) & ~diff_id)
            lot = ((x['lot_a'] != '') & (x['lot_a'] == x['lot_b']) & (x['house_key_a'] != '') &
                   (x['house_key_a'] == x['house_key_b'])).values
            # PRICE rule candidates: house line without maker x aggregator line, same day and type
            unnamed_a = x['source_a'].isin(HOUSE_SRC) & (x['name_f_a'] == '') & ~x['source_b'].isin(HOUSE_SRC)
            unnamed_b = x['source_b'].isin(HOUSE_SRC) & (x['name_f_b'] == '') & ~x['source_a'].isin(HOUSE_SRC)
            price = ((unnamed_a | unnamed_b) & (x['date_prec_a'] == 'day') & (x['date_prec_b'] == 'day')
                     & (x['dt_a'] == x['dt_b']) & (x['type_a'] == x['type_b'])
                     & (x['type_a'] != '')).values & ~maker & ~lot
            # MONTH rule candidates: Amati line with no house and the month only x a house line with an exact day, same
            # month, same type, one surname word in common
            # (hk_a / hk_b above are from before the house filter: read the columns again)
            amo_a = ((x['source_a'] == 'AMA') & (x['house_key_a'] == '') & (x['date_prec_a'] == 'month')
                     & (x['house_key_b'] != '') & (x['date_prec_b'] == 'day'))
            amo_b = ((x['source_b'] == 'AMA') & (x['house_key_b'] == '') & (x['date_prec_b'] == 'month')
                     & (x['house_key_a'] != '') & (x['date_prec_a'] == 'day'))
            month = ((amo_a | amo_b) & (x['month_a'] == x['month_b']) & (x['type_a'] != '') &
                     (x['tf_a'] == x['tf_b'])).values
            month &= np.array([bool(p & q) for p, q in zip(x['tok_a'], x['tok_b'])]) & ~maker & ~lot & ~price
            keep = maker | lot | price | month
            x = x[keep].assign(maker=maker[keep], lot=lot[keep], price=price[keep], sim=s[keep], same_id=same_id[keep],
                               month_rule=month[keep])
            if x.empty:
                continue
            # price ratio in a shared currency (native side's currency first)
            cur = pd.Series('', index=x.index)
            r = pd.Series(np.nan, index=x.index)
            low = pd.Series(np.nan, index=x.index)
            gap_p = pd.Series(np.nan, index=x.index)
            src_a, src_b = x['source_a'].iloc[0], x['source_b'].iloc[0]
            order = [c for c in (NATIVE_CUR.get(src_a), NATIVE_CUR.get(src_b)) if c] + CURR
            for c in list(dict.fromkeys(order)) + ['GBPx']:      # GBPx = converted at Tarisio's monthly rate
                pa, pb = x[c + '_a'], x[c + '_b']
                ok = (cur == '') & (pa > 0) & (pb > 0)
                cur[ok], r[ok], low[ok] = c, pa[ok] / pb[ok], np.minimum(pa[ok], pb[ok])
                gap_p[ok] = (pa[ok] - pb[ok]).abs()
            day_side = np.where(x['date_prec_a'] == 'day', x['dt_a'], x['dt_b'])
            sale_date = np.where((x['date_prec_a'] == 'day') | (x['date_prec_b'] == 'day'),
                                 pd.to_datetime(day_side).strftime('%Y-%m-%d'), x['month_a'].astype(str))
            house = np.where(x['house_key_a'] != '', x['house_key_a'], np.where(x['house_key_b'] != '',
                                                                                  x['house_key_b'], '?'))
            same_type = (x['tf_a'] == x['tf_b']) | (x['type_a'] == '') | (x['type_b'] == '')
            la, lb = (x[k].str.replace('*', '', regex=False).str.strip().str.lstrip('0').str.upper() for k in ('lot_a', 'lot_b'))
            lot_clash = (la != '') & (lb != '') & (la != lb)
            out.append(pd.DataFrame({'ia': x['index_a'].values, 'ib': x['index_b'].values, 'maker': x['maker'].values,
                                     'lot': x['lot'].values, 'price': x['price'].values, 'sim': x['sim'].values, 'same_id': x['same_id'].values,
                                     'same_type': same_type.values, 'lot_clash': lot_clash.values,
                                     'off': x['off'].values, 'cur': cur.values, 'ratio': r.values, 'low': low.values,
                                     'sale': pd.Series(house).str.cat(pd.Series(sale_date), sep=' ').values,
                                     'b_maker': x['name_f_b'].values,
                                     'any_kind': ((x['kind_a'] == 'any') | (x['kind_b'] == 'any')).values,
                                     'month_rule': x['month_rule'].values & (cur.values != 'GBPx') & (gap_p.values <= 0.5)}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(
        columns=['ia', 'ib', 'maker', 'lot', 'price', 'sim', 'same_id', 'same_type', 'lot_clash', 'off', 'cur', 'ratio', 'low', 'sale', 'b_maker',
                 'any_kind', 'month_rule'])


def type_f(t):
    """Type for the same-type preference: sizes and 'Double' left out (sources write them differently)."""
    return ' '.join(w for w in str(t).lower().split() if w not in ('small', 'double', '3/4', '1/2', '7/8'))


def accept(c):
    if c.empty:
        return c
    # MONTH-rule candidates (no maker, no lot evidence) are no candidates for the other rules: those count as before
    c = c[c['maker'] | c['lot'] | c['price'] | c['month_rule']].copy()
    ml = c[~c['price'] & (c['maker'] | c['lot'])]   # PRICE- and MONTH-rule candidates do not count here (rules as before)
    c['na'] = c['ia'].map(ml.groupby('ia').size()).fillna(0)
    c['nb'] = c['ib'].map(ml.groupby('ib').size()).fillna(0)
    c['clean'] = (c['na'] == 1) & (c['nb'] == 1) & c['maker']
    c['exact'] = ((c['ratio'] - 1).abs() <= EXACT) & (c['cur'] != 'GBPx')   # converted prices are never 'same'
    sup = np.zeros(len(c), dtype=int)
    exact_ok = np.zeros(len(c), dtype=bool)
    level = np.full(len(c), np.nan)          # the sale's main ratio: the clean pair ratio most makers share
    for _, g in c.groupby('sale'):
        pos = c.index.get_indexer(g.index)
        cl = g[g['clean'] & g['ratio'].notna()]
        exact_ok[pos] = cl['exact'].any()
        # support of each candidate = number of different makers among the sale's clean pairs whose ratio is within tol
        # of its own (one matrix per sale)
        if len(cl):
            codes, uniq = pd.factorize(cl['b_maker'])
            order = np.argsort(codes, kind='stable')
            starts = np.flatnonzero(np.r_[True, np.diff(codes[order]) != 0])
            cr = cl['ratio'].to_numpy(dtype=float)[order]
            gr, gl = g['ratio'].to_numpy(dtype=float), g['low'].to_numpy(dtype=float)
            for k in range(0, len(g), 2000):          # chunks: memory stays small on big sales
                r = gr[k:k + 2000, None]
                tol = LEVEL_TOL + 1 / np.where(gl[k:k + 2000] > 1, gl[k:k + 2000], np.where(gl[k:k + 2000] != gl[k:k + 2000], np.nan, 1))[:, None]
                with np.errstate(invalid='ignore', divide='ignore'):
                    near = np.abs(cr[None, :] / r - 1) <= tol
                sup[pos[k:k + 2000]] = (np.add.reduceat(near.astype(np.int32), starts, axis=1) > 0).sum(axis=1)
        if len(cl):
            s_cl = sup[c.index.get_indexer(cl.index)]
            if s_cl.max() >= SUPPORT or cl['exact'].any():
                best = cl.iloc[int(np.argmax(s_cl))]['ratio'] if s_cl.max() >= SUPPORT else 1.0
                level[pos] = best
    c['support'] = sup
    c['exact_ok'] = exact_ok
    c['level'] = level
    dev = (c['ratio'] / c['level'] - 1).abs()
    # a sale day with no ratio of its own (the same few makers many times, no clean pair) borrows the ratio of the other
    # days of the same sale (same house, same month), for lot + same maker only (with a lot number alone: false pairs)
    hm = c['sale'].str.extract(r'^(.+ \d{4}-\d\d)-\d\d$')[0]
    day_lv = c.loc[hm.notna()].groupby('sale')['level'].first()
    hm_lv = day_lv.groupby(day_lv.index.str[:-3]).median()
    borrowed = c['level'].isna() & hm.notna()
    # ... and for a house line with lot + price only (kind 'any': no maker on the house side,
    # so its days never have a ratio of their own); lot alone, price within 1.5 % of the ratio of the sale's other days
    dev_lot = dev.where(~borrowed, ((c['ratio'] / hm.map(hm_lv) - 1).abs()).where(c['maker'] | c['any_kind']))
    # ... a one-day sale has no other day to borrow from: price within 1.5 % of the copy's
    dev_lot = dev_lot.where(dev_lot.notna() | ~c['any_kind'], (c['ratio'] - 1).abs())
    need = np.where(c['off'] > 0, SUPPORT_OFF, SUPPORT)
    fits = (c['exact'] & c['exact_ok']) | (c['support'] >= need)
    # a lot number alone repeats from sale to sale: its price must sit on the sale's ratio
    lot_ok = c['lot'] & ((c['maker'] & (dev_lot <= LOT_MAKER_DEV)) | (dev_lot <= LOT_DEV))
    # same house + same lot + same maker + exactly the same price (same currency): always the same lot, whatever the
    # sale's ratio (many lots at equal prices can mislead the ratio)
    lot_ok = lot_ok | (c['lot'] & c['maker'] & c['exact'])
    c['rule'] = np.where(lot_ok & c['maker'], 'lot+maker', np.where(lot_ok, 'lot', np.where(
        c['maker'] & fits, np.where(c['exact'], 'maker+same price', 'maker+sale ratio'), '')))
    # PRICE rule: on the sale's ratio (rounding allowed), one candidate each side; lines already linked by a
    # stronger rule (e.g. the Thomassin bow at the same price) are no candidates
    strong = c[c['rule'] != '']
    on_level = c['price'] & (dev <= LEVEL_TOL + 1 / c['low'].clip(lower=1)) & \
        ~c['ia'].isin(strong['ia']) & ~c['ib'].isin(strong['ib'])
    pc = c[on_level]
    one = on_level & c['ia'].map(pc.groupby('ia').size()).eq(1) & c['ib'].map(pc.groupby('ib').size()).eq(1)
    c['rule'] = np.where((c['rule'] == '') & one, 'price in sale', c['rule'])
    # MONTH rule: one candidate each side among the lines no stronger rule has taken
    strong = c[c['rule'] != '']
    mo = c['month_rule'] & (c['rule'] == '') & ~c['ia'].isin(strong['ia']) & ~c['ib'].isin(strong['ib'])
    mc = c[mo]
    one_m = mo & c['ia'].map(mc.groupby('ia').size()).eq(1) & c['ib'].map(mc.groupby('ib').size()).eq(1)
    c['rule'] = np.where(one_m, 'month + price + name', c['rule'])
    c = c[c['rule'] != ''].copy()
    rank = {'lot+maker': 0, 'lot': 1, 'maker+same price': 2, 'maker+sale ratio': 3, 'price in sale': 4,
            'month + price + name': 5}
    # a partner of the same type wins over one of another type; another type is still allowed when there is no same-type
    # partner (sources mislabel viola / violin bows)
    # ... and among equal candidates, one with another lot number comes last
    c['score'] = c['rule'].map(rank) * 10 + (np.log(c['ratio'].fillna(1)).abs()) + c['off'] + 2 * ~c['same_type'].astype(bool) \
        + c['lot_clash'].astype(bool)
    used_a, used_b, keep = set(), set(), []
    cs = c.sort_values('score', kind='stable')                      # stable: equal twins keep their file order
    for i, ia, ib in zip(cs.index, cs['ia'], cs['ib']):
        if ia in used_a or ib in used_b:
            continue
        used_a.add(ia)
        used_b.add(ib)
        keep.append(i)
    return c.loc[keep]


def main():
    d = load()
    srcs = sorted(d['source'].unique())
    all_pairs = []
    for s1, s2 in itertools.combinations(srcs, 2):
        A, B = d[d['source'] == s1], d[d['source'] == s2]
        lo, hi = max(A['month'].min(), B['month'].min()) - 1, min(A['month'].max(), B['month'].max()) + 1
        A, B = A[A['month'].between(lo, hi)], B[B['month'].between(lo, hi)]
        if A.empty or B.empty:
            continue
        A, B = A.assign(tf=A['type'].map(type_f)), B.assign(tf=B['type'].map(type_f))
        c = accept(candidates(A, B))
        print(f'{s1} x {s2}: {len(c):,} pairs', dict(c['rule'].value_counts()) if len(c) else '', flush=True)
        if len(c):
            c['src_a'], c['src_b'] = s1, s2
            all_pairs.append(c)
    p = pd.concat(all_pairs, ignore_index=True)
    # links you confirmed (same_lot_links.csv: uid_a, uid_b, reason), e.g. one lot under two attributions
    ul = os.path.join(HERE, 'same_lot_links.csv')
    if os.path.exists(ul) and not CHANCE:
        pos = pd.Series(d.index, index=d['uid'])
        u = pd.read_csv(ul, dtype=str, keep_default_na=False)
        u = u[u['uid_a'].isin(pos.index) & u['uid_b'].isin(pos.index)]
        p = pd.concat([p, pd.DataFrame({'ia': pos[u['uid_a']].values, 'ib': pos[u['uid_b']].values,
                                        'rule': 'user link', 'ratio': np.nan, 'src_a': u['uid_a'].str[:3].str.rstrip(':').values,
                                        'src_b': u['uid_b'].str[:3].str.rstrip(':').values, 'sale': u['reason'].values})],
                      ignore_index=True)
    p['uid_a'], p['uid_b'] = d.loc[p['ia'], 'uid'].values, d.loc[p['ib'], 'uid'].values
    tag = ('_chance2' if '--chance-test-2' in sys.argv else '_chance') if CHANCE else ''
    p[['src_a', 'src_b', 'uid_a', 'uid_b', 'rule', 'cur', 'ratio', 'support', 'sim', 'same_id', 'off', 'sale']] \
        .to_csv(os.path.join(HERE, f'pairs{tag}.csv'), index=False, encoding='utf-8-sig')
    if CHANCE:
        print('CHANCE TEST: pairs found with dates moved one year (all false):', len(p),
              dict(p.groupby(['src_a', 'src_b']).size()))
        return

    # groups: join two groups only if they hold no line of the same source (identical lots of one sale, e.g.
    # three Lotte bows at 1 257 EUR in Vichy June 2011, must stay three lots); strongest evidence first
    # ... and never two different houses: a line without house linked to lots of two houses must not make them one lot
    parent = list(range(len(d)))
    srcs_of = {i: {s} for i, s in enumerate(d['source'])}
    houses_of = {i: ({h} if h else set()) for i, h in enumerate(d['house_key'])}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    rank = {'user link': -1, 'lot+maker': 0, 'lot': 1, 'maker+same price': 2, 'maker+sale ratio': 3,
            'price in sale': 4, 'month + price + name': 5}
    p = p.assign(_r=p['rule'].map(rank), _d=np.log(p['ratio'].fillna(1)).abs()).sort_values(['_r', '_d'], kind='stable')
    refused = []
    for i, a, b in zip(p.index, p['ia'], p['ib']):
        ra, rb = find(a), find(b)
        if ra == rb:
            continue
        if srcs_of[ra] & srcs_of[rb] or len(houses_of[ra] | houses_of[rb]) > 1:
            refused.append(i)
            continue
        parent[ra] = rb
        srcs_of[rb] |= srcs_of.pop(ra)
        houses_of[rb] |= houses_of.pop(ra)
    p['joined'] = ~p.index.isin(refused)
    d['group'] = [find(i) for i in range(len(d))]
    left = set(p.loc[refused, 'ia']) | set(p.loc[refused, 'ib'])
    d['refused_link'] = d.index.isin(left)
    # a month-only line joined by the MONTH rule is a copy, never the main line: the yearbook's or the house's line keeps
    # the maker wording, the day and the lot
    mj = p[(p['rule'] == 'month + price + name') & p['joined']]
    month_ama = set(mj.loc[mj['src_a'] == 'AMA', 'uid_a']) | set(mj.loc[mj['src_b'] == 'AMA', 'uid_b'])
    d.loc[d['uid'].isin(month_ama), 'prio'] = len(PRIORITY) + 1
    p[['src_a', 'src_b', 'uid_a', 'uid_b', 'rule', 'cur', 'ratio', 'support', 'sim', 'same_id', 'off', 'sale',
       'joined']].to_csv(os.path.join(HERE, 'pairs.csv'), index=False, encoding='utf-8-sig')
    # the yearbook's price wins a REAL disagreement with another record: a gap no buyer's premium explains (x 1.10-1.25,
    # the usual hammer / price-paid difference, is not one), no house line in the lot. Measured against the houses' own
    # documents the yearbook is the most accurate record. Agreeing lots keep the order of PRIORITY.
    d = d.sort_values(['group', 'prio', 'uid'])
    first = d[~d['group'].duplicated()].set_index('group')
    amy = d[d['source'].eq('AMY')].drop_duplicates('group').set_index('group')
    both = first.index.intersection(amy.index)
    r = first.loc[both, 'USD'] / amy.loc[both, 'USD']
    fees = [1.0, 1.10, 1.15, 1.175, 1.20, 1.25]
    fees += [1 / f for f in fees]
    premium = pd.concat([(r / f - 1).abs().le(0.03) for f in fees], axis=1).any(axis=1)
    with_house = set(d.loc[d['nat'], 'group'])
    switch = both[first.loc[both, 'source'].isin(['TAR', 'AMA', 'MAE']).values & r.notna().values & ~premium.values
                  & ~both.isin(with_house)]
    d.loc[d['source'].eq('AMY') & d['group'].isin(switch), 'prio'] = -1
    print(f'yearbook price kept over a disagreeing record: {len(switch)} lots')
    d = d.sort_values(['group', 'prio', 'uid'])
    d['main'] = ~d['group'].duplicated()
    g = d.groupby('group')
    d['sources'] = g['source'].transform(lambda s: '+'.join(sorted(set(s))))
    d['n_lines'] = g['uid'].transform('size')
    conf = d[d.groupby(['group', 'source'])['uid'].transform('size') > 1]
    d['only_here'] = (d['n_lines'] == 1) & ~d['refused_link']
    d[['group', 'main', 'uid', 'source', 'native', 'house_key', 'date', 'lot', 'maker_id', 'maker_name', 'type',
       'GBP', 'USD', 'EUR', 'sources', 'n_lines', 'refused_link', 'only_here']].to_csv(os.path.join(HERE, 'groups.csv'), index=False,
                                                          encoding='utf-8-sig')
    conf[['group', 'uid', 'source', 'house_key', 'date', 'lot', 'maker_name', 'GBP', 'USD', 'EUR']].to_csv(
        os.path.join(HERE, 'conflicts.csv'), index=False, encoding='utf-8-sig')

    lines = [f'{len(d):,} sold lines from {len(srcs)} sources -> {d["group"].nunique():,} distinct lots '
             f'({(d["n_lines"] > 1).sum():,} lines have a copy elsewhere).', '',
             'Pairs found (rule counts):']
    for (s1, s2), q in p.groupby(['src_a', 'src_b']):
        lines.append(f'  {s1} x {s2}: {len(q):,}  ' + ', '.join(f'{k} {v}' for k, v in q['rule'].value_counts().items()))
    lines += ['', 'Per source: lines | in a group with another source | kept as main line | only in this source'
              ' | alone but a link was refused (probably a copy of an identical lot)']
    for s, q in d.groupby('source'):
        lines.append(f'  {s}: {len(q):,} | {(q["n_lines"] > 1).sum():,} | {q["main"].sum():,} | '
                     f'{q["only_here"].sum():,} | {((q["n_lines"] == 1) & q["refused_link"]).sum():,}')
    lines += ['', f'Links refused (would put 2 lines of one source in a group): {len(refused):,}',
              f'Groups with 2 lines of the same source (should be 0): {conf["group"].nunique():,}']
    open(os.path.join(HERE, 'summary.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
