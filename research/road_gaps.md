# Could a shorter drive work on the map?

**Stage 132 · 31 December 2026 UTC · Exploratory analysis of national road data and archived forecasts**

The [wind replay](wind_distance.md) found nine cases where a shorter drive
would rescue the move if wind and gusts were 1 mph calmer here and 1 mph
stronger there. **Seven exceeded the wind limit in all four road tests.
The other two were the same drive on different forecasts.** An area pin
at one end leaves the actual entrance uncertain. No reviewed pair-specific
road report covered any of the four routes.

In the [atlas](operations.md#compare-road-surfaces), a shorter drive can
still make a difference to the wind calculation. **Over on map** means
every national road test exceeded the example's limit. Check actual
entrances before treating a shorter drive as available.

![Tests within the limit for one of seven, none of ten, and two of nine moves in three different wind examples.](summary/road_gaps.svg)

[Design](road_gaps_design.md) · [Trips and routes](summary/road_gaps_trips.csv) ·
[Road tests](summary/road_gaps_tests.csv) · [Python exercise](learning.md#132-do-the-last-kilometres-matter)

## What happened on the four routes?

The starting point was a hypothetical one-way drive 25 km longer than
the straight-line distance rounded up. Keep noon setup and the same
five local days. Out of 157 moves still supported by the original
forecast, 124 failed the two-camp wind change. In nine of those a shorter
entry alone could restore the move. Only these nine enter the primary
comparison. We used their original wind cutoffs without selecting new
destinations or changing the travel dates.

* On three routes, six proposals exceeded the limit even when the
  drive could start and finish anywhere on a retained road within 3 km
  of each pin. That test ignores both gaps between pins and roads.
* On the fourth route, two forecasts allowed enough distance for all
  tests. Under another forecast, the narrower wind margin made the
  drive look possible only when the wider circle omitted parts of
  both approaches. Counting those gaps put it over the limit too.

Five proposals involved area pins. All four routes exceeded a limit
at least once. Both apparent successes came from a single route with
different limits, so the route counts overlap. Each wind example in
the figure selects its own set of cases from the same forecast archive.

## What the road table measures

The old comparison offered a free start and finish at qualifying road
vertices. Now the atlas minimizes the sum of the straight line from the
first pin to a road vertex, the directed road distance, and the straight
line back to the second pin. Both vertices can change. Simply adding
two gaps to the old shortest path can miss a better combination.

For example, consider two hypothetical options. The first uses 49 km
of roads and two 900 m gaps. The second uses 50 km of roads and two
100 m gaps. The first wins on roads alone. The second wins with both
gaps at 50.2 km versus 50.8 km. Neither clears a 50 km cap. Rounding
either down could make it appear to fit.

The table displays the combined distance rounded **up** to a whole
kilometre. Testing that number against a whole-kilometre maximum
gives the same result as testing the unrounded length. Equality fits.
The surface details still describe only the mapped roads. The approach
lines have no known surface and may cross impassable ground or water.

## How often did this matter beyond the nine?

Check all 181 original forecast moves at 9 AM setup before the wind
changes. The four tests reuse each proposal. Read each row separately.

| Radius per pin | Rural unpaved links | Missing endpoint | Already over | Hidden by rounding | Over with gaps | Within |
|---|---|---:|---:|---:|---:|---:|
| 1 km | Allowed | 9 | 11 | 0 | 3 | 158 |
| 1 km | Near camps only | 9 | 33 | 0 | 0 | 139 |
| 3 km | Allowed | 0 | 11 | 0 | 4 | 166 |
| 3 km | Near camps only | 0 | 30 | 1 | 3 | 147 |

Across the four checks, **six proposals on three directed routes**
crossed the limit when the approaches counted. One of these also had a
different test exceeding the limit before rounding. Expanding the
matching radius turned a measured excess into a fit for three proposals
on roads alone and zero after counting both gaps. Missing endpoints
do not count as measured excesses.

All four tests were within the limit for 139 proposals, all over for
14, mixed for 19 and incomplete for nine. There were no disconnected
or sub-kilometre cases in this sample. The replay included 167
proposals with at least one area pin. Only five proposals, all on
one directed route, matched a locally reviewed road report. We used
reports solely to measure coverage.

### Reading the tables

In both files, `shorter` uses the noon detour cases and `opening`
uses moves passing at the direct distance with 9 AM setup under each
wind example. No eligible case lacked an allowed whole-kilometre entry.
In the trip table, `varying_km` counts appearances on routes with
different wind limits and `varying_result` counts appearances on
routes with different four-test results. `wider_fit_roads` and
`wider_fit_adjusted` count changes to a fit under either surface rule.
A missing test takes priority over the other results for that case.
In the test table, `motor` allows unpaved rural roads throughout.
`local` limits them to whole links within 15 km of either camp.

## Scope and reproduction

This is a sensitivity check of the planner. The 181 proposals share
weather, dates, 19 forecasts and 21 directed routes. The four tests use
one source and omit turn restrictions. The results establish neither
legal access nor the shortest usable drive. Forecast quality, road
conditions, driving time and the value of moving remain unmeasured.

The [layer builder](road_gaps_layer.py) verified the archived GeoPackage,
roster and directed road comparisons. The forward calculation used the
spatial index. A second reader checked a wider area without that index,
reversed the arcs and searched from the destination. It independently
recomputed spherical distances and compared lengths to within 1 mm.
All 1,472 scenarios on 368 ordered pairs matched, including unavailable
results. Short links below a kilometre stay unmeasured on screen.
The [Python study](road_gaps.py) repeated the opening calls and joined
the frozen [wind decisions](wind_distance_design.md). A separate
[JavaScript replay](road_gaps.js) checked selections, limits, display
values and classifications.

Run these checks from the public repository without private inputs.

```sh
python -S -m unittest discover -s research -p test_road_gaps.py
python -S research/road_gaps_chart.py --verify
node --test research/test_planner.js
```

With authorized local inputs, rebuild using the
[offline commands](operations.md#compare-road-surfaces), then run
`python -S research/road_gaps.py --verify` and
`node research/check_road_gaps.js`. The browser checks use three
archived issues, offline disposable storage, Chromium and Playwright
Core. No personal decisions or winter evaluation outcomes enter the
research. Keep source data and per-route measurements private.

Fuente: INEGI, Red Nacional de Caminos 2026.
[Source metadata and road assumptions](rnc.md#sources-and-checks).
Baja Wind calculated the scenarios using modified ECMWF IFS forecasts
via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
