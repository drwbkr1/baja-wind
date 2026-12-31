# Why did looking downwind score better?

**Stage 129 · December 31, 2026 UTC · Retrospective station experiment**

Reversing the terrain and ocean lookup improved the prediction of **how
the difference between two stations changed from week to week**. It
slightly worsened the prediction of their average difference. A single
northern pair accounted for 94% of the total error reduction on Monday
and 69% on Tuesday. The simpler speed model beat both geographic models
on that pair.

The direction convention checked out. The reversed model still made
**worse travel decisions**. Compared with the upwind model, it gave up
about 8–9 minutes of calm time per Tuesday start on average. Keep the
atlas forecast, comfort settings and relocation rules unchanged.

![Across 16 angles, 180 and 202.5 degrees have nearly identical Tuesday errors. Their drives yield 0.31 to 0.63 and 1.98 to 2.30 equivalent calm hours per start, respectively.](summary/bearing_control.svg)

[Design](bearing_control_design.md) · [Errors](summary/bearing_scores.csv) ·
[Pairs and weeks](summary/bearing_groups.csv) · [Drive results](summary/bearing_drives.csv) ·
[Python exercise](learning.md#129-where-did-the-error-fall)

## The three decisions that changed

Consider the Tuesday, November 17 choice between La Paz and Todos Santos. The
upwind model estimated 4.82 extra calm hours over five days after
travel. The reversed model estimated 5.02. That cleared the study's
five-hour cutoff by about a minute. Driving would have **cost 6.33 to
8.33 equivalent calm hours**, even allowing for missing readings.

Here are all three changes on Tuesday. This breakdown follows up on
the aggregate result. A positive number favors the reversed model.

| Tuesday in 2026 | Simulated station drive | Change from upwind | Effect in equivalent calm hours |
|---|---|---|---:|
| Nov 17 | Cabo Pulmo to Todos Santos | Canceled | −6.00 to −4.67 |
| Nov 17 | La Paz to Todos Santos | Added | −8.33 to −6.33 |
| Dec 1 | San Quintín to San Felipe | Added | +6.83 |

The two November decisions use the same Todos Santos hours with opposite
signs. **Subtract the decisions before bounding the missing observations.**
That cancels the shared reports. The three changes together cost 5.5 to
6.17 equivalent calm hours across 40 starts, including 37 unchanged ones.
Adding the endpoints of the separate ranges would overstate uncertainty.

| Forecast and model | Moves | Cleared five hours | Fell short | Unknown | Mean hours over staying per start |
|---|---:|---:|---:|---:|---:|
| Monday upwind | 5 | 1 | 3 | 1 | +0.48 to +0.79 |
| Monday reversed | 6 | 2 | 4 | 0 | +0.34 to +0.61 |
| Tuesday upwind | 7 | 2 | 4 | 1 | +0.46 to +0.77 |
| Tuesday reversed | 8 | 3 | 5 | 0 | +0.31 to +0.63 |
| Tuesday raw IFS | 14 | 5 | 9 | 0 | −0.08 to +0.47 |
| Tuesday speed model | 3 | 0 | 3 | 0 | −0.17 to +0.10 |
| Tuesday direction model | 6 | 2 | 4 | 0 | +0.34 to +0.61 |
| October local hourly rate | 10 | 5 | 4 | 1 | +1.44 to +2.15 |

Monday also changed three decisions, costing 0.146–0.179 hours per
start. These are differences between models on the same forecast date.
The [earlier update study](drive_update.md) compares dates for the same
model. The local hourly rate requires prior measurements at both sites.

For each start, staying retains 40 daytime hours. Driving retains 37 at
the destination with setup by Tuesday noon. Six ten-minute reports at
or below 9 mph count as one equivalent calm hour even if separated.
Travel uses all available reports at each end. The intervals bound
missing readings only. Actual driving times, comfort, gusts and forecast
delivery on those mornings are unknown.

## What improved in the hourly predictions?

At each matched minute, score +1 if only the second station is calm, −1
if only the first is calm and 0 otherwise. Predict the difference in
their probabilities of calm. Reversing station order changes both signs
and leaves squared error unchanged. We counted each pair once, retaining
4,260 of 4,440 scheduled comparisons after setup. Eighteen of 740 hours
had no paired reports. Every model uses the same available minutes.

| Tuesday predictor | Pair average | Day and hour | Week to week | Within hour | Total mean squared error |
|---|---:|---:|---:|---:|---:|
| Speed | 0.1044 | 0.0447 | 0.1661 | 0.1023 | 0.4175 |
| Speed, time and direction | 0.1166 | 0.0456 | 0.1599 | 0.1023 | 0.4244 |
| Add upwind hills and ocean | 0.1005 | 0.0515 | 0.1853 | 0.1023 | 0.4396 |
| Look downwind instead | 0.1050 | 0.0401 | 0.1493 | 0.1023 | 0.3967 |
| Local hourly rate | 0.0523 | 0.0644 | 0.1880 | 0.1023 | 0.4070 |

The columns split the same squared errors. Start with the average
prediction error for each pair and square it. Next measure how the
typical error for each weekday and hour differs from that pair average.
Then measure departures from that typical error across the five weeks.
Finally, measure variation between reports inside each hour. All four
parts use matched counts as weights and add up before rounding.
For example, the third column compares Tuesday at noon at a particular
pair with Tuesday at noon at that same pair in other weeks. The fourth
is identical across hourly forecasts.

Changes between weeks accounted for **84%** of Tuesday's total reduction
and 74% of Monday's. Keeping only the 130 pair and time combinations
with all 30 reports over five weeks gave 0.1909 versus 0.1536 for
Tuesday's week component. Giving the 20 pair-weeks equal weight gave
total errors of 0.4432 versus 0.4001. Both checks retain the difference.

## How much depends on a single pair?

| Pair | Matched marks | Tuesday upwind | Tuesday reversed | Tuesday speed |
|---|---:|---:|---:|---:|
| Cabo Pulmo and La Paz | 1,028 | 0.4575 | 0.4174 | 0.5390 |
| Cabo Pulmo and Todos Santos | 1,102 | 0.3800 | 0.3512 | 0.4079 |
| La Paz and Todos Santos | 1,020 | 0.4380 | 0.4546 | 0.3955 |
| San Quintín and San Felipe | 1,110 | 0.4837 | 0.3694 | 0.3346 |

The San Quintín and San Felipe comparison accounts for 26% of the
readings. Removing it reduced the benefit of reversing the
lookup from 0.0429 to 0.0178 on Tuesday and from 0.0337 to 0.0027 on
Monday. In the north, upwind geography raised Tuesday error from
0.3652 for direction alone to 0.4837. Reversing recovered much of that
loss, reaching 0.3694. **Neither improved on direction alone there.**
The three southern pairs share stations. The local hourly rate beat
both geographic models across those three pairs on both days.

The reversed model had lower total error in two of five Monday weeks
and four of five Tuesday weeks. The pooled difference stayed positive
when dropping any one week. Omitting Cabo Pulmo as a training station
gave Tuesday errors of 0.4603 upwind and 0.4170 reversed. Its
[location and elevation discrepancy](exposure.md#geography-check-added-before-scoring)
remains unresolved.

## Why this gives no new steering rule

The 16 comparisons turned both geographic features from the wind source
clockwise, one 22.5° step at a time. We rebuilt every terrain and
shoreline profile and independently checked the compass lookup against
the forecast vector. Only the map lookup turned. The October fits used
the same wind, time, scaling procedure and penalty in every experiment.
Each model learned from the opposite region. The 0° and 180° versions
reproduced the [earlier forecasts](gain_evidence.md) exactly.

With just the terrain feature added, Tuesday error was 0.4346 upwind
and 0.3961 reversed. With just ocean share it was 0.4442 and 0.4240.
The terrain feature alone reproduced most of the improvement on this
panel. That cannot distinguish a terrain effect from a correlation
with the prevailing wind, site differences or the few training stations.

The 180° and 202.5° examples in the figure were selected after seeing
the results. Their Tuesday errors differed by only 0.00016. Yet the
202.5° version proposed ten moves and gained 1.98–2.30 hours per start
over staying. With Cabo Pulmo removed as a donor it gained only
0.39–0.71. Choosing a direction from this sweep would fit these five
weeks twice. These results establish no benefit at a new beach.

## Reproduce and interpret the files

From a public checkout run `python -S -m unittest discover -s research -p test_bearing_control.py`
and `python -S research/bearing_control_chart.py --verify`. The
[Python exercise](learning.md#129-where-did-the-error-fall) needs only
the standard library.

- In the scores and drives tables, `turn_deg` is blank for references.
  `geography` and `reverse` are the 0° and 180° joint models. `hill`
  and `sea` rows add one feature to direction. Suffixes count sector
  steps. `omit` excludes Cabo Pulmo from training transfers only.
- In the groups table, `without_mse` drops that group. A single week
  has no within-slot variation between weeks by construction.
- In the drives table, `changed` counts disagreements with upwind on
  the same day and training pool. `low` and `high` compare with staying.
  `vs_upwind_low` and `vs_upwind_high` compare directly with upwind.
  Positive values favor the row's method.

The full replay requires the original private [spatial environment and
source files](exposure.md#reproduce-the-experiment), archived October
fits and development data. Run `python research/bearing_control.py --verify`
in that environment. Add `--save` to retain a private replay. A separate
calculation checked the training gradients, 96,000 geographic predictions,
direct minute residuals, drive choices and missing-data bounds.

The five retrospective Monday runs span November 9 to December 7, 2026.
The December 14 pair missed the receipt deadlines. No winter outcomes
or personal check-ins entered this study. Source data and profiles stay
private. Modified ECMWF IFS via Open-Meteo, CC BY 4.0. SMN observations
via CONAGUA. Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014
and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS
by the European Union and ESA. All rights reserved. Shoreline from
GSHHG 2.3.7, Wessel and Smith. [Sources, processing and licences](exposure.md#data-credits-and-spatial-conventions).
