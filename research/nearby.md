# How many nearby beaches can the forecast distinguish?

At 100 km, **20 of 27 starting camps** had at least two free beach leads. Only **17** had two or more distinct forecast points. Three searches showed several pins on the same model point. A shared point gives the atlas no basis for ranking local shelter.

[Search near a camp](operations.md#counting-forecast-points) · [Try the Python exercise](learning.md#38-how-many-nearby-camps-have-different-forecasts) · [Weekly comparison](local_picks.md)

## What the camper can compare

We used the reviewed December 15 roster with 14 free beach leads. Each eligible starting camp anchors one search. These counts describe the catalog and forecast grid for the selected dates. Many searches overlap.

| Starting area and coast filter | Starts | At least two pins | At least two points | Any point different from the start |
|---|---:|---:|---:|---:|
| Baja California, both coasts | 11 | 5 | 2 | 6 |
| Baja California Sur, both coasts | 16 | 15 | 15 | 16 |
| Both states, both coasts | 27 | 20 | 17 | 22 |
| Both states, starting coast only | 27 | 17 | 14 | 20 |

A camper at a paid campground may see only one free beach, yet still have a wind comparison with the current camp. That explains how 22 starts could have a comparison while only 17 searches had a choice between free beach forecasts. The [earlier weekend replay](local_picks.md) used a smaller historical roster. Its lack of northern comparisons applies to that roster.

## Does widening help?

Ten searches had at most one forecast point at 100 km. The atlas offered the smallest larger preset adding a point. Eight reached at least two points. The other two went from zero to one, on the opposite coast.

We compared each search's highest-ranked Daytime camp with the center for December 18–20, 2026. Each had up to 24 local hours from 9 AM to 5 PM. A gain means at least three more hours scoring 80 or higher. A loss means at least three fewer. Every row concerns the same weekend.

| IFS issue, UTC | Gained at 100 km | Lost at 100 km | Newly gained in a wider search | New gains on opposite coast |
|---|---:|---:|---:|---:|
| Dec 14, 12 | 8 of 27 | 2 of 27 | 2 of 10 | 2 |
| Dec 15, 00 | 7 of 27 | 2 of 27 | 2 of 10 | 2 |
| Dec 15, 12 | 6 of 27 | 1 of 27 | 2 of 10 | 2 |

Six centers met the gain threshold in all three issues at 100 km. The top card can change. The update sequence supplies no independent replication. The best average can still deliver fewer qualifying hours than the center, which can be outside the free beach filter.

**Both additional gains required crossing the peninsula.** We checked the coast of the actual leading camp after seeing the two gains. This extra diagnostic distinguishes the winner from the nearest added pin. Restricting the search to the starting coast yielded zero new gains at the next offered radius. This result applies to the specific expansion rule for sparse searches. Increasing every search to 150 km is a different comparison.

All gains are forecasts before travel and setup. The [road study](roads.md) shows why a direct distance cannot establish a usable route. The [relocation planner](operations.md#stable-relocation-plans) separately accounts for the trip. We have no measured camper outcomes here and made no change to move thresholds.

## Reproduce and inspect

The [design](nearby_design.md) records what was known before the hours comparison. We applied one reviewed roster to all three issues retrospectively. The last batches arrived on December 15 at 03:28:05, 16:47:34 and 18:45:19 UTC respectively. All three supported the same full local dates. The model points remained fixed. Location and access uncertainty remain even with stable model assignments.

With the original private snapshots, Python and Node, run `python -S research/nearby.py --verify` from the project root. The [Python check](nearby.py) verifies the design and input hashes, validates both batches per issue and checks 81 site windows. It converts the UTC wind and gust values from km/h to mph and reconstructs daytime scores using the December UTC offsets. It independently calculates distances, grid membership and winners for 972 searches against the [atlas replay](nearby.js). The [public CSV](summary/nearby.csv) contains only aggregate counts. To read it, select one radius and coast filter before adding rows across states.

- `empty`, `single` and `multi_point` divide all centers. `shared_only` counts single points with multiple pins. `multi_pin` includes these. `different_from_center` asks whether any matching lead uses a different point from the center. `requires_crossing` counts searches with multiple points that would lose that choice under a same-coast restriction.
- `expanded` counts searches offering a wider radius. `nearest_across` counts those whose nearest additional point is reached at a camp on the other coast. `expanded_single` counts expansions ending with one point.
- Suffixes 1, 2 and 3 follow the issue order above. `gain` and `loss` compare the first card with the center. Searches without a match contribute to neither count. `gain_all` counts starts with a gain in every issue. `wider_gain` counts gains among expanded searches, `new_gain` excludes any already meeting the threshold and `new_across` counts new gains with an opposite-coast winner.

Aggregates derived from modified [ECMWF IFS runs via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
