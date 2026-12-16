# What did the beach filter change?

Five starting camps gained a comparison when the preview began honoring **Beach camps · all fees**. The two newly listed beaches gave some travelers more options, but none of those five first comparisons depended on the new listings.

This is an exploratory test of the [search and trip rules](operations.md#stable-relocation-plans) with one forecast. The [comparison plan](gulf_design.md) followed inspection of the old searches and preceded retrieval of forecasts for the new locations.

## The first five days

We kept the same 30 starting camps, forecast issue, travel settings and local dates of December 16–20, 2026. The preview covered 100 km straight-line in either direction. Each row counts a starting camp once. A watch means there was no eligible alternative with a separate forecast. A stay means there was one and the move fell short.

| Search | Watch | Stay | Wind favors moving |
| --- | ---: | ---: | ---: |
| Previous preview under the all-fees beach filter | 6 | 19 | 5 |
| Corrected filter, original list | 1 | 23 | 6 |
| Corrected filter, two paid beaches added | 1 | 23 | 6 |
| Free beaches on either list | 7 | 18 | 5 |

The previous preview actually searched free camps, including non-beach camps. The correction gave all four original northern Gulf starts a comparison. Three favored staying and one favored checking a paid drive. Adding the two camps changed which alternative ranked first for two of the four starts. Neither stay or move verdict changed. Both new starting camps favored staying.

## All 21 stay windows

Each of the 30 original starts contributes 21 overlapping stays. The regional results below are a subset. Do not add directions or periods together.

| Search across the original starts | Watch | Stay | Move | Distinct drives | Still passes at noon | Still passes at 3 PM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous preview | 126 | 444 | 60 | 8 | 60 | 59 |
| Corrected filter | 21 | 521 | 88 | 13 | 86 | 85 |
| Corrected and expanded | 21 | 517 | 92 | 15 | 90 | 89 |
| Free beaches, unchanged | 147 | 423 | 60 | 8 | 60 | 59 |

The filter correction added 105 comparisons and 28 wind picks for moving. The additional camps changed the leader in 18 searches and turned four stays into moves on two drives. Neither change lost an earlier move. Of the final 92 moves, 35 led to paid camps and none had uncertain fees. A setup check removes comfortable hours before the chosen local time on the first day at the destination. The test keeps the original drive even if it fails.

Among the four original northern Gulf starts, the number of same-coast alternatives counted once per origin rose from 12 to 15 after expansion. Each had a distinct forecast point within its origin's search. The direction penalty changed which options passed.

| Direction | Moves before adding camps, out of 84 | After | Additional moves |
| --- | ---: | ---: | ---: |
| Either | 17 | 21 | 4 |
| Northbound | 17 | 17 | 0 |
| Southbound | 15 | 20 | 5 |

Neither new beach was free. Across all 32 current starts there are nine without a free beach comparison at 100 km, including all six northern Gulf starts. The two new starts favored staying in all 42 windows in each direction. They are excluded from the paired totals.

## What the comparison establishes

The two paid listings use published operator area references, overnight accounts and fee evidence. Both need local confirmation of access, vehicle parking and current costs. One has an extra warning about the beach approach. Approximate pins can affect distances and forecast assignment. A separate model point does not establish different beach winds.

The test uses the same December 15 12 UTC IFS run from [Open-Meteo](https://open-meteo.com/), with 216 hourly values per field and site. We checked the two roster and forecast receipts against their hashes and verified that the 60 original site records and returned hourly series were identical. The expanded list has 62 rounded requests and 51 returned model points. The measurements in the tables are forecasts of comfort under the default settings. No road estimate, field observation or actual journey enters this calculation. The results cannot establish forecast skill or how often it pays to move.

The [planner replay](gulf_study.js) and [independent Python check](gulf_study.py) reconstruct the choices, their order, the destination and both setup decisions. Python calculates daily scores from hourly wind and gusts using the December offsets. It applies the five-point backtracking penalty beyond 0.1 degrees of latitude in the opposite direction. The free beach check compares both lists for every original start and stay, including the two extra directions in the north.

## Reproduce

The [grouped CSV](summary/gulf.csv) and [Python lesson](learning.md#61-did-the-filter-or-the-camp-list-change-the-decision) are public. In the CSV, `choices` counts directed origin and destination pairs before the wind tests. `points` counts distinct destination forecast points per origin and sums over origins. `drives` counts distinct directed pairs among moves. Change columns compare corrected with legacy and expanded with corrected. A changed leader requires a comparison on both sides. Blanks have no paired baseline.

Run the synthetic checks from the repository root.

```text
python -S -m unittest discover -s research -p test_gulf_study.py
node --test research/test_planner.js
```

The full replay requires the private records under `data/review/fees-20261216` and the prior receipt in `data/sites/forecasts`. The optional offline browser check uses a local atlas, Playwright Core and Chromium.

```text
python -S research/gulf_study.py --verify --archive
node research/check_fees.js
```
