# Results, data version 1.25

Frozen 2026-12-19. Every figure below is computed from that version (`tools/release/figures.py`); the per-maker lists are
`maker_cagr_master_list.csv` (violins) and `maker_cagr_master_list_bows.csv` (violin bows). Violins and bows are
measured separately and never mixed.

Real growth = the yearly growth of a maker's prices after inflation (2026 US dollars, US CPI, buyer's premium
included), the slope of a straight line fitted to the logarithm of the price against the year of sale. It is
measured on the sales from 1975 on for every maker, so that makers can be compared. Only deceased makers with
at least 10 counted sales over at least 15 years are measured. Method: [METHODOLOGY.md](METHODOLOGY.md).

## Violins

656 makers measured, out of 3,909 with at least one counted sale. Median real growth: **0.57 % a year**.

| Fate | Makers | Share |
|---|---|---|
| Lost real value (below -1 % a year) | 113 | 17.2 % |
| Roughly held (-1 % to +1 %) | 271 | 41.3 % |
| Gained real value (above +1 %) | 272 | 41.5 % |

246 makers (37.5 %) are below zero; 146 above +2 %, 39 below -2 %.

| Region | Median growth (% a year) | Makers |
|---|---|---|
| Italy | 1.65 | 205 |
| Benelux | 0.88 | 11 |
| UK & Ireland | 0.58 | 102 |
| Central Europe | 0.32 | 106 |
| World (Rest of) | 0.24 | 6 |
| North America | 0.20 | 25 |
| France | -0.28 | 201 |

| Century of the maker | Median growth (% a year) | Makers |
|---|---|---|
| 17th c. | 1.83 | 19 |
| 18th c. | 1.08 | 121 |
| 19th c. | 0.39 | 196 |
| 20th c. | 0.31 | 318 |

Region and century (cells with at least 10 makers):

| Region | Century | Median growth (% a year) | Makers |
|---|---|---|---|
| Central Europe | 18th c. | 0.42 | 29 |
| Central Europe | 19th c. | 0.76 | 30 |
| Central Europe | 20th c. | -0.08 | 46 |
| France | 18th c. | 0.31 | 23 |
| France | 19th c. | -0.00 | 92 |
| France | 20th c. | -0.84 | 85 |
| Italy | 17th c. | 1.92 | 16 |
| Italy | 18th c. | 1.87 | 45 |
| Italy | 19th c. | 2.46 | 24 |
| Italy | 20th c. | 1.34 | 120 |
| North America | 20th c. | 0.17 | 19 |
| UK & Ireland | 18th c. | 1.30 | 21 |
| UK & Ireland | 19th c. | 0.37 | 42 |
| UK & Ireland | 20th c. | 0.36 | 39 |

Long run: 41 makers have at least 5 sales before 1950; their growth over all their sales is shown on the website as a second line (not used in the figures above).

## Violin bows

198 makers measured, out of 786 with at least one counted sale. Median real growth: **0.88 % a year**.

| Fate | Makers | Share |
|---|---|---|
| Lost real value (below -1 % a year) | 23 | 11.6 % |
| Roughly held (-1 % to +1 %) | 84 | 42.4 % |
| Gained real value (above +1 %) | 91 | 46.0 % |

55 makers (27.8 %) are below zero; 54 above +2 %, 9 below -2 %.

| Region | Median growth (% a year) | Makers |
|---|---|---|
| France | 1.31 | 97 |
| Central Europe | 0.83 | 61 |
| World (Rest of) | 0.77 | 13 |
| UK & Ireland | 0.57 | 27 |

| Century of the maker | Median growth (% a year) | Makers |
|---|---|---|
| 18th c. | 2.40 | 5 |
| 19th c. | 1.66 | 67 |
| 20th c. | 0.49 | 126 |

Region and century (cells with at least 10 makers):

| Region | Century | Median growth (% a year) | Makers |
|---|---|---|---|
| Central Europe | 19th c. | 2.40 | 11 |
| Central Europe | 20th c. | 0.45 | 50 |
| France | 19th c. | 1.56 | 45 |
| France | 20th c. | 0.85 | 47 |
| UK & Ireland | 19th c. | 0.89 | 10 |
| UK & Ireland | 20th c. | -0.09 | 17 |
| World (Rest of) | 20th c. | 0.33 | 12 |

Long run: 3 makers have at least 5 sales before 1950; their growth over all their sales is shown on the website as a second line (not used in the figures above).

## Robustness and precision

How these figures change under other data choices, and how precise they are: [ROBUSTNESS.md](ROBUSTNESS.md).
