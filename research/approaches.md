# How close is a campsite pin to a mapped road?

**The local map revealed a road within 250 m of six more planning pins.** The regional map classes cover 11 of 27 pins at this distance. The [local map](operations.md#roads-near-a-camp) covers 17. Among 14 free beach leads, six had a road within 250 m, three had only a track that close and five had neither. A missing line can reflect how the map was made. A visible line gives no assurance that a van can use it.

A repeated [detour disagreement](shortcuts.md) motivated this check. An operator's directions and a caravan itinerary described a nearby campground and town. Neither established the vehicle entrance or distance to the separate informal area. The atlas leaves that driving distance blank. Published site records, directions, exact positions and the local maps stay in the private workspace.

## Would a different pin change what we ask for?

The atlas rounds the coordinates of approved pins to two decimal places before requesting a forecast. We tested what would happen if we moved each pin to the nearest mapped road segment within one kilometre. This is a deliberately simple sensitivity check. It does not identify a better location.

| Planning pins | Pins | Regional road within 250 m | Local road within 250 m | Local road within 1 km | Rounded request changed |
|---|---:|---:|---:|---:|---:|
| Site | 10 | 5 | 9 | 10 | 0 of 10 |
| Approximate area | 17 | 6 | 8 | 13 | 2 of 13 |
| All | 27 | 11 | 17 | 23 | 2 of 23 |

Both changes involved free beach area pins. No rounded request changed among the 17 matches within 250 m. Four pins lacked a comparison within 1 km. The two alternative request locations were absent from the roster. The experiment made no weather requests. Two different requests can return the same forecast point, and moving within one request area can still change the wind experienced at the van. See the [forecast point study](grid_choice.md).

## What does that mean for wind picks?

We joined these results to the same eight autumn weeks, 23 starting locations and free alternatives within 100 km used in the [drive replay](shortcuts.md). We checked the original pin positions before joining. Each wind choice counts one destination, including alternatives. An ordered pair counts only once per duration even when the same drive qualified repeatedly. Both ends need a road segment within 1 km before we can compare the requested coordinates.

| Full local dates | Unit | Total | Both within 250 m | Both within 1 km | Either request changed among complete pairs |
|---|---|---:|---:|---:|---:|
| 3 | Choices | 84 | 26 | 75 | 23 of 75 |
| 3 | Distinct trips | 15 | 5 | 12 | 3 of 12 |
| 5 | Choices | 37 | 9 | 31 | 14 of 31 |
| 5 | Distinct trips | 11 | 4 | 10 | 3 of 10 |

For five days, 14 changes came from just three distinct trips. This result mostly tells us where to verify the geography first. It cannot establish that a different forecast would have been returned or that a different camp would have won. No pin, ranking, forecast request or move decision was changed in this experiment.

## How the maps were checked

The [design](approach_design.md) was fixed after reviewing three locations and before measuring the full roster. It uses the [two December state snapshots](roads.md#inputs-and-privacy) to inspect current geography against historical forecast choices. These maps do not reconstruct autumn road conditions. No winter outcomes or personal travel data were used.

- For the regional screen use motorway, trunk, primary, secondary and tertiary road ways with the [overview exclusions](atlas_map.py). Measure their original lines before simplification and regardless of zoom.
- For the [local maps](approach.py) use the [road study's way filters](road_study.py). These omit some access restrictions, gates, fords, poor surfaces and service roads where tagged on the way. The display can include one-way roads, ramps, motorways and tracks. The distance check excludes ramps, motorways and tracks. Neither the check nor the display validates restrictions on individual nodes, direction of travel, vehicle dimensions, continuity or current conditions.
- For each segment in the original geometry, project both ends onto a local plane centered on the pin. One degree north spans the spherical radius of 6,371 km times π/180. The east scale also includes the cosine of the pin latitude. Project onto the segment, clamping the fraction to its endpoints. Resolve equal distances by way ID and segment order. Apply the atlas request rounding only after transforming the closest point back to latitude and longitude.
- The display crops to a 4 km square, simplifies each line within 1.5 m and rounds to whole metres. The visible rectangle can be narrower vertically. Water shading uses directed coastline segments, with land on the left. Broken or inconsistent coastlines suppress the fill. Display rounding never enters the request check.
- A second geometry calculation with GEOS agreed on all 57 locations for regional road, local road and track distances or missingness. A separate crossing check agreed with the water fill at 173,007 sampled points away from the mapped boundary. These checks evaluate implementation, not the ground truth of an entrance or shoreline.

## Reproduce

The [pin counts](summary/approach_pins.csv) partition each group into road, track only and neither at 250 m. The free beaches are a subset. The [pair counts](summary/approach_pairs.csv) include separate Monday and Tuesday through Thursday rows plus their combined totals. Use one group and one unit at a time. Repeated choices and overlapping windows are dependent. [Python exercise 44](learning.md#44-how-many-trips-depend-on-the-same-pins) checks the denominators.

Public tests use synthetic cases and summary tables. The private [study script](approach_study.py) checks the original road files and requires the frozen geometry snapshot `replay-4a66d9b17b5e4f19c983.json` under `data/experiments/approaches-v1`, the trip replay `replay-1302615f8d9bb118bb36.json` and the original shortcut snapshot under `data/experiments/detours-v1`. For a full rebuild use the [local map environment](roads.md#local-maps) and the original [drive inputs](shortcuts.md#evidence-and-reproduction) with Node.js. The program checks the input digests, original positions, matched requests and aggregate tables. The rebuild also regenerates the maps and checks each original wind choice.

```sh
python -S -m unittest discover -s research -p test_approach.py
python -S research/approach_study.py --verify
python -S research/approach_study.py --save
python research/approach_study.py --rebuild --verify
```

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via [OpenStreetMap France](https://download.openstreetmap.fr/). Forecast comparisons derived from modified [ECMWF IFS runs via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
