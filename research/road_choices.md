# Can offline road maps compare the camps the wind favors?

**Exploratory replay · December 15, 2026 UTC.** In four Monday comparisons with more than one wind-qualified camp, the screened road network never connected the starting camp to both the leader and an alternative. The same happened in 15 other comparisons from Tuesday through Thursday. **We cannot tell which drive would have been better from these maps.** [Compare another drive](operations.md#compare-another-drive) therefore keeps estimates separate for each camp and asks the camper to supply them.

## From wind picks to mapped drives

We replayed the [drive study](drive_study.md) using the same 23 starting camps, 100 km straight-line radius, free alternatives on either coast, either direction and the next three full local dates. Each start can yield several destinations. Each destination counts once per start, even if it shares a forecast point with another. We joined those choices to the [offline road screen](roads.md) in the direction of travel.

| What we could compare | Eight Mondays | Tuesday–Thursday |
|---|---:|---:|
| Starting camps × issues | 184 | 552 |
| Starts favoring a move | 17 | 39 |
| Starts with multiple wind choices | 4 | 15 |
| All wind-qualified drives, including alternatives | 22 | 62 |
| Missing a road endpoint | 3 | 6 |
| Both endpoints found but disconnected | 15 | 47 |
| Connected in the screened graph | 4 | 9 |
| First pick and at least one alternative connected | 0 | 0 |

These are counts from the screen excluding tracks. Every connected drive was a first pick. Including tracks added one connected first pick in the Tuesday–Thursday group. The number of comparisons between two connected drives remained zero. We could never test whether a shorter drive preserved the gain or whether an alternative could rescue a failed first pick. Zero successes in these columns have **zero eligible comparisons**.

### Repeated trips

After seeing this sparse coverage, we checked [distinct directed camp pairs](summary/road_support.csv) across all eight weeks. The 22 Monday choices represented just 11 pairs. The four mapped choices came from two pairs. Across all opening days, 84 choices came from 15 distinct pairs. Two were connected without tracks and one of those accounted for nine of the 13 mapped choices. Including tracks raised coverage to three pairs.

All connected choices involved an approximate area pin and some segments without surface information, even though both endpoint gaps were within 250 m. Of the ten distinct disconnected pairs without tracks, seven connected in a separate diagnostic that relaxed the exclusion of nodes marked as fords. We used none of those connections to calculate distance. A connection on a map does not establish a usable road, and the screen can also exclude a legitimate road.

## How sensitive was the decision to distance?

We kept the same drives in each column. Each had to pass every wind and travel test, including a gain of three comfortable hours after setup. Each count below assumes noon setup. Repeating at 3 PM gave the same counts.

| Mapped choices only | Direct rounded up | Direct rounded up + 50 km | Screened network length |
|---|---:|---:|---:|
| Monday, roads | 4 of 4 | 1 of 4 | 0 of 4 |
| Monday, including tracks | 4 of 4 | 1 of 4 | 0 of 4 |
| Tuesday–Thursday, roads | 9 of 9 | 7 of 9 | 4 of 9 |
| Tuesday–Thursday, including tracks | 10 of 10 | 8 of 10 | 5 of 10 |

For the network scenario we rounded up the larger of the measured graph length and the straight-line distance. Endpoint gaps were never added as roads. All four Monday choices missed the Daytime gain required at the network length. We left the other 18 choices unknown. A conservative graph can produce long detours. The experiment cannot establish that any actual move would have failed. It gives no estimate of travel time or the probability of a successful trip.

Before using map distances for advice, verify entrances for both options from the same starting camp, obtain independent travel distances and setup times, and check how missing roads and turn restrictions affect coverage. Simultaneous wind observations would still be needed to measure the outdoor time gained.

## Reproduction

The [design](road_choices_design.md) fixes the comparison before joining the wind choices to their road outcomes. Overall graph coverage and earlier travel results were already known. The distinct-pair check is a follow-up. These December road snapshots test the autumn forecast scenarios against one fixed map per state. They do not reconstruct historical road conditions. No winter outcomes or personal travel records entered the replay.

The [Python driver](road_choices.py) checks the original road report digest, both source receipts and map files, roster identity and all 80 directed pairs within the reviewed radius. It uses the [drive study archive](drive_study.md#scope-and-reproduction) and recalculates the local dates, hourly scores, qualifying camps, wind order and travel results. The [JavaScript replay](road_choices.js) checks the preview against the planner for each distinct distance and setup case. All 736 openings, 84 candidate ranges and 102 travel tests agreed. Rebuilding the original two graphs also reproduced all 92 directed comparisons before the roster review.

From the repository root with Python 3.12 and Node.js, the first command checks the public counts and synthetic examples offline. The other commands need the original private road and forecast snapshots. The final command additionally requires the [Pyosmium environment](roads.md).

```sh
python -S -m unittest discover -s research -p test_road_choices.py
python research/road_choices.py --save
python research/road_choices.py --verify
python research/road_choices.py --rebuild --verify
```

- The [weekly CSV](summary/road_choices.csv) groups by Monday issue week, opening days, graph profile and local setup hour. Choose one setting before totaling. `origins`, `move`, `multiple`, `lead_mapped`, `comparable` and `all_mapped` count openings. The latter two require multiple choices, with the first and at least one other connected or all connected respectively.
- `candidates` counts drives. `unmatched`, `disconnected` and `mapped` partition them. `ford_sensitive` is a subset of disconnected drives. `area`, `surface_missing` and `close_endpoints` describe mapped drives. `cell_pairs` deduplicates directed forecast points within each weekly row only.
- `direct_pass`, `plus50_pass`, `graph_pass` and `distance_short` refer to the mapped drives. The last counts failures of the Daytime distance test under the network scenario. `both_pass`, `other_only` and `shorter_equal_hours` count comparable openings in that scenario, once each. The last requires both to pass and the shorter alternative to retain at least as many comfortable hours.
- The follow-up table groups by opening days and graph profile. `distinct` counts directed camp pairs. `mapped_uses` includes repeats and `most_used` counts occurrences of the most frequent connected pair. `precise_mapped` requires two site pins. [Python exercise 40](learning.md#40-how-many-drives-can-we-compare) checks the denominators.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via [OpenStreetMap France](https://download.openstreetmap.fr/). Forecast summaries derived from modified [ECMWF IFS runs via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
