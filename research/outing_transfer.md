# Can a nearby station stand in?

**Stage 170 · January 1, 2027 UTC · Exploratory**

For these six stations, **pooling the two other stations in the region gave better estimates of outing risk than taking the closest one alone**. That held in each December week, even allowing for missing readings. The closest pair was 76.6 km apart. We still need evidence at the much shorter distances that matter when choosing a camp.

[Try the comparison](margin_view.html) · [Design fixed before estimation](outing_transfer_design.md) · [Python](outing_transfer.py) · [Results](summary/outing_transfer.csv) · [Station pairs](summary/outing_neighbors.csv)

## What could we have known in advance?

Consider a three-hour outing. The first start allowed by both the Monday and day-of forecasts is available. How likely is the sustained wind to go over 9 mph? Suppose we have no past measurements at the destination. We can borrow the fraction of similar outings that failed elsewhere. We tested which records to borrow.

We kept the [same first starts](shared_margin.md) and the same six stations. We estimated rates on Tuesday through Saturday from November 10–28, 2026. We then used the same rates throughout December 1–5 and 8–12. At each station we left all its earlier outcomes out of the borrowed rates. The same-station estimate shows what having local reports might add. The forecasts were retrieved retrospectively. These weeks have been studied before.

For the primary comparison the camper was ready by 9 AM. Each forecast had to allow the same three hourly slots at or below 9 mph, ending by 5 PM local time. One sustained wind report above the limit established failure. Success required all 18 ten-minute reports at or below the limit. Otherwise we kept the result unknown. A second comparison started looking at noon. Those choices can overlap the morning ones.

| Ready by | Station-days | No shared start | Within limit | Over | Unknown |
|---|---:|---:|---:|---:|---:|
| 9 AM | 60 | 16 | 26 | 13 | 5 |
| Noon | 60 | 28 | 15 | 17 | 0 |

## Which source worked best?

A Brier score is the mean squared difference between the probability we gave to failure and the outcome, with failure coded as 1. Smaller is better. For example, predicting a 20% chance when the outing failed costs 0.64, compared with 0.04 when it succeeded. These scores cover the 39 and 32 outings with known results.

| Source of earlier reports | 9 AM | Noon |
|---|---:|---:|
| Both other stations in the region | 0.2351 | 0.2682 |
| Nearest alone | 0.2982 | 0.4018 |
| Farther of the two | 0.2958 | 0.2758 |
| All five other stations | 0.2563 | 0.2903 |
| Three stations at the opposite end of Baja | 0.2961 | 0.3330 |
| Upwind terrain and water match | 0.2719 | 0.4108 |
| Same match with bearings reversed | 0.3251 | 0.4261 |
| Regional pair, matching the start hour | 0.2386 | 0.2712 |
| Nearest, matching the start hour | 0.3301 | 0.4529 |
| Same station | 0.2204 | 0.1737 |
| Same station, matching the start hour | 0.2289 | 0.1768 |
| Always predict zero risk | 0.3333 | 0.5313 |

We pooled resolved outings before adding one success and one failure per rate. To match a local start hour, we added five equivalent outings at the corresponding overall rate to the records for that hour. When no starts matched we kept that rate. This happened once per source in the morning and once each for the nearest and same-station methods at noon. Matching the hour increased pooled error in all six comparisons.

**Distance.** The nearest station was also the closest of all five alternatives. Compared with the regional pair, using just that station added 0.0536 to 0.0628 error across all 44 morning outings. This range assigns each unknown the same possible outcome for both predictions. At noon it added 0.1336. The disadvantage persisted when omitting any one station as an evaluation target, leaving its earlier reports available for other targets. Pooling changes the amount of history as well as the geography. This cannot establish how error varies with distance.

| Destination | Nearest source | km | Morning offers | Noon offers |
|---|---|---:|---:|---:|
| Cabo Pulmo | Todos Santos | 80.7 | 7 | 4 |
| La Paz | Todos Santos | 76.6 | 7 | 3 |
| Playas de Rosarito | San Quintín | 231.8 | 8 | 7 |
| San Quintín | San Felipe | 117.9 | 6 | 4 |
| San Felipe | San Quintín | 117.9 | 6 | 5 |
| Todos Santos | La Paz | 76.6 | 10 | 9 |

The longest link was the only one beyond 200 km. There the closest source actually beat pooling on the eight morning offers. At Todos Santos, borrowing from La Paz missed all eight noon failures under the review rule below. Omitting Todos Santos reduced the noon disadvantage of using the nearest station to 0.0212.

