# Could the previous forecast have warned us?

**Stage 139 · 31 December 2026 UTC · Exploratory forecast comparison**

Suppose the planner suggests moving and at least one road estimate
fits the wind advantage. The previous forecast for those same dates
would have ruled out the drive. Should the planner interrupt you?

In 23 distinct comparisons with that disagreement, the next forecast
ruled out nine drives and still supported 14. The [earlier forecast](operations.md#did-the-previous-forecast-agree)
is useful context for a camper weighing a drive. Turning disagreement
into an automatic warning would have given more false alarms than
correct warnings. We kept the alert policy unchanged.

[Design](road_history_design.md) · [Prediction counts](summary/road_history_prediction.csv) ·
[Coverage](summary/road_history_coverage.csv) · [Failed checks](summary/road_history_reasons.csv) ·
[Python exercise](learning.md#139-what-does-the-road-check-add)

## Comparing the same forecasts

![Prior wind and road checks caught nine losses with 14 false alarms. The 1 mph example caught 14 with 31 false alarms.](summary/road_history.svg)

A **loss** means the next scheduled forecast no longer justifies any
of the four fixed road estimates. The 16 losses and 40 retained fits
below include each opening issue, directed route and departure delay
once. The last column charges one error for either kind of mistake.

| Rule at opening | Caught | Missed | False alarms | Correctly quiet | Errors |
|---|---:|---:|---:|---:|---:|
| Expect the fit to hold | 0 | 16 | 0 | 40 | 16 |
| Previous wind checks at direct distance | 8 | 8 | 13 | 27 | 21 |
| Previous wind and road checks | 9 | 7 | 14 | 26 | 21 |
| 1 mph calmer here and windier there | 14 | 2 | 31 | 9 | 33 |

* Checking road estimates against the previous wind limit added **two**
  warnings over the direct test. It caught one more loss and added one
  false alarm. Of 33 drives that both issues supported, seven still lost
  their fit on the next forecast.
* The hypothetical change affects wind and gusts at both camps. It
  caught five more losses than the earlier road check at the cost of
  17 more false alarms. These are differences in totals. The two rules
  may flag different drives.
* The simplest rule had the fewest errors at equal cost. It also missed
  every loss. A traveler who particularly dislikes wasted drives might
  reasonably give those misses more weight. This study measured neither
  the costs of mistakes nor whether an alert would have helped.

Without collapsing duplicate search filters, the same comparison has
96 proposals. Persistence made 26 errors, both earlier-forecast rules
made 32 each and the wind example made 58. The two prior rules differ
in which proposals they missed.

## What changed on the drive?

Start with **all 99** original fits eligible for the
[next-issue comparison](road_followup.md), including the three missing
a previous forecast. Five lost their last road fit while still passing
at direct distance. Another 22 failed a direct requirement.

| Failed requirement | Proposals | Sole reason in proposals | Distinct comparisons | Sole reason in distinct comparisons |
|---|---:|---:|---:|---:|
| Daytime gain of 10 on at least three of five dates | 9 | 8 | 5 | 4 |
| No date loses more than 10 Daytime points | 8 | 5 | 5 | 3 |
| Average Daytime gain covers direct travel cost | 7 | 4 | 5 | 3 |
| Destination averages at least 60 Daytime points | 1 | 0 | 1 | 0 |
| At least five extra comfortable hours | 1 | 1 | 1 | 1 |
| Starting camp averages below 80 Daytime points | 0 | 0 | 0 | 0 |
| General gain of at least 10 points | 0 | 0 | 0 | 0 |

Four proposals failed two requirements at once. Counting duplicates
once leaves 14 direct failures, including three with two reasons.
Adding the rows would count these cases twice. The atlas now shows
[Daily gains](operations.md#why-a-saved-move-falls-short) with every
failed check, including the date of the largest daytime loss when it
exceeds 10 points.

## How much independent evidence is there?

There were 14 directed routes and 13 opening forecasts in the 56
matched comparisons. At most **three** five-date windows can be
selected without sharing a date. They can still share weather. Dropping
any one opening issue leaves the prior road rule with two to eight
more errors than persistence. Dropping any one route leaves three to
six more. The ranges in the CSV are differences against persistence
on the same remaining rows. They are sensitivity checks, not confidence
intervals. The [earlier study](repeat.md) shares part of this archive.

The [December replay](gain_hours_design.md) covers 181 hypothetical
moves. It set aside 35 missing updates, ten late ones, nine wind
reviews and 17 travel-day updates. Of 110 full comparisons, nine
started over the road limit and two lacked complete map tests. The
remaining 99 had an opening fit. The previous issue was missing for
three of these, including one loss. This leaves 96 proposals, or 56
distinct comparisons. No prediction was scored on an unmatched case.

Use only the runs initialized 12 hours before and after the opening
issue. The earlier **receipt** must precede the opening receipt. Both
must precede the next receipt, which must arrive before both local
midnights starting travel. Hold the ordered camps, forecast cells,
local hours, five dates, 9 AM setup, either direction, default comfort
settings and [four road estimates](road_gaps.md) fixed. A fit allows
equality at the wind limit. All three issues use the same IFS model.
The map is applied retrospectively. Agreement does not establish road
access, measured wind accuracy or comfort at a campsite. No personal
trip records or winter evaluation outcomes enter the study.

## Reproduce the checks

From the public checkout run

```sh
python -S -m unittest discover -s research -p test_road_history.py
python -S research/road_history_chart.py --verify
node --test research/test_review.js
```

With the matching private archive and atlas, run
`python -S research/road_history.py --verify` and
`node research/check_road_followup.js` with Playwright Core and Chromium.
The [Python analysis](road_history.py) verifies the frozen selection,
receipts and map inputs, then reconstructs each rule from hourly values.
The [JavaScript replay](road_history.js) uses the planner preview,
previous-issue road check and original saved trip. Compare all displayed
daily gains and threshold categories before accepting the public tables.
Use `--save` to retain a local replay.

Fuente: INEGI, Red Nacional de Caminos 2026. [Source details](rnc.md#sources-and-checks).
Baja Wind calculations use modified ECMWF IFS forecasts via
[Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
