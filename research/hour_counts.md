# How can moving add hours and still fall short?

A calm hour and a barely comfortable hour each count once. The Daytime average distinguishes them and includes every hour below 80 too. That matters when a site offers a few more comfortable periods but the rest of the stay is windy.

## Five days at a time

We replayed 640 searches across 20 December forecasts and 32 starting camps. The planner suggested 33 moves, 447 stays and 160 watches without a comparable alternative. We examined the first alternative for each stay. Counts in the first four rows describe progressively smaller groups.

| Forecast comparison | All forecasts | First forecast per camp and start date |
| --- | ---: | ---: |
| Stay recommendations | 447 | 267 |
| Other camp offers more hours scoring 80+ | 225 | 138 |
| Also misses the required Daytime gain | **199** | **125** |
| Also adds five or more hours before travel | 114 | 73 |
| Of these, still adds five with noon setup | 71 | 45 |
| Of the same pre-travel group, falls below five at 75+ or 85+ | 26 | 19 |

Among the 199 cases, 26 had the same or a lower Daytime average at the alternative. Another 43 gained less than five points above zero. The remaining 130 gained at least five points but missed the minimum for that drive. Only 11 of the 199 fell short on Daytime alone. The 199 cases cover 12 start dates, 29 ordered routes and 27 ordered pairs of forecast cells. Many share weather or a destination.

A separate count illustrates the role of the cutoff. Of the 114 with at least five extra hours before travel, 16 would fall short at 75+ and 16 at 85+. Six fell short under both alternatives. Lowering the bar can favor staying if more hours qualify at the current camp. Raising it can erase an advantage if the other camp has more borderline hours. The two tests keep both camps fixed. Neither changes the forecast or the planner.

## What the traveler sees

Open **Why?** beside a stay or **Why stay?** in the preview. When the other camp has more comfortable hours and insufficient Daytime improvement, a table shows both counts and both averages. A note appears when the alternate count would take away an otherwise sufficient hours gain. If both alternate cutoffs do that, the note gives the 75+ example. The [setup comparison](travel_day.md) below the table deducts hours spent traveling separately.

## Reproduce the check

The [design](hour_counts_design.md) records the question and comparisons. The [aggregate table](summary/hour_counts.csv) includes two through seven days. In that table `first=1` retains the earliest available issue per camp and local starting date. `explained` counts the stays that get the new table. Columns from `alone` through `cells` describe that group. `enough` counts cases with at least one extra hour per date on average before travel. `loss75`, `loss85`, `either` and `noon` count subsets of those cases. Noon uses the regular cutoff and deducts comfortable destination hours before noon on the first date only.

Run `python -S research/hour_counts.py --verify` with the original private archive, road inputs and Node. Python checks the earlier search order, reconstructs hourly scores from forecast speed and gusts, then compares each displayed pair of averages and all three counts at both camps against JavaScript. It checks the hours against the travel-day replay too. The [Python exercise](learning.md#165-can-you-gain-hours-and-lose-points) uses only public data.

These are overlapping forecasts from a fixed, previously examined period. We did not measure comfort, local shelter or the success of actual moves. The five-point band describes the size of a difference. The drive still requires at least 15 Daytime points plus its travel cost and the other existing checks.
