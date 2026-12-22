"""THE table of sources: one line per source code of lots_long.csv. match_all.py takes its lists from here.

Kinds:
  house   the house's own file (website results, printed lists): always native, wins over every record
  mixed   a house's archive that also records OTHER houses' sales (Tarisio, Amati): native for its own sales only
  record  a compiled record or a press report: never native (secondary; cross-checked when two agree)

The ORDER of the table is the priority of the main line: houses first, then the own sales of the mixed sources, then
the yearbook, then the mixed sources' records of other houses, then the other records.
"""

# code, name in the master's texts, kind, currency of its prices when it has one for every lot (else None)
SOURCES = [
    ('VIC', 'Vichy', 'house', 'EUR'),
    ('IH', 'I&H', 'house', 'GBP'),
    ('AGU', 'Aguttes', 'house', 'EUR'),
    ('SKN', 'Skinner', 'house', 'USD'),
    ('BON', 'Bonhams', 'house', 'GBP'),
    ('GH', 'Gardiner Houlgate', 'house', 'GBP'),
    ('HOU', 'house (given by the user)', 'house', None),      # one file per house: the currency is in the file
    ('CHR', "Christie's", 'house', 'USD'),
    ('TSC', 'Tarisio', 'house', None),                        # Tarisio's own recent sales (scraper): USD / GBP / EUR
    ('TAR', 'Tarisio', 'mixed', None),
    ('AMA', 'Amati', 'mixed', None),
    ('AMY', 'Amighetti yearbook', 'record', None),
    ('PRS', 'press (The Violin Times, The Cremona)', 'record', None),
    ('MAE', 'Maestronet', 'record', None),
]

SOURCE_NAME = {code: name for code, name, _, _ in SOURCES}
HOUSE_SOURCES = {code for code, _, kind, _ in SOURCES if kind == 'house'}       # the houses' own files
MIXED_SOURCES = [code for code, _, kind, _ in SOURCES if kind == 'mixed']
RECORD_SOURCES = [code for code, _, kind, _ in SOURCES if kind == 'record']
# currency of a house file's prices (None = given lot by lot): the first currency match_all.py compares prices in
NATIVE_CUR = {code: cur for code, _, kind, cur in SOURCES if kind == 'house'}
# main line of a lot, best first; 'TAR*' / 'AMA*' = the native lines of a mixed source (its own sales)
# The yearbook (AMY) comes before the mixed sources' records of OTHER houses' sales: it prints the house's own words and
# price and is the most accurate record. It never outranks a house file or a mixed source's OWN sales (TAR* / AMA*).
# Only for the houses where it prints GBP / USD (YB_FIRST_HOUSES in match_all.py).
PRIORITY = ([code for code, _, kind, _ in SOURCES if kind == 'house'] + [code + '*' for code in MIXED_SOURCES]
            + ['AMY'] + MIXED_SOURCES + [code for code in RECORD_SOURCES if code != 'AMY'])

if __name__ == '__main__':
    print('priority:', ' > '.join(PRIORITY))
    for code, name, kind, cur in SOURCES:
        print(f'  {code:4} {kind:7} {cur or "-":4} {name}')
