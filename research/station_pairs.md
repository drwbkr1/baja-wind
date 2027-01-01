# Did both stations measure wind at the same time?

A fresh download can still leave a traveler comparing different hours. The nearest stations on two live proposals reported about **70 and 100 minutes apart** after the January 1 refresh. Open [Report times](operations.md#station-distances-for-a-move) on a move to see the gap and which report came first.

## What the update changed

We replayed the first collection of each UTC date from December 16 through January 1. Fourteen of 17 dates had a check. The three missing dates, December 23–25, stay blank in the [download table](summary/station_pairs_downloads.csv). One check on December 20 lacked the airport batch. The replay excludes its later retry.

The 391 accepted files covered 456 station and date combinations. One airport file can supply six stations. In 431 cases the latest usable speed timestamp advanced. In **25** it did not. Even an advancing report can fail other checks such as a run of all zeros.

We used the [13 routes that fit all four road estimates](drive_stations.md). Each route appears once on each available date, giving **182 opportunities**. We compared a copy of the previous layer left open with a new copy at the same instant. The nearest station changed at one or both ends in 10 cases.

| Both stations within | Separate station groups after refresh | Both under 24 h, before → after | Both at most 6 h old, before → after | Latest reports within 5 min after refresh¹ | Searching back up to 6 h¹ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 km | 0 | 0 → 0 | 0 → 0 | 0 | 0 |
| 25 km | 27 | 8 → 27 | 0 → 16 | 0 | 14 |
| 50 km | 98 | 40 → 98 | 0 → 84 | 0 | 79 |

¹ Both readings must be at most six hours old and within 300 seconds of one another. The closest latest reports among qualifying endpoints were 25 minutes apart. If either station reported at a different time, an earlier reading already in the archive might still match. The search keeps the same two stations. It does not replace the reports shown in the atlas.

At 10 km, one route had a station by both pins on every check. It was always **the same station**. At 25 km, all 14 matches came from just **two routes and two station pairs**. Requiring identical timestamps left zero. At 50 km, the 79 matches reduced to 40 distinct station-pair dates across four pairs. Only one of those pairs supplied the 29 exact matches, counted across three routes.

## How far back would we have to look?

This was a follow-up after seeing the six-hour results. For each matched route and date, find the qualifying pair whose **older** reading is as recent as possible. Count a match only when both readings fit the age limit.

| Maximum age | 10 km | 25 km | 50 km | Distinct station pairs at 50 km |
| --- | ---: | ---: | ---: | ---: |
| 1 h | 0 | 0 | 3 | 1 |
| 2 h | 0 | 6 | 58 | 3 |
| 3 h | 0 | 12 | 74 | 4 |
| 6 h | 0 | 14 | 79 | 4 |

All six matches within two hours at 25 km came from one pair. The newest available matched reports can be hours old and tens of kilometres from the camps. The age limits and radii are diagnostic choices. A shared clock cannot resolve differences in wind exposure, instrument height or averaging period. We have no evidence here that a station adjustment improves relocation decisions. The atlas keeps showing the latest reports and leaves scores and alerts alone.

## What counts as evidence

The [design](station_pairs_design.md) fixes the routes, clocks and comparisons. The 139 qualifying proposals included repeated filters and 86 route, issue and date combinations. We use each directed route just once per check, regardless of how often it came up. Twelve of the 13 routes include an approximate area pin. These are hypothetical opportunities to compare stations at collection time, including overnight checks. They do not describe actual drives, daytime coverage on the proposed dates or a wind verification sample.

- The [daily comparisons](summary/station_pairs_daily.csv) record station changes, coverage before and after and gains and losses for the latest readings. A missing date appears only in the download table.
- In the [coverage counts](summary/station_pairs_coverage.csv), `near` allows a shared reference. The pair columns count only two different station IDs. `separate` excludes stations linked by proximity or shared forecast points, including indirect links. All later screens require that separation. Counts overlap across radii and screens.
- The [age follow-up](summary/station_pairs_age.csv) uses the same groups and measures age from the new check. Try the [Python exercise](learning.md#142-how-old-is-the-best-pair).

Run `python -S -m unittest discover -s research -p test_station_pairs.py` with the public repository. With the private archive and frozen profiles, run `python -S research/station_pairs.py --verify`. The [driver](station_pairs.py) checks the original route record, geographic sources, station groups, file hashes, run logs and timestamp availability through January 1 at 00:03:41 UTC. A second calculation used the original road results, spherical cosines, independent station grouping and a chronological merge of report times. It reproduced all 48 coverage rows, 42 daily comparisons and 12 age rows.

Only timing and availability enter the analysis. No observed wind values are exported, modeled or compared against forecasts. The winter and weekly studies remain locked.
