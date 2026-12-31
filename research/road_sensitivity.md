# When the road tests disagree, what should you check?

**Stage 137 · 31 December 2026 UTC · Exploratory forecast replay**

Check the stretches of unpaved rural road away from camp. In **all 19**
mixed proposals, the forecast wind advantage justified the distance
only when those roads were allowed. Searching farther from the pins
changed some distances but never changed the answer here.

The [planner](operations.md#check-the-drive-before-saving) now says which
assumption matters. Try **Compare roads** at the save button. Then check
the actual one-way distance and whether those roads are usable.

![Of 19 mixed proposals, 12 fail at direct distance, four have no map estimate within the limit and three retain a fit after changing wind by one mph at both camps.](summary/road_sensitivity.svg)

[Analysis plan](road_sensitivity_design.md) · [Grouped counts](summary/road_sensitivity.csv) ·
[Python exercise](learning.md#137-when-does-the-road-change-the-answer)

## What changed with the wind?

Start with the same 19 proposals on five routes. Hold departure, destination,
five local days and 9 AM setup fixed. Lower the starting camp's wind and
gusts by 1 mph and raise the destination's by 1 mph at every hour.

* **12** lost the move even at straight-line distance. Finding a better
  road would not rescue that comparison.
* **4** passed the direct test, but every road estimate exceeded the
  new limit. This is where the wind examples used to leave out an
  important qualification.
* **3** still fit on the broader road network. All three depended on
  allowing unpaved roads beyond the approaches. They covered **two
  directed routes and two forecast issues**.

The 19 proposals came from nine forecast issues. Counting the same issue,
route and departure timing once across both fee filters gives 14
combinations. The corresponding split is eight direct failures, four over
on every map test and two with a fit. Neither counting method separates
overlapping weather systems.

## What about drives that looked easy?

The table counts proposals with at least one estimate inside the limit
and all four measurements available. The full sample also includes
14 proposals originally over in every test and nine with missing
measurements. Read each row as a separate change to the same weather.

| Wind and gusts | All 181 proposals | Originally mixed, 19 | Originally all fit, 139 |
|---|---:|---:|---:|
| Original | 158 | 19 | 139 |
| 1 mph calmer here and 1 mph windier there | 35 | 3 | 32 |
| 2 mph calmer here | 29 | 0 | 29 |
| 2 mph windier there | 32 | 3 | 29 |

Even among the 139 that cleared every original road test, 104 fell
short at direct distance in the two-camp example. Three more exceeded
the new limit in every road test. Of the 32 with a remaining fit, two depended on
the surface rule. **A road that fits today’s forecast can stop fitting
when the expected wind advantage shrinks.** The exercise does not
measure the probability of that change.

## What the tests mean

The [four INEGI comparisons](road_gaps.md#what-the-road-table-measures)
use the same network. Try 1 km and 3 km around each endpoint, with
straight lines between the road and both pins counted in full. For each
radius compare allowing unpaved rural roads anywhere with allowing them
only on links lying entirely within 15 km of either camp. A road with
unknown surface may be unpaved in either test.

Compare across surface rules at fixed radius, then across radii at
fixed rule. A change in both comparisons means both assumptions matter.
Only surface differences occurred in the archived sample. The other
patterns have synthetic tests. Keep a missing or unmeasured distance
separate even if another estimate fits. No test verifies an entrance,
current conditions, driving time, permission or a real itinerary.

The [planned comparison](road_sensitivity_design.md) followed inspection
of the original 19 mixed proposals. It preceded the join to the changed
wind scenarios. The original 181 moves use 21 routes and 19 forecast
issues. Some cases share both dates and forecasts. The results describe
the planner under specified inputs. They establish no geographic
prevalence or measured forecast skill. The [winter evaluation](prospective.py)
stays separate.

## Reproduce the counts

In the CSV, `group` is the original sample. `example` changes the wind,
with `split` for one mph at each camp. `direct` means the alternative
no longer qualifies even before allowing for a longer road. `over`
means every estimate exceeds the new limit. `surface`, `radius` and
`both` identify mixed comparisons. `any_fit` sums those three and
`within`. Exclude both subtotal rows, `all` and `any_fit`, when counting
the separate outcomes. Routes and forecast issues can overlap across
categories.

Run the public checks from the repository root.

```sh
python -S -m unittest discover -s research -p test_road_sensitivity.py
python -S research/road_sensitivity_chart.py --verify
node --test research/test_planner.js
```

With the authorized local archives and matching rebuilt atlas, run
`python -S research/road_sensitivity.py --verify` and
`node research/check_save_road.js` with Playwright Core and Chromium.
The [replay](road_sensitivity.py) checks frozen inputs, direct decisions,
unrounded road lengths, and the browser classifications. The browser
check compares all 303 qualifying wind limits to the original data.
The preview leaves scores, saved decisions and automated reviews alone.

Fuente: INEGI, Red Nacional de Caminos 2026. [Source details](rnc.md#sources-and-checks).
Baja Wind calculations use modified ECMWF IFS forecasts via
[Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
