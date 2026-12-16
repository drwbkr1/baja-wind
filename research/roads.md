# Can the atlas estimate a drive from offline maps?

**Experimental coverage check · 15 December 2026 UTC.** Keep the atlas's drive time unknown. A straight line is useful for finding nearby candidates, but even two camps close to mapped roads may have no connection in a conservative road graph. No estimated driving time, road status or directions follow from this experiment.

You can [enter your own road distance](operations.md#check-the-road-distance) for the proposed drive. The atlas keeps this offline experiment separate from the decision. A [follow-up with actual wind picks](road_choices.md) tests whether the network covers both choices when several camps qualify. The [shortcut study](shortcuts.md) checks for possible detours.

## Local maps

After building the regional roads layer, use Python 3.12 with Pyosmium 4.4.0 and Shapely 2.1.2 in the same environment. The [builder](approach.py) reads the verified state extracts and the private roster offline. Supply the same directory used for the regional roads.

```text
python research/approach.py ROAD_SOURCE_DIRECTORY
python research/sites.py
```

The first command stores a private geometry report under `data/experiments/approaches-v1` and writes the optional `data/sites/atlas-approaches.json` cache. The second checks its digest, positions, state source hashes, dates and geometry with the standard library. Rebuild the cache after adding or moving pins or changing the road extracts. Missing or incompatible local data leave the regional map, scores and plans usable. The local maps work without an internet connection and are independent of the regional road visibility switch.

The [pin study](approaches.md) explains the geometric checks and limitations. The [viewer](local-map.js) shows mapped road surface tags, with a separate symbol for tracks. It never draws a route between pins. See [roads near a camp](operations.md#roads-near-a-camp) to inspect an approach. Keep the maps and input records private. Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via [OpenStreetMap France](https://download.openstreetmap.fr/).

Local maps now flag pins with only tracks or no road lines within 250 m. See the [distance calculation and coverage counts](beach_change.md). This display check uses the simplified lines at both zoom levels. It leaves the separate detour calculation unchanged.

## Detour cautions

The optional [builder](detour_layer.py) compares the original directed screen and an optimistic [shortcut graph](detour.py) on the same verified state files as the displayed roads. Use the [private Pyosmium environment](#reproduce-privately) with the current campsite roster after building the roads layer. Replace the directory argument with the folder containing the two PBF files and their receipts.

```text
python research/detour_layer.py ROAD_SOURCE_DIRECTORY
python research/sites.py
```

The first command works offline. It writes a fingerprinted private snapshot under `data/experiments/detours-v1` and the optional `data/sites/atlas-detours.json` cache. It compares ordered pairs within 300 km in the same extract. The second command checks the digest, endpoint identities, pair coverage, source dates and hashes against the displayed road layer and eligible camps. A missing, changed or incompatible layer leaves the ordinary distance field and search in place. Regenerate the optional layer after changing road sources, eligible camps or their positions. The atlas does not require Pyosmium to open or refresh.

Graphs, derived lengths, pair records and the combined file stay private. No directions, route geometry or travel times are inferred. The [operational notes](operations.md#check-the-road-distance) explain when a caution appears. Hiding the road lines on the map only changes the display.

**Check the crossing** identifies an opposite-coast wind pick where the shortcut check fits the cutoff and the stricter map has no distance. This uses the existing OSM pair record. The separate [2026 national network replay](rnc.md) changes no layer or saved decision.

## Displaying roads in the atlas

**Roads** adds simplified road lines to the offline map. Zoom in to reveal secondary and tertiary roads. Town labels provide context at different scales. A line can omit a turn restriction, ferry, washout or access problem. A missing line can mean that a road falls outside these display classes. The planner still requires a separate road distance and setup estimate when assessing a particular drive.

The optional builder reads the verified state extracts and shoreline archive already used by the [road study](#what-was-checked) and [exposure study](exposure.md). Use the road environment with osmium for the first command and the exposure environment with Shapely and pyshp for the second. Replace the two source directory arguments with the private folders holding the files and receipts.

```text
python research/atlas_map.py roads ROAD_SOURCE_DIRECTORY
python research/atlas_map.py shore SHORE_SOURCE_DIRECTORY
python research/sites.py
```

Each layer has its own digest in the private `data/sites` folder. Routine builds read these files with the standard library. A damaged or absent road layer leaves pins and search available. A missing shoreline falls back to the cached Natural Earth boundaries. The generated HTML needs no tile server. Current extracts date from December 13 in BC and December 7 in BCS, 2026. See **Menu** in the file for its own dates.

Roads and towns © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via OpenStreetMap France. The builder includes motorway, trunk, primary, secondary and tertiary ways, excluding area features and ways marked private or no access. The coastline uses simplified GSHHG 2.3.7 level one polygons by Wessel and Smith, LGPL v3. Map geometry is for display only. Keep these derived layers, source receipts and the combined atlas private.

## What was checked

We compared all 24 camping leads eligible for the planner before price, weather and shared forecast cell filters. A radius of 100 km gave 46 pairs, each tested in both directions. Sixteen of the pairs spanned different coasts or regions. All fell within a single state's extract. A pair spanning two extracts would remain in the count as unavailable.

| Diagnostic | Excluding tracks | Including tracks |
|---|---:|---:|
| Camps with a candidate node within 1 km | 21/24 | 22/24 |
| Directed comparisons missing at least one endpoint | 10/92 | 8/92 |
| Matched endpoints with no connection in the screened graph | 56/92 | 56/92 |
| Connected directions | 26/92 | 28/92 |
| Distinct pairs with at least one connection | 13/46 | 14/46 |
| Connected directions across regions | 6/32 | 6/32 |
| Connected directions with both endpoint gaps at most 250 m | 14/26 | 16/28 |
| Connected directions involving an area pin | 22/26 | 24/28 |
| Connected directions with some road surface information missing | 22/26 | 24/28 |

**Why did so many fail?** We reran a diagnostic with the exact same endpoints. Allowing only otherwise eligible nodes marked as fords restored connectivity in 36 of the 56 disconnected directions in both profiles. This sensitivity test retains a yes/no result only. It cannot tell whether a crossing is passable or whether a particular drive would use it. No current conditions were measured.

**Decision.** Keep the road experiment separate from the operational planner. The location of the actual access road, the condition of a crossing, route restrictions, detours and the time lost on the last stretch remain unresolved. Comparing a known or assumed setup time is more defensible for now. Revisit routing with field evidence, a turn-aware graph, validated road entrances and travel time observations. Never convert an unmatched road to a zero time penalty.

## Inputs and privacy

The network uses © OpenStreetMap contributors, [Open Database License 1.0](https://www.openstreetmap.org/copyright), from [OpenStreetMap France whole-state extracts](https://download.openstreetmap.fr/extracts/north-america/mexico/). Availability and the public [license terms](https://opendatacommons.org/licenses/odbl/1-0/) were checked for private research on 15 December 2026 UTC. The provider was reachable over HTTPS without an account. The graph, original files, campsite information and pair records remain private. This repository contains code and aggregate diagnostics. The download program has no access to the planner or roster through its inputs. It makes a single request per state file, plus small checks for state and integrity. It sends no coordinates, route endpoints or user decisions. No recurring downloads are scheduled.

| State | Replication time UTC | Retrieval UTC | SHA-256 of original PBF |
|---|---|---|---|
| BC | 2026-12-13 01:50:00 | 2026-12-15 00:55:50 | `791b084d43073b6755956b8ca4e2ab21602d9387f16229d2e4a1f3b6222371e8` |
| BCS | 2026-12-07 01:40:55 | 2026-12-15 00:55:55 | `f4d9ee63cea88895415df5d352e8d43ff5f51dfbe938aab248ba2cede40bff30` |

The download checks the provider's MD5 and state sequence, then records SHA-256 for later verification. The offline reader compares the PBF header to the state timestamp and sequence. These checks detect inconsistent snapshots and later changes. They cannot verify completeness on the ground. The two state snapshots differ in age. Keep them separate.

## Method and limitations

1. Use [Pyosmium](https://docs.osmcode.org/pyosmium/latest/user_manual/03-Working-with-Geometries/) to read ways, referenced nodes and restriction relations. The [road study](road_study.py) keeps a conservative subset of streets and roads. Reject tagged private or restricted access, conditional access, barriers such as gates, vehicle dimension limits, sand, severe surface problems and fords. Exclude entire via nodes or ways for recorded turn restrictions. This can remove legitimate through routes. The rule set is a screen and does not implement every traffic regulation. Two incomplete northern ways were skipped.
2. Build directed edges between consecutive node IDs. Resolve explicit one-way and reverse travel, with default one-way travel for roundabouts and motorways. Measure edge lengths with the same great-circle function as the station study. Geometric crossings without a shared node are disconnected.
3. For each profile, match a camp to the nearest eligible node with an outgoing segment within 1 km. Exclude motorway and ramp attachments. This arbitrary tolerance is for screening. The nearest node can be on the wrong side of a barrier. Gaps are measured separately and never treated as driveable segments. Changing profiles can change the matched node.
4. Use Dijkstra's algorithm to measure minimum mapped length. Preserve missing endpoints, different extracts, shared nodes and disconnected cases separately. Keep one-way travel and turn exclusions in the ford sensitivity test. The screen can overestimate a detour by excluding a real road, or underestimate it through an incorrect match. No speed model is fitted.
5. For this snapshot, independently checked all 92 direct-distance selections and reconstructed the 54 successful profile and direction combinations from 514 distinct source ways. The separate check used an alternate spherical distance formula and rebuilt the segment paths within the reported way sequences. It confirmed length accounting. It cannot establish access or the fastest route.

## Reproduce privately

The atlas, collector and unit tests still use only the Python standard library. Use an isolated environment for this optional experiment. From the project root in PowerShell, with Python 3.12 and a private roster in place, use a new folder name for each download.

```powershell
python -m venv data/roads/env
.\data\roads\env\Scripts\python.exe -m pip install --only-binary=:all: osmium==4.4.0
python research/road_sources.py my_snapshot
.\data\roads\env\Scripts\python.exe research/road_study.py data/roads/my_snapshot
```

Only the final command uses the roster. It works offline. A new download may represent a different map. To replay exactly, keep the original roster, the two PBF files and their two JSON receipts. Copy just the four input files to a fresh private folder and run the final command there with the original code and roster. Compare the roster and code hashes, counts, distances, statuses and matched node IDs. Keep the generated `road-study-v1.json` private.

## Checking beach pins

A source can describe camping on land while giving coordinates for a surf break offshore. With the same two verified state files and the optional environment above, screen a private roster offline.

```powershell
.\data\roads\env\Scripts\python.exe research/shore_check.py data/roads/my_snapshot
```

The default prints a roster digest and state totals. Use `--roster` with a frozen CSV to repeat a review. Add `--details` only for a private listing of IDs, review status, pin type and approximate distances in metres. The check leaves the roster and planner unchanged.

[OpenStreetMap coastline ways](https://wiki.openstreetmap.org/wiki/Tag:natural%3Dcoastline) run with land on the left. The [script](shore_check.py) projects nearby segments onto a local plane at the pin latitude and finds the closest point along each segment. It skips broken connections. Within 50 m, the side is too sensitive to the line and pin placement for this screen. Farther away, a closest endpoint or disagreement between equally near segments also needs review. The search stops at 2 km. The distances are screening choices, with no physical or legal significance. The nearest mapped coastline may be a lagoon or a different beach.

The first December 15 review covered 42 beach leads including holds. Of those, 22 projected to the land side outside the buffer, 15 fell within 50 m and five projected to a vertex farther away. The stage 30 review identified beach camping in one more area. The reference point added a sixth vertex case. A separate spherical calculation agreed within one metre for all 43 distances. Agreement between calculations says nothing about the accuracy of the mapped line or the pin. Never infer parking access, tides, safe setbacks or an overnight right from these results.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via [OpenStreetMap France](https://download.openstreetmap.fr/). Keep the local extracts and pin details private.
