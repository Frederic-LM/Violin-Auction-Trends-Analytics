# The code behind ROBUSTNESS.md

The tables of [ROBUSTNESS.md](../ROBUSTNESS.md), data version 1.25.

- `robustness.py` (sections 1 to 6): `python robustness.py <lots.csv>`. The lots file has the schema of
  `../all_violin_sales_template.csv` plus four flag columns, described at the top of the script. **It is not
  published**: it holds lot prices (see `../ranks_then_now/README.md`). With your own lots in that schema, every
  row whose columns are present is computed. The 5,000 bootstrap resamples take a few minutes.
- `house_effects.py` (section 8): `python house_effects.py <lots.csv>`, the same lots file (not published).
- `hammer.py`: the hammer price of each lot (column `hammer_ratio`).
- `chance_test/` (section 7): the matcher (`match_all.py`, `sources.py`) and `chance_rates.py`. They are published
  to show the rules; they cannot be run from the public files, since their input is every source's own lines.

Needs pandas, numpy, scipy, matplotlib (and rapidfuzz for the matcher).
