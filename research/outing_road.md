# How late can you set up and still gain time outside?

**415 of 931 early gains disappeared by 5 PM.** When the wind looks better at another camp, check how much of that improvement comes on the first day. The [outing comparison](operations.md#comparing-an-outing-with-staying) now shows the last setup hour that preserves any extra comfortable time when the answer depends on arrival.

![Of 931 comparisons with a gain at 9 AM, 712 kept a gain at noon, 574 at 3 PM and 516 at 5 PM.](summary/outing_road.svg)

## What changed with arrival time

We replayed every pair of eligible camps within 100 km direct, in both directions, at each available issue. Each comparison covers the next five full local dates. Staying keeps every hour scoring at least 80 between 9 AM and 5 PM. The drive loses the hours before setup on the first date only. No waiting days or overnight drives. The last qualifying time can fall between two windy stretches because only comfortable hours count toward the difference.

Of 1,980 comparisons, 1,049 had no advantage even with setup by 9 AM. Of the remaining 931, the gain disappeared by noon in 219, by 3 PM in another 138 and by 5 PM in 58 more. Those 415 cases spanned 90 directed pairs and all 18 issues. The other 516 retained at least one hour even if the drive took all the first daytime. This one-hour threshold answers a question about time outside. The [relocation rules](operations.md#what-justifies-a-move) demand more.

## What the road map adds

Suppose you have a separate 100 km one-way road budget. The search circle alone cannot check that budget. These [INEGI road tests](rnc.md) match a road vertex within 1 km of each listed pin. One test allows unpaved rural roads throughout. The other confines them to within 15 km of either camp.

| Road tests within 100 km | Directed pairs | Comparisons | Gain at 9 AM | Gain still at 5 PM |
|---|---:|---:|---:|---:|
| Both | 40 | 720 | 330 | 174 |
| Only with unpaved roads allowed throughout | 5 | 90 | 48 | 26 |
| Neither | 37 | 666 | 323 | 201 |
| Incomplete | 28 | 504 | 230 | 115 |

Even among the 516 gains that survived a late setup, 201 exceeded the budget on both tests. Another 115 lacked a complete road comparison. Checking the approach matters. When each pin could match a vertex within 3 km, 66 pairs fit on both maps, nine only on the broader map, 29 on neither, and six lacked a full measurement. A larger radius can skip more of the drive. The two radii describe the same trips.

The map shows whole kilometres rounded down. At the 1 km radius, 18 individual map checks displayed a fit despite exceeding 100 km in unrounded metres. At 3 km there were 54. Each underlying distance is reused across 18 issues. The tests do not establish access, turn restrictions, road conditions or travel times. Fuente: INEGI, Red Nacional de Caminos 2026. Calculations by Baja Wind.

## Scope and reproduction

This is an exploratory forecast replay. [Design](outing_road_design.md) · [Public counts](summary/outing_road.csv) · [Python exercise](learning.md#116-how-many-early-gains-survive-setup)

The [stay archive](stay_design.md) covers December 17 at 12 UTC to December 30 at 12 UTC. Of 27 scheduled issues, nine were missing. At receipt of each available issue, 32 eligible camps yielded 116 ordered pairs inside the direct radius across all fees. Six pairs per issue shared a forecast point, leaving 110 comparable pairs per issue. All five dates were complete. The motivating December 31 forecast is outside the replay.

For an authorized local build with the frozen forecasts, roster and both [road layers](crossing_layer.py), run `python -S research/outing_road.py --verify`. The [Python replay](outing_road.py) reconstructs the hours from the original km/h inputs. It checks all nine arrival times, last qualifying hour and four map values against the [application replay](outing_road.js). Add `--save` to preserve the private report and hashes. With the public repository alone, run `python -S research/outing_road_chart.py --verify` to reproduce the figure.

Repeated camps, reversed drives, overlapping dates and repeated weather are dependent. These comparisons do not measure actual trips or prove that driving improved a stay. Testing that would require measured driving and setup times plus independent conditions at both camps. The application uses no assumed road speed and never chooses a new destination from these tests.
