# Can the atlas estimate a drive from offline maps?

**Experimental coverage check · 15 December 2026 UTC.** Keep the atlas's drive time unknown. A straight line is useful for finding nearby candidates, but even two camps close to mapped roads may have no connection in a conservative road graph. No estimated driving time, road status or directions follow from this experiment.

You can [enter your own road distance](operations.md#check-the-road-distance) for the proposed drive. The atlas keeps this offline experiment separate from the decision.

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
