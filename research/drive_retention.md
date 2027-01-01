# Did the next forecast keep the five-hour gain?

**Stage 155 · January 1, 2027 UTC · Exploratory forecast comparison**

The planner's wind tests picked 38 cards. The next forecast arrived in time to check 25 of them, and all 25 still offered at least five extra comfortable hours. A simple rule that picked the largest initial gains kept 24 of 25. **Just one result separates the methods.** They shared 17 of the measured cards. This gives us little reason to change the move rules.

![Five-day comparisons showing how many retained their gain, fell below five hours or had no timely forecast](summary/drive_retention.svg)

In the [atlas](operations.md#wind-research), open **Menu → Wind research → Move forecasts**. Try comparing just the cards unique to each method. Of the 11 unique to each, eight had timely updates. The planner kept eight gains and the simpler rule kept seven. You can also open [the standalone comparison](retention_view.html) locally.

## What was the traveler choosing?

We repeated the [map audit](map_drive.md) using 20 of 29 scheduled IFS forecasts from December 17 at 12 UTC through December 31 at 12 UTC, 2026. At each of 32 starting camps we considered the three nearby Daytime cards within 100 km straight line. Among higher scoring cards eligible for the free comparison, 168 offered at least five extra comfortable hours over staying. We included alternative destinations even when a different camp led the search. A card represents one forecast, starting camp and destination. No one needed to make the drive.

We held both camps, the forecast points, all five local dates starting tomorrow and noon setup fixed. An hour counts when the unrounded comfort score reaches 80. We counted 9 AM through 5 PM, excluding the first morning at the destination while keeping those hours available to someone who stayed. The wind tests use direct distance. Actual road length, access and setup still need checking.

For each original forecast we gave the simple rule as many picks as passed the planner. It ranked candidates by extra hours, breaking ties by shorter direct distance and then fixed identifiers. We selected both sets before checking for updates. This benchmark depends on the planner for the number of picks and can choose multiple destinations for one starting camp.

## What could we check?

Only the next scheduled forecast, initialized 12 hours later, qualified. It had to arrive by 9 AM at both camps on the first day. Of 168 cards, 19 lacked that issue, 12 arrived too late and eight reached the end of the archive. None changed forecast point. Of the remaining 129, 106 kept five hours, 18 gained one to four, none tied and five favored staying.

| Original selection | Cards | Timely updates | Kept five hours | Median gain before → after, measured only | Possible share over all cards |
| --- | ---: | ---: | ---: | ---: | ---: |
| Passed all wind tests | 38 | 25 | 25 | 15 → 14 h | 66–100% |
| Missed another test | 130 | 104 | 81 | 8 → 8 h | 62–82% |
| Largest gains | 38 | 25 | 24 | 17 → 15 h | 63–97% |
| All qualifying cards | 168 | 129 | 106 | 10 → 10 h | 63–86% |

The first two rows partition the sample. The third overlaps both. Each range counts every unavailable case first as a failure, then as a success. These are bounds under missing information. They overlap even though every measurable planner pick kept its gain.

**Would we still recommend a move?** We could repeat all the wind tests on 64 cards updated before both local midnights. All 17 that originally passed kept five hours, but only 11 still passed everything. Of 47 that originally missed another test, 33 kept five hours and three now passed everything. We checked hours alone for the 65 morning updates because the trip had already begun on at least one local calendar.

## How much evidence is independent?

- The 25 measured planner picks span nine directed trips, eight ordered pairs of forecast cells and eight travel start dates. Taking only the earliest card per cell pair and start date within each group, before checking availability, left 18 of 18 gains intact for the planner and 54 of 75 for the others. Five-day windows still overlap.
- Omitting one start date at a time gave 100% for the planner and 76.3–80.2% for the other cards. The largest-gains rule ranged from 94.4% to 100%.
- With initial gains of 5–7, 8–11 and 12 or more hours, the planner kept 1/1, 2/2 and 22/22. The other cards kept 22/39, 34/38 and 25/27. Most planner picks began with a large advantage.
- Only six combinations of original forecast and exact initial gain had timely updates in both groups. Weighting each combination by the smaller group size gave a total weight of six and rates of 100% and 94.4%. There is too little overlap to separate the other tests from the size of the initial advantage.

These are forecasts of the same weather at two points in time. Neither agreement nor disagreement tells us what the wind actually did at either camp. We used no private plans, field reports or winter evaluation outcomes. The [design](drive_retention_design.md) records what we knew from earlier analyses before this comparison.

## Reproduce the comparison

The [outcomes](summary/drive_retention.csv), [repeat counts](summary/drive_repeats.csv) and [shared comparisons](summary/drive_support.csv) contain aggregate results. From a public checkout, verify the figure and interactive totals and run the [Python exercise](learning.md#155-how-much-can-missing-updates-change-the-answer).

```sh
python -S research/retention_view.py --verify
python -S -m unittest discover -s research -p test_drive_retention.py
```

With the original local archive, Node and the local atlas, the first command below repeats selection and checks the original and revised hourly slots independently in Python and JavaScript. The second uses the project's existing Playwright environment.

```sh
python -S research/drive_retention.py --verify
node research/check_drive_retention.js
```

Forecast input modified from ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