**Geography and wind direction.** For each of the three target hours we took the day-of wind direction and compared the same sector at the destination and each candidate station. The frozen profiles use 16 sectors, terrain horizon angles through 5 km and the fraction of sampled points over water out to 10 km. We scaled each feature using only the two candidates, then borrowed the entire earlier rate of the better match. The [design](outing_transfer_design.md) gives the formula and tie rules.

This selected the farther station 17 of 44 times in the morning and 13 of 32 at noon. Rotating the bearings by 180° changed the source 13 and seven times respectively. The actual bearings beat the reversed ones in both weeks for both setups. The upwind method still lost to pooling. The result at noon was particularly sensitive to San Quintín. Without it the advantage over reversed bearings fell from 0.0152 to 0.0059. Neither the direction check nor this small sample establishes that terrain caused the errors.

**Local reports.** The station's own earlier rate did best on pooled known results. All five missing morning outcomes were at La Paz, where only two were known. Across all 44 mornings the same-station difference from the regional pair could range from −0.0712 to +0.0681. Omitting La Paz reversed the observed advantage. At noon the local rate improved error by 0.0946 and retained an advantage in each week and each omission. This is a reason to seek local measurements. It does not establish a correction we can apply to an unmeasured beach.

## Would the estimates improve a decision?

We flagged a forecast for review above a 50% chance of failure. Each flag on a successful outing and each missed failure count as one mistake. This arbitrary equal cost is for comparison only. The flag never changes a trip.

| Ready by | Source | Failures caught | Good outings flagged | Failures missed | Unknowns flagged | Known mistakes |
|---|---|---:|---:|---:|---:|---:|
| 9 AM | No flags | 0 | 0 | 13 | 0 | 13 |
| 9 AM | Regional pair | 4 | 5 | 9 | 5 | 14 |
| 9 AM | Nearest | 5 | 10 | 8 | 5 | 18 |
| 9 AM | Same station | 11 | 12 | 2 | 0 | 14 |
| Noon | No flags | 0 | 0 | 17 | 0 | 17 |
| Noon | Regional pair | 11 | 5 | 6 | 0 | 11 |
| Noon | Nearest | 4 | 7 | 13 | 0 | 20 |
| Noon | Same station | 13 | 5 | 4 | 0 | 9 |

In the morning, using local reports caught seven more failures than the regional pair and raised seven more false alarms. With either source the known mistake total exceeded that from leaving every start alone. At noon the local rule caught two additional failures without adding false alarms relative to the pair. We cannot infer better campsite rankings, saved driving or improved comfort. These tests cover sustained wind at instruments. They omit gusts, local shelter, travel and the value of rescheduling. Dates share weather, and station readings may have informed IFS.

## Reproduce the comparison

In the [results table](summary/outing_transfer.csv), use `group=all` for totals. The other groups select an issue week by its Monday date, a target station, or all targets except one (`omit`). `low` and `high` bound the difference from pooling over all offered starts. `paired_low` and `paired_high` use the method in `paired` as the reference. Negative values favor the candidate. These bounds describe gaps in the reports. They do not quantify sampling uncertainty. `empty` counts clock fallbacks. The [neighbor table](summary/outing_neighbors.csv) gives distances and counts by target. `flipped` counts changes when reversing the bearings.

Run `python -S research/margin_view.py` and `python -S -m unittest discover -s research -p test_outing_transfer.py` from the public checkout. The [lesson](learning.md#170-which-mistakes-are-we-willing-to-make) uses just the public CSV. With a built atlas and Playwright Core, `node research/check_margin_view.js` exercises all 36 station comparisons and the 114 timing comparisons at four widths.

With the original offline pilot, forecasts, geography and Node, run `python -S research/outing_transfer.py --verify`. Add `--save` to retain the private report. The script checks the earlier choices and estimates, validates forecast directions against the same station and UTC hours, checks the new prediction digest before joining December reports and reproduces all four prior tables. A separate calculation from raw timestamps, speeds and directions checked 1,200 timing choices, 912 estimates and all error bounds by enumerating possible missing results. Winter evaluation outcomes stayed closed.

Modified ECMWF IFS via Open-Meteo Single Runs, CC BY 4.0. Station reports and catalog from SMN, CONAGUA SIVEA. We converted speeds, matched directions and summarized errors. Shoreline from GSHHG 2.3.7, Paul Wessel and Walter H. F. Smith. Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. [Sources, licenses and spatial conventions](exposure.md#data-credits-and-spatial-conventions).
