# When does the usual windier site change?

**Stage 123 · 31 December 2026 · Retrospective development study**

A correction learned separately at each airport reduced average error in the
wind difference from **4.26 to 3.78 mph**. It caught 50 more hours when the usual
airport was windier and **eight fewer** when the other airport was windier.
That tradeoff matters for a camper looking for a reason to change plans.

![Of 127 large differences in the usual direction, raw IFS caught 41 and the site correction caught 91. Of 86 in the other direction, IFS caught 40 and the correction caught 32.](summary/airport_turns.svg)

[Run the Python exercise](learning.md#123-would-moving-gain-five-hours) ·
[Read the design](airport_turns_design.md) · [Inspect the counts](summary/airport_turns.csv) ·
[Check the atlas display](operations.md#which-hours-change)

## Where we could test both directions

In our [same-cell test](pair_wind.md), none of the models called a large
difference with stronger winds at the SMN station. We wanted examples with
large differences in both directions. We took every pair within 200 km among
six airports in the original pilot. Each endpoint has a distinct IFS land
point from its partner. Loreto had no partner in range. Three pairs share
airports in the south. The fourth connects two northern airports.

A large difference means at least 2 mph. In every pair, B had more large
hours than A in October. We call B the usual windier side. A reversal means
A was windier by at least 2 mph in that hour. It need not follow an hour with
the opposite order. The local dates count separately for each pair.

| Airport A / B | km | October matches / 160 | October large A / B | November matches / 120 | November large A / B | Days with both signs / 15 |
|---|---:|---:|---:|---:|---:|---:|
| La Paz / San José del Cabo | 121 | 76 | 28 / 32 | 58 | 14 / 22 | 7 |
| La Paz / Cabo San Lucas | 132 | 114 | 31 / 54 | 92 | 35 / 34 | 8 |
| Mexicali / Tijuana | 162 | 125 | 33 / 71 | 88 | 15 / 52 | 10 |
| San José del Cabo / Cabo San Lucas | 32 | 82 | 23 / 41 | 61 | 22 / 19 | 6 |

The [October screen](summary/airport_history.csv) required 80 paired hours
and ten large differences in each direction, with each direction present
in at least three weeks. The first pair fell four hours short. All four
remain visible. On the other three alone, the local correction caught
81 of 105 usual cases and 25 of 72 reversals. Raw IFS caught 38 and 31.

**None of these pairs passes the [coastal screen](airport_screen.md) at both
ends.** Distance inland or elevation excludes at least one endpoint in
each pair. A common archive cannot establish comparable siting, sensor
height, exposure, averaging intervals or independence from forecast inputs.
These reports cannot validate wind shelter at a beach.

## What changes with the predictor?

We fit on the four October Monday runs, skipped November 2, then used the
November 9, 16 and 23 runs. Each 00 UTC issue covers Tuesday through Saturday,
09 to 16 local starts. The northern clock moves one hour later in UTC in
November. We used 1,648 individual reports across 1,680 training and evaluation
targets. The nearest unique report within 20 minutes of each target must
have a speed. The two reports must also be within five minutes of each other
for the primary paired comparison. Missing pairs never become ties.

The **site correction** adds that airport's October mean observed minus
forecast speed to each forecast. The **hourly mean** uses local observations
alone. Neither is available at an unmeasured camp. Both transfer models fit
October speed errors in the opposite region. One uses speed, lead and
local hour. The other adds east and north wind components. The two northern
airports trained the southern models and four southern airports trained the
northern ones. Each station hour enters a fit once, even if it contributes
to several pair comparisons.

| Method | Mean absolute gap error, mph | Correct large calls / calls | Called the opposite large gap | Balanced recall |
|---|---:|---:|---:|---:|
| Tie | 4.14 | 0 / 0 | 0 | 0% |
| Usual side | Sign only | 127 / 299 | 86 | 50% |
| Mean by local hour | 4.30 | 72 / 151 | 38 | 28% |
| Raw IFS | 4.26 | 81 / 166 | 33 | 39% |
| IFS plus site correction | 3.78 | 123 / 203 | 27 | 54% |
| Transfer with speed and time | 3.99 | 63 / 120 | 20 | 31% |
| Transfer adding direction | 4.07 | 75 / 139 | 27 | 38% |

The table pools the 299 matched pair hours. We average the two fractions
caught, giving each direction equal weight. An always-B call scores 50%
by construction and makes 172 false calls. A correct large call needs
the right side and size category. Predicting a small gap misses a large
event. The absolute error uses the signed speed difference at every match.
The CSV reports results by pair and week so that pooled counts can be
checked. Do not average the weekly percentages to reconstruct the pool.

Adding wind direction caught 12 more reversals than transfer with speed and
time alone. It also made seven more false calls and increased average error.
At the closest pair, both raw and site-corrected IFS found just 4 of 22
reversals and 11 of 19 usual cases. There is little reason to apply the
pooled result to a short drive.

We also widened each reported speed to the [code interval](reporting.md).
Only 163 of the 213 large gaps stayed large throughout both intervals. Raw
IFS found 32 of 63 reversals and 36 of 100 usual cases there. The site
correction found 27 and 78. This check only varies the speed coding.

## Would the drive have been worth it?

We started at the airport with more paired October hours at or below 9 mph
(A in all four pairs). A switch needs at least five additional such hours
over 40 local starts. Forecasts use all 40 hours before checking report
availability. Each missing pair could cost one hour or add one. The
[decision table](summary/airport_moves.csv) records the resulting bounds.

| Maximum separation of report minutes | Paired hours / 480 | Gain of 5 supported | Below 5 | Unresolved |
|---|---:|---:|---:|---:|
| Same minute | 73 | 0 | 0 | 12 |
| Five minutes, primary | 299 | 0 | 3 | 9 |
| Ten minutes | 421 | 1 | 6 | 5 |

At five minutes, **all four raw IFS switches and both site-corrected
switches were unresolved**. The three cases clearly below five were stays
under every method. Direction transfer suggested four switches and the
speed and time model suggested three. The tie, habitual sign and hourly
mean suggested none. The categorical baselines stay by design.

For La Paz to Cabo San Lucas on the November 23 issue, raw IFS predicted
28 extra hours. The 29 tightly paired reports showed ten extra hours. With
11 missing, the full gain could range from −1 to +21. Allowing ten minutes
between reports gave 39 matches and a range of +11 to +13. All four
IFS-based methods called that switch. A wider time window changes the
observations we accept. It does not establish what happened simultaneously.

This test omits travel, setup, gusts, access and forecast stability.
The atlas uses comfort scores and its existing move rules. [Which hours
change?](operations.md#which-hours-change) makes the gain and loss visible
on an actual drive comparison. The airport results supply no correction
to that display. Three reused weeks, overlapping pairs and shared weather
preclude conclusions about future performance. Prioritize synchronized
readings at both ends before fitting another correction. Keep the
[winter evaluation](protocol.md) separate.

## Reproduce the comparison

The public tables, tests and figure work with the Python standard library.
Run at the repository root.

```powershell
python -S -m unittest discover -s research -p test_airport_turns.py
python -S research/airport_turns_chart.py --verify
```

The full [driver](airport_turns.py) also requires NumPy, Node, the original
private pilot responses, archived observation receipts and frozen airport
screen report. It checks file digests, issue and retrieval dates, grid
identities, clocks and units offline. With those files in place, run
`python research/airport_turns.py --verify`. Add `--save` to keep the
inputs' identifiers, matches, fits, predictions and runtime versions in a
private replay. The driver refuses to overwrite changed tables. A separate
nearest-time search and augmented least squares calculation reproduced the
3,600 individual November predictions and all decision rows.

Forecasts are derived from ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted
units, aligned local hours and calculated differences, corrections and
decision counts. Routine airport reports came from the
[Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS).
The forecasts were retrieved retrospectively. This experiment cannot show
what was available before departure.
