# When would a second drive help?

**Exploratory replay · December 15, 2026 UTC.** Keep [Compare another drive](operations.md#compare-another-drive) optional. A second camp can help if the first entrance is inaccessible. The forecasts gave little support for automatically choosing another destination when the first drive looked too long.

![Of 17 possible Monday moves, four had another wind-qualified camp, two alternatives passed after travel, and one still qualified in the next forecast.](summary/drives.svg)

## The main comparison

We simulated starting from each of 23 camps on eight Mondays. We used the next three full days, free camps within 100 km, a hypothetical detour of 50 km beyond the direct distance rounded up and setup by noon. Each qualifying drive still had to offer at least three extra comfortable daytime hours over staying.

Of 184 comparisons, 127 favored staying and 40 had no comparable camp. The remaining 17 favored moving before the travel check. Eleven leading drives passed after travel. Of the six that fell short, five failed on distance and one on time lost before setup. **None of those six had another camp passing the initial wind tests.**

Four of the 17 had at least one other camp that passed the wind tests. Two had another drive that also passed after travel. Both occurred when the leading drive passed too. Suppose a camper ruled out the first camp for a reason outside the model. We checked the nearest remaining qualifying destination against the next forecast.

| Opening week | Extra hours over staying at first | Same drive 12 hours later | Result |
|---|---:|---:|---|
| October 5 | 11 | 14 | Still qualified. The two destinations shared a forecast cell. |
| October 26 | 12 | 7 | Fell short on road distance alone. The two destinations had different forecast cells. |

Both destinations in the first example used a different cell from the starting camp. Different entrances or fees can make the choice useful even when the model cannot distinguish local shelter. In the second example the new forecast still offered extra hours, but the Daytime score gain no longer justified the assumed detour. Neither trip triggered a material wind warning. A warning checks conditions at the planned camp. The [pre-departure check](operations.md#check-before-leaving) compares both camps.

## How sensitive is this to the assumptions?

Each row repeats the same openings with a different travel assumption. **Second passes** counts openings with at least one other qualifying drive after travel. **Still passes** checks the particular alternative chosen on the opening forecast. The leading drive is always the original wind pick.

| Monday radius | Extra road km | Setup | Wind moves | Lead passes | Second passes | Still passes |
|---|---:|---|---:|---:|---:|---:|
| 100 km | 0 | Noon | 17 | 16 | 4 | 3 |
| 100 km | 50 | Noon | 17 | 11 | 2 | 1 |
| 100 km | 100 | Noon | 17 | 7 | 1 | 1 |
| 100 km | 50 | 3 PM | 17 | 11 | 2 | 1 |
| 200 km | 0 | Noon | 34 | 29 | 8 | 6 |
| 200 km | 50 | Noon | 34 | 23 | 4 | 2 |
| 200 km | 100 | Noon | 34 | 17 | 3 | 2 |
| 200 km | 50 | 3 PM | 34 | 23 | 4 | 2 |

With 50 extra km and noon setup, one of the two Monday alternatives at 100 km was over 10 km closer in a straight line than the first choice. At 200 km all four were that much closer. Those four represented only three different combinations of starting, leading and alternative cells counted by week.

**Other starting days.** Repeating the exercise Tuesday through Thursday at 100 km produced 39 wind moves in 552 openings. With 50 extra km and noon setup, nine had a passing second drive across four weeks and eight of those drives passed again. At 200 km, 20 of 65 moves had a passing second drive and 17 passed again. The three-day periods overlap. Different camps can share weather. Keep these counts separate from Monday and from each other.

## Unequal detours

We added [this comparison](drive_followup.md) after seeing that the same travel assumptions never disqualified the leader while leaving another qualifying drive in the planned tests. The ranking already subtracts a penalty for direct distance. Adding the same 50 km to every trip raises the required gain by about 2.5 points for each, so the original leader often retains its advantage. Real roads can have very different detours.

At noon and 100 km radius, here is the Monday result. Each entry counts openings with a **failed lead and a passing alternative**. We include the number of failed leads so the denominator is clear.

| Extra km for the lead | Failed leads out of 17 | Other drives +0 km | Other drives +50 km | Other drives +100 km |
|---|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 |
| 50 | 6 | 0 | 0 | 0 |
| 100 | 10 | 1 | 0 | 0 |

That one alternative fell short in the next issue. At 200 km under the same 100 versus zero contrast, two of 17 failed leads had a passing alternative and one passed again. [All contrasts](summary/drive_detours.csv) include the other starting days. These scenarios cannot tell us how often a specific detour or access problem occurs. In particular, a direct distance with zero added km is an optimistic reference.

## Scope and reproduction

The [design](drive_design.md) sets out the main comparisons. We knew the previous [stability results](stability.md) before choosing this question. The access review left 23 eligible origins from the original 24. Only 15 qualified as free destinations before the distance and forecast screens. Keeping these same pins and classifications for every week means the study says nothing about historical permission or the newer sites outside this panel.

The [Python driver](drive_study.py) checks the frozen roster, subsequent access review and 64 retrospective receipts against their combined digest. It uses the original source, query, clock, unit, location, field and shared-cell checks. Each issue includes 216 hours in UTC with wind and gusts in km/h. The [JavaScript replay](drive_study.js) uses the atlas modules for local dates, mph, scores and travel checks. Opening times are simulated at ten hours after each issue. We retained actual December receipt times in the private manifest. No operational collection, saved decisions, winter outcomes, roads or campsite observations entered the analysis.

Run these commands from the repository root with Python 3.12 and Node.js. The first three need the private stability snapshot and reviewed roster. The final command uses only the public tables.

```sh
python research/drive_study.py --save
python research/drive_study.py
python research/drive_study.py --paired
python research/drive_chart.py
```

- The saved private report under `data/experiments/drive-v1` records the original manifest, design and code digests, versions, all simulated route tests and selected follow-ups. The design hashes identify the local notes. They have no independent registration timestamp.
- The [weekly table](summary/drives.csv) counts starts once per date and origin within a setting. The `another_cell` count requires at least one other wind-qualified camp in a different cell from the lead. The `distinct_cell` and `closer` columns concern only the nearest other passing trip, with wind order breaking distance ties. The two net hour columns sum move minus stay over those exact trips at each issue, including failed rechecks. A zero sum with no trips has no interpretation. The `recheck_road_only` column counts failures due solely to the entered distance.
- The `only_other` and `only_repeat` columns restrict the counts to a failed lead. They match the equal-distance diagonal in the follow-up table. The `triples` count groups passing alternatives by ordered forecast cells within each weekly row. In the follow-up table it covers only failed leads. Repeat counts require passing every trip test on the later report. Material warning counts are separate and may overlap.
- We independently recalculated the decisions and travel outcomes from the hourly arrays and local clocks, including the repeated hour on November 1. All 1,472 openings, 1,028 route tests, 603 rechecks and 416 aggregate rows agreed. These are reproducibility checks on forecast comparisons. Actual wind and trip value remain unmeasured.

[Explore the public counts in Python](learning.md#24-would-another-drive-still-qualify). Forecasts from ECMWF IFS via the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api). Public tables and figure derived under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
