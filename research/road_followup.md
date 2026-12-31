# Did the next forecast still justify the drive?

**Stage 138 · 31 December 2026 UTC · Exploratory forecast comparison**

Of 99 proposals that had a road estimate inside the original wind limit
and a full follow-up, **72 kept at least one fit**. Another 22 fell short
even at direct distance. In the remaining **five**, the wind still
favored moving at direct distance, but every map estimate exceeded the
new limit. Those five proposals were three distinct comparisons after
removing duplicate hits across filters.

Use [Check before leaving](operations.md#check-the-updated-road-limit)
to see how the wind limit changed for a saved drive. The comparison
holds the map fixed. An actual one-way distance entered by the camper
takes precedence.

[Analysis plan](road_followup_design.md) · [Follow-up counts](summary/road_followup_changes.csv) ·
[Road tests](summary/road_followup_tests.csv) · [Prediction errors](summary/road_followup_prediction.csv) ·
[Python exercise](learning.md#138-how-many-false-alarms)

## What happened to the 19 mixed proposals?

In the [opening comparison](road_sensitivity.md), 19 moves fit only
when unpaved rural roads beyond the approaches were allowed. The next
scheduled issue was missing for three. One triggered a wind review,
and four arrived after the first local travel date started. Those
eight cases cannot answer the full-day question.

Of the **11** with complete comparisons, five failed at direct
distance. Two lost the last map estimate within the limit. Both
came from the same route and forecast under different search filters.
Four retained a fit, still dependent on unpaved roads. The 11 proposals
used just four routes and six forecast issues.

| Original road tests | Full follow-up | Fails direct | All over | Mixed | All fit | Incomplete |
|---|---:|---:|---:|---:|---:|---:|
| Mixed | 11 | 5 | 2 | 4 | 0 | 0 |
| All fit | 88 | 17 | 3 | 0 | 68 | 0 |
| All over | 9 | 6 | 2 | 0 | 1 | 0 |
| Incomplete | 2 | 0 | 0 | 0 | 0 | 2 |
| **Total** | **110** | **28** | **7** | **4** | **69** | **2** |

A reversal went the other way too. One proposal originally over in
every road test fit all four under the next forecast. The estimates
themselves did not change.

## Would the 1 mph example make a good warning?

The planner lets you ask what happens if the starting camp is 1 mph
calmer and the destination 1 mph windier for the same hours. We compared
using that example to predict a lost fit with simply expecting the
original fit to persist. A fit requires passing the direct tests and
having at least one of four complete estimates within the wind limit.
We tested both predictions on the same 99 proposals.

![Persistence made 27 errors. The one mph example missed four losses and produced 57 false warnings.](summary/road_followup.svg)

The example identified **23 of 27** losses, but would also have warned
on **57 of 72** proposals that kept a fit. Its 80 warnings included
more than two false alarms per loss identified. Assuming persistence
missed every loss but made fewer total errors if the two kinds of
mistake count equally. No automated alert was issued in this study.

Count an identical issue, route and departure delay only once across
the two filters and 59 comparisons remain. The example identified 14
losses, missed three, and gave 33 false warnings. Persistence missed
all 17 losses. Keep the example as a way to explore sensitivity.
The comparison gives no evidence that an automatic warning would be
worth the interruptions.

## Which updates count?

The [frozen December calendar](gain_hours_design.md) covers 181
five-day proposals, 21 directed routes and 19 starting issues. Keep
the chosen camps, travel dates, forecast points, default preferences
and 9 AM setup. Use only the next scheduled issue, 12 hours later by
initialization. Eligibility depends on **receipt time** at both camps.

* 35 proposals had no next issue. Ten more arrived after 9 AM at one
  or both ends. No comparison used a different grid point.
* Nine triggered the existing wind review. Another 17 had reached the
  travel date at one or both camps. An early morning check can still
  compare daytime hours, but it cannot restore a full General score.
* The 110 full comparisons covered 17 routes and 14 starting issues.
  They include 99 with a prior fit, nine originally over and two with
  incomplete map coverage. No direct pass lacked a whole-kilometre entry.

In the changes CSV, `all` and `full` are subtotals. In the per-test CSV,
compare the same surface rule and endpoint radius only when both forecasts
pass at direct distance and all four measurements are available. Among
80 such cases, each broad test lost five fits and gained one. Each test
restricting unpaved roads lost three fits and gained one. These are four
views of the same 80 proposals. The prediction CSV counts a warning when
a prediction says the fit will be lost. `retained` counts fits correctly
predicted to persist. No prediction was unresolved in the eligible set.

## Interpretation and checks

The target is what a later forecast would support. This analysis cannot
show whether observed wind favored relocation, the drive was usable or
campers would have been happier moving. The five-day windows overlap.
Repeated routes, correlated weather and missing updates limit generalization.
No station outcomes, private travel decisions or winter evaluation
results enter the replay.

The [Python replay](road_followup.py) verifies the original selections,
timing and ratings, reconstructs the updated wind scores, enumerates
whole-kilometre limits and checks the unrounded road lengths. The
[JavaScript replay](road_followup.js) exercises issued plans, reviews,
the four current map tests and saved-plan integrity. Both use the
[approach study](road_gaps.md) measurements. From the public repository run

```sh
python -S -m unittest discover -s research -p test_road_followup.py
python -S research/road_followup_chart.py --verify
node --test research/test_planner.js
```

With the matching private archive and rebuilt atlas, run
`python -S research/road_followup.py --verify` and
`node research/check_road_followup.js`. The browser check uses Playwright
Core, Chromium and isolated storage.

Fuente: INEGI, Red Nacional de Caminos 2026. [Source details](rnc.md#sources-and-checks).
Baja Wind calculations use modified ECMWF IFS forecasts via
[Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
