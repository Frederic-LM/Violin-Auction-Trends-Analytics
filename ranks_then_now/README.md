# Makers' rank, then and now

Makers' standing at the London salerooms of 1893-1911 against their standing in 2010-26, by median real price.
Data version 1.25 (frozen 19 December 2026).

## Files

- `ranks_lots.csv`: every counted violin lot behind the ranks, one line per lot. **Prices are not included**: the
  lots come from sources whose terms of use do not clearly allow them to be redistributed as a price list.

  | Column | Meaning |
  |---|---|
  | `period` | `1893-1911` (Puttick & Simpson, Glendining, Christie's and Sotheby's, London) or `2010-2026` (every house) |
  | `maker_id`, `maker_name` | the maker (one name per ID) |
  | `sale_date` | day of the sale |
  | `date_to_month_only` | `yes` when the lot is known only from a secondary record dated to the month (the day in `sale_date` is then not exact) |
  | `auction_house`, `lot` | where it sold (`lot` empty when not recorded) |

- `ranks_table.csv`: one line per ranked maker: lots and rank in each period, and the change (+ = rose).
- `ranks_table_dated.csv`: the same without the lots dated only to the month.
- `ranks.py`: `python ranks.py` checks the counts, rho and its interval from these files. To rebuild the tables,
  add your own prices to the list (column `price_usd`, US dollars of the sale date) and run
  `python ranks.py priced_lots.csv`; prices are deflated with the US CPI table of `../analyze.py`.

Counted lots follow the rules of [METHODOLOGY.md](../METHODOLOGY.md): accepted attributions, house known. Paris
salerooms are not part of the first period. The auction houses' own wording of the lots is in the
[Historical Violin Trade Datasets](https://github.com/Frederic-LM/Historical-Violin-Trade-Datasets).

## Results

A maker is ranked with at least three lots in the first period and five in the second.

| | Lots 1893-1911 | Lots 2010-26 | Makers | Spearman's rho |
|---|---|---|---|---|
| All lots | 686 | 14,723 | 53 | 0.82 (95% 0.69 to 0.89) |
| Without the lots dated only to the month | 686 | 12,798 | 53 | 0.83 (95% 0.70 to 0.90) |

The first-period medians rest on few lots (3 to 42 a maker), so a single rank in that period is imprecise.
