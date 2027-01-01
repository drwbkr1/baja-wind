# How much would setup time change a stay?

**Stage 160 · January 1, 2027 UTC · Exploratory campsite forecast study**

One four-day forecast offered four more comfortable hours at the best alternative. That required being set up by 9 AM. At noon the advantage shrank to one hour. By 3 PM moving would have cost two comfortable hours. Even a 9 AM arrival would have left three failed checks. The destination gained too little in Daytime and General comfort, and only one day improved by ten Daytime points.

The atlas now shows the same reasons and setup comparison under **Why?** on the home screen and **Why stay?** in a new trip preview. A green hour count means the trip would clear the hours test. Other tests still apply. [How to read the preview](operations.md#why-stay-here).

## Which reason actually mattered?

Among 640 four-day searches, the planner recommended a move in 27 and had no comparable alternative in 160. It recommended staying in the other 453. For the leading alternative in those 453, **430 failed multiple checks**. Seeing a check listed first rarely tells us that changing it alone would change the decision.

| Check | First reason | Failed at all | Only failure | Could change a stay at noon, any alternative |
|---|---:|---:|---:|---:|
| Already comfortable here | 148 | 148 | 0 | 0 |
| Destination score below 60 | 127 | 131 | 1 | 1 |
| Daytime gain for the distance | 162 | 432 | 7 | 9 |
| General gain below 10 | 0 | 366 | 0 | 0 |
| Extra comfortable hours | 1 | 313 | 0 | 0 |
| Too few better days | 12 | 418 | 12 | 12 |
| A day more than 10 points worse | 3 | 216 | 3 | 3 |

The first three columns concern the leading alternative before travel. The last column asks whether **any** eligible destination failed only the named check and still added at least four hours with noon setup. Across checks that was 25 stays, including two with a lower-ranked candidate. Leaving out one local start date at a time puts the share between 4.7% and 5.9% of stays. It was 18 of 273 when keeping only the earliest issue per starting camp and date. These overlapping forecasts make poor independent samples.

Distance alone explained three of the nine cases in the Daytime row. The other six lacked even the basic 15-point improvement. The app now distinguishes a small gain from a drive that is too far. The combined test uses the actual direct distance and a penalty for backtracking if requested. The study used either direction.

## Two strong days

Of the 453 stays, 90 had exactly two days with a Daytime improvement of ten points or more at the leading alternative. Of those, 78 failed other checks. The remaining twelve are the only cases where accepting two better days instead of three would have changed the decision at noon. Those twelve covered seven directed pairs of forecast cells, five start dates and eight issues. Keeping the earliest issue for each starting camp and date left eight such cases.

![Of twelve drives blocked only by the majority check, all twelve kept four extra hours at noon and nine did so at 3 PM.](summary/stay_time.svg)

The four [road estimates including both approaches](road_gaps.md) were within the distance justified by wind for nine of the twelve. They disagreed for one and were incomplete for two. These map comparisons cannot establish drive time or access. The twelve remain stay recommendations.

## What about five days?

| Days | Stays | Leading alternative gained enough hours by noon | Also failed just one other check | Any alternative met both conditions |
|---|---:|---:|---:|---:|
| 2 | 432 | 63 | 12 | 14 |
| 3 | 430 | 64 | 15 | 15 |
| 4 | 453 | 90 | 23 | 25 |
| 5 | 447 | 93 | 31 | 33 |
| 6 | 454 | 115 | 38 | 42 |
| 7 | 443 | 110 | 42 | 44 |

On five-day trips, 93 leading alternatives retained at least five extra hours after noon setup, but only six were stopped by the majority check alone. Those six covered just three directed routes. All four road estimates exceeded the wind allowance in one case. One had mixed estimates. The other four fit all estimates.

The counts across lengths reuse weather, origins and travel dates. Two four-day totals happened to match. There were 90 leading alternatives with two better days and 90 with enough hours at noon. A follow-up count after seeing these totals found that only 51 met both conditions. With the private inputs, count the four-day stays in `stay_time.prepare()` where the first ranked alternative has `wins == 2` and `gains[3] >= 4`.

## How to reproduce it

The [design](stay_time_design.md) preceded these counts. We used all 20 available issues in 29 scheduled slots from December 17 through December 31, 2026. The [forecast input checks](gain_hours_design.md) preserve each initialization, receipt and grid point. Each search started the next local day at one of 32 eligible camps. Free camps within 100 km direct on another grid point were eligible destinations. We used default comfort, no delay and no entered road distance. We matched the [earlier 18-issue results](stay.md) before using the expanded panel.

We counted 9 AM through 4 PM slots scoring at least 80 before rounding. For travel we subtracted comfortable hours before the assumed setup on the first day at the destination. All starting-camp hours counted. The full-day tests stayed fixed. The [Python calculation](stay_time.py) checked dates, choices, all ranked alternatives and their failed checks against the unmodified planner. For every rejected drive it verified all nine setup hours and the mapped distance comparison. An additional count from the planner's daily slots matched selection totals in all 301 rows.

- [Search totals](summary/stay_time.csv) include every starting choice. `lead_after` counts a single failure with enough hours after setup. `any_after` counts distinct stays where at least one alternative qualifies this way. `multiple_rules` counts extra appearances when different rules would admit different alternatives at the same start. The `tie` columns apply only at four days.
- [Leading reasons](summary/stay_checks.csv) show the first, all and sole failed checks. `anywhere` includes lower-ranked alternatives before travel.
- [Effects of each check](summary/stay_changes.csv) keep the first qualifying candidate in the original order. `any` counts each start once. `direct` means the direct-distance test already fails. `below_floor` and `distance_only` split those cases. The other four map categories refer to the road scenarios. `omit_low` and `omit_high` report the range after leaving out one start date, not statistical confidence intervals. `first=1` keeps the earliest issue per origin and date.
- [Try the exercise](learning.md#160-was-setup-time-the-deciding-factor) with the public data. For a portable check, run `python -S research/stay_time_chart.py --verify`, `python -S -m unittest discover -s research -p test_stay_time.py` and `node --test research/test_stay_time.js`.
- With the original local archive and private road layers, run `python -S research/stay_time.py --verify`. Use `node research/check_stay_time.js` with the built atlas and Playwright for the offline checks.

This is a replay of forecast decisions. It uses no personal history, measured wind or winter outcomes. It cannot show whether an excluded drive would have been worthwhile. The [station study](better_days.md) measured sustained wind at different places and on different dates. Keep both studies separate. No threshold, recommendation, saved plan or monitoring rule changed.

Fuente: INEGI, Red Nacional de Caminos 2026. [Road source and assumptions](rnc.md#sources-and-checks). Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
