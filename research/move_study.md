# When did moving actually reduce the wind?

**Autumn station replay · December 15, 2026 UTC.** If we started at the usually calmer station, the land forecast suggested six moves with an expected wind reduction above 2 mph. **Five led to more wind.** Starting at the other station, all four suggested moves helped. Staying put also meant missing 16 chances for some reduction in wind, including small differences.

![In 22 comparisons, moving away from the usual favorite whenever the forecast favored it helped once and hurt ten times. Requiring a reduction above 2 mph cut the harmful moves to five. From the other station the same change cut helpful moves from ten to four and harmful moves from one to zero.](summary/move_study.svg)

[Explore the results in Python](learning.md#20-what-does-a-stricter-rule-cost) · [Aggregate table](summary/move_study.csv) · [Design note](move_design.md)

## Two starting points, the same weather

For each station pair we picked the **usual favorite** using only October observations. We averaged each station’s wind at each UTC hour, then averaged those eight hourly estimates. In November we asked what would have happened starting at the favorite. We repeated the exercise starting at its partner. Each scenario covers the same 22 three-day comparisons. Each comparison starts fresh, with no trip history.

The favorite was calmer in **20 of 22** cases. Its two losses were only **0.70 and 0.98 mph**. Even perfect foresight would have saved an average of just **0.08 mph** across all 22 starts there. From the other station, the same perfect information would have saved **3.35 mph**. This imbalance helps explain why a good rule for one starting point could be frustrating at the other.

For example, on the November 23 run the land forecast favored leaving the usual favorite by **7.80 mph** in one comparison. The direction was right. The observed benefit was only **0.98 mph**, with 23 of 24 simultaneous measurements. The difference matters if packing up takes most of the morning.

## What the different forecasts bought us

Switch when the predicted reduction in three-day mean speed is **strictly greater than 2 mph**. The first two rows ignore this rule to give simple comparisons. A positive net value means less observed wind than staying, averaged over **all 22 cases**, including stays. No driving cost enters this table.

| Method | From favorite, helped / hurt | Net mph | From partner, helped / hurt | Net mph |
|---|---:|---:|---:|---:|
| Stay every time | 0 / 0 | 0.00 | 0 / 0 | 0.00 |
| Switch every time | 2 / 20 | −3.28 | 20 / 2 | +3.28 |
| IFS land | 1 / 5 | −0.24 | 4 / 0 | +1.11 |
| IFS nearest | 0 / 4 | −0.31 | 6 / 0 | +1.69 |
| Direction | 1 / 2 | +0.001 | 3 / 0 | +0.94 |
| Direction, horizon and ocean | 1 / 3 | −0.10 | 3 / 0 | +0.79 |
| Land with local offset | 1 / 2 | −0.06 | 9 / 0 | +1.93 |
| Nearest with local offset | 0 / 2 | −0.10 | 12 / 0 | +2.73 |
| Usual wind by station and hour | 0 / 0 | 0.00 | 5 / 0 | +1.11 |

**Ranking and moving answer different questions.** The [nearest grid point](grid_choice.md) picked the calmer station more often than land. From the favorite it detected both exceptions when any predicted improvement counted. Neither forecast margin exceeded 2 mph. All four larger margins pointing away from the favorite were wrong.

**Terrain did little to justify a drive.** [Adding geography](exposure.md) increased correct rankings from 11 to 14. At the 2 mph threshold it added a harmful move from the favorite. From the partner the two models made the same number of helpful moves, with a smaller mean saving for geography. The two models gave identical net results in the south. The difference came from the single northern pair. Removing Cabo Pulmo from both fitting and evaluation left neither model suggesting a move from the partner.

**Weather history matters here.** The two offset methods add each station’s October mean observed minus forecast wind to every forecast hour, with a floor of zero. These and the usual-hour method require local measurements. Even defining which place we start from uses that history. The results cannot establish performance at a new beach.

## What counts as worth it?

At zero margin, land suggested leaving the partner 11 times. Ten moves helped, one hurt. At 2 mph, all four moves helped. Focusing only on those four would hide a drop in average savings from 2.04 to 1.11 mph. Requiring a larger forecast difference reduced both unnecessary trips and useful opportunities.

As an illustration, suppose each drive needs **1 mph of wind relief** to pay for the trouble. Subtract one from the observed saving for each move and zero for a stay, then average. From the favorite, the land result falls from −0.24 to −0.51 mph. From the partner it falls from +1.11 to +0.93. Neither reversal in this sample met that hypothetical cost. The cost and the forecast threshold are separate assumptions. We estimated neither from camper behavior.

The [atlas wind examples](operations.md#what-if-the-wind-is-off-by-2-mph) perturb one camp’s winds and gusts before recalculating comfort. This replay uses sustained speed alone. It leaves the planner, saved decisions and [winter protocol](protocol.md) unchanged.

## Scope and missing observations

- Six pilot stations, four pairs within 200 km straight-line distance and three evaluation weeks. The seven IFS runs were initialized Mondays at 00 UTC. Fit on October 5, 12, 19 and 26, omit November 2 and evaluate November 9, 16 and 23. The forecasts and observations were retrieved retrospectively in December. Only the [direction and terrain regressions](exposure.md) use training observations exclusively from the other region.
- Use days 1–3 and 4–6, 16–23 UTC. The common UTC clock differs from local Daytime. Divide km/h by 1.609344. Compute forecasts from all 24 hours. Use the first minute of each observation hour, discard duplicate hours, require at least six shared speeds each day and give each day equal weight. Two November 26–28 windows involving La Paz fell short. Requiring all eight each day leaves 16 of 24 windows. Then all four land moves away from the favorite hurt. The only helpful land move in that direction dropped out.
- At 100 km there are 11 eligible windows, all southern. From the favorite land helped once and hurt twice. From the partner it helped twice with no harm. In the full sample all three northern moves away from the favorite hurt. The southern results were one helpful and two harmful moves. These slices overlap. Repeated pairs, shared stations and three weeks of weather leave little independent evidence.
- We knew the ordering and several error scores before writing the design. This exploratory comparison cannot tune a travel rule or establish the value of moving in winter. We need simultaneous measurements at independent locations during weather that changes the usual order. A useful field check would record the time lost to a move and the comfortable hours remaining at both sites.

## Reading the table

Select a single `group`, `origin`, `method` and `margin_mph`. Use `all` for the overall results. Dated groups refer to forecast initialization. `both` adds horizon and ocean fraction to direction. `other` starts at the favorite’s partner. `stay` and `switch` repeat at each margin for comparison.

A gap smaller than 1e-9 mph in magnitude counts as zero. Exclude an ambiguous historical favorite first (`no_order`), then inadequate observations (`missing`). A forecast tie means stay. An observed tie on a move counts in `tied` and saves zero. There were no ties here. `missed` counts stays when the partner would have been calmer by any amount.

`gain_mph` and `loss_mph` are the positive and negative contributions, both shown as magnitudes divided by the eligible count `n`. Their difference is `net_mph`. The excess wind at the chosen station relative to the calmer one in hindsight is `excess_mph`. The illustrative cost gives `net_after_cost_mph = net_mph − moves / n`. Round only after averaging.

## Reproduce the comparison

The [chart](move_chart.py) and [tests](test_move_study.py) work in a public checkout with standard Python 3.12.

```sh
python research/move_chart.py
python -m unittest discover -s research -p test_move_study.py
```

The [replay](move_study.py) checks the original pilot snapshot and the station identity holds, then reads the two private reports pinned by SHA-256. It matches the issue, target dates, ordered pair, distance, coverage, observations and shared forecasts. The saved private report contains the matched estimates, outcomes, source fingerprints and scores. Each new report has a name derived from its content.

```sh
python research/move_study.py --save
python research/move_study.py --csv
python research/move_study.py --rebuild --csv
```

The last command rebuilds the estimates with the original [grid downloads and roster](grid_choice.md#reproduce-privately) and [terrain sources and packages](exposure.md#reproduce-the-experiment). The grid reader also validates the December example. Only the seven autumn issues contribute station forecasts. The replay requires the exact joined panel fingerprint, so a different numerical environment can fail even if rounded scores agree. No downloads occur.

We reproduced both earlier public tables and the joined predictions. A separate calculation read hourly speeds from the pilot reports and paired forecast responses, rechecked distances, applied the archived regression coefficients to the saved predictors and compared selected and starting stations directly. All 810 aggregate rows agreed at published precision.

Modified ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). SMN, CONAGUA station data via [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). See [geographic credits](exposure.md#data-credits-and-spatial-conventions) for Copernicus GLO-90 and GSHHG.
