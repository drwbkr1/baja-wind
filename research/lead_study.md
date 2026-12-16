# When would moving put us ahead?

**December 16, 2026 UTC · Exploratory historical replay**

In 27 simulated five-day moves with noon setup, **14** gave the campers more comfortable time by the first evening. For **nine**, the advantage began on the second evening. For **four**, it took until the third. The next forecast still favored moving in **16 of 27** cases.

Open the [comfortable hours comparison](operations.md#what-is-left-after-the-drive) to see the running totals for your dates. The atlas uses the same wind, distance and review tests as before. An extra hour on the first day cannot qualify a drive by itself.

[Study design](lead_design.md) · [Weekly counts](summary/hour_lead.csv) · [Python exercise](learning.md#51-when-would-moving-put-us-ahead)

## What counts as ahead?

For each evening, count all whole hours from the travel date that score at least 80 between 9 AM and 5 PM local time. Staying keeps the full first day. Moving starts at the first full hour available at the destination after setup. A lead begins on the first evening with strictly more accumulated comfortable hours for the move **and** a positive balance every evening after that. A later tie resets the lead. This is a comparison of the full planned stay. A shorter trip needs its own comparison.

We used the [same reviewed panel](drive_study.md) of 23 starting camps and eight weeks in October and November 2026. Each Monday through Thursday, the simulated opening was ten hours after the 00 UTC forecast began. We looked for free camping alternatives within 100 km direct in either direction. Only the original top wind choice entered the drive test. No personal trips, winter evaluation data or station measurements enter the counts.

## How much does setup time matter?

Each row starts with the same 27 proposed moves out of 736 five-day comparisons. The last five columns count the first evening of the sustained lead among moves that pass every test with the indicated setup. The opening decision uses straight-line distance.

| Set up by | Pass | Day 1 | Day 2 | Day 3 | Day 4 | Day 5 |
|---|---:|---:|---:|---:|---:|---:|
| 9 AM | 27 | 24 | 2 | 1 | 0 | 0 |
| Noon | 27 | 14 | 9 | 4 | 0 | 0 |
| 3 PM | 26 | 6 | 14 | 4 | 2 | 0 |
| 5 PM | 25 | 0 | 13 | 11 | 0 | 1 |

Nearly all the five-day proposals still passed after a late arrival. The largest change was **when** the benefit appeared. No proposal in this replay that passed and was ahead after the first day later lost that lead in its opening forecast. We checked the reset rule separately on synthetic trips.

For the separate three-day replay, 56 of 736 openings suggested moving before travel. With noon setup, 55 passed. Of those, 38 led from the first evening, 13 from the second and four only from the third. At 5 PM setup, 12 of the 48 passing drives first led on the last day.

## How much of the advantage survived one forecast update?

We held both camps, dates, distance and setup fixed. The next issue was initialized 12 hours later and opened at the same ten-hour delay. A separate sensitivity test used the direct distance rounded up plus 50 km one way. Neither distance is a measurement of the drive.

| Noon setup | Opening passes | Still pass | Lead earlier / same / later among repeat passes | No positive final gain on update | Wind reviews |
|---|---:|---:|---:|---:|---:|
| Five days, direct | 27 | 16 | 2 / 14 / 0 | 1 | 1 |
| Five days, extra 50 km | 15 | 6 | 0 / 6 / 0 | 0 | 1 |
| Three days, direct | 55 | 38 | 2 / 32 / 4 | 4 | 4 |
| Three days, extra 50 km | 41 | 29 | 1 / 24 / 4 | 0 | 1 |

In the five-day direct comparison, 11 moves stopped passing every test. Ten of those still offered a positive final hour gain. A change in recommendation can reflect the size of the advantage, how many days improve or other [move tests](operations.md#what-justifies-a-move). A review flag checks wind deterioration at the planned camp separately. For three days at noon, one proposal still passed the comparison while prompting a review. The application keeps the review visible.

The 27 five-day proposals used just eight directed camp pairs and seven directed pairs of forecast points. These openings overlap and can reuse the same weather. We cannot infer observed comfort, forecast skill, driving feasibility or the right time to leave. The earlier [map test](shortcuts.md) also gives reasons to check real road distance before relying on a wind pick.

## Reproduce and interpret

Run the synthetic and public table checks from the project root.

```sh
python -S -m unittest discover -s research -p test_lead_study.py
node --test research/test_planner.js
```

The [replay](lead_study.js) uses the atlas comparison and saved-drive check. The [Python audit](lead_study.py) checks the [existing receipts](drive_design.md), proposal counts by week, both model points, local dates including the November clock change, raw km/h conversions, comfort and travel tests and cumulative hours. Full reproduction needs the same private catalog and 64 historical issues, Python and Node. No new downloads are required.

```sh
python -S research/lead_study.py --verify
python -S research/lead_study.py --csv
python -S research/lead_study.py --save
```

Each weekly row is one length, setup time and distance assumption. The `all` row counts distinct `pairs` and `cell_pairs` across weeks among opening passes. Summing the weekly pair counts would double-count repeated trips. The day columns partition `passed`. The `last_day` column repeats the appropriate final day. Unused days are zero. The `lost_first_lead` column counts positive first evenings followed by a tie or deficit. The `no_net_gain` and `review` columns refer to all opening passes. The `earlier`, `same` and `later` columns partition `repeat`, and `repeat_review` counts its overlap with reviews. Counts derive from modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
