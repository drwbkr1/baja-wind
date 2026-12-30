# Does the choice of shoreline change the advice?

**December 30, 2026 UTC · Retrospective sensitivity check.** A wind map and a road map can put the same pin on opposite sides of the coast. That happened at eight of 62 atlas pins. Changing shorelines changed some upwind labels, but the two station models made **the same move or stay call on all 40 noon starts**. The atlas shows the difference without adjusting wind scores or moving pins.

[Try the comparison](operations.md#compare-the-upwind-shoreline) · [Python exercise](learning.md#71-how-often-do-the-maps-disagree) · [Analysis plan](shore_pair_design.md)

## A pin in water can have several explanations

The [Upwind view](upwind.md) uses GSHHG. The [local roads view](approaches.md) uses OpenStreetMap. Of the nine pins in water on GSHHG, four were more than 50 m inland on OpenStreetMap. Five were within the existing 50 m review band, including the one both maps placed in water. The band is a screening choice. It says nothing about where to park.

| [Coordinates held fixed](summary/shore_pair_sides.csv) | Land on both | Water on both | Water only on GSHHG | Water only on OpenStreetMap |
|---|---:|---:|---:|---:|
| 62 pins, including approximate areas and holds | 53 | 1 | 8 | 0 |
| 51 distinct returned forecast points | 50 | 1 | 0 | 0 |

A returned coordinate can land on the water side of both outlines even when the provider is asked to select a land cell. The cell's surface classification cannot be recovered from these shorelines. Neither map verifies the location of a van entrance. Dates, scale, coastal change, coordinate accuracy and how the shoreline is defined could all contribute. The two maps may share source information.

## When does the difference matter?

We used the same 62 pins and the 12 UTC December 29 forecast from the [frozen archive](repeat.md). At each pin and its returned point, sample three rays every 250 m in each of 16 directions. A strong contrast requires at least 75% ocean samples at one point and at most 25% at the other. A few samples can move a comparison across a cutoff.

| [Range](summary/shore_pair_sectors.csv) | Same strong contrast | Neither | GSHHG only | OpenStreetMap only | Pins affected | Mean absolute difference in pin water share |
|---|---:|---:|---:|---:|---:|---:|
| 10 km | 107 | 865 | 7 | 13 | 16 | 2.44 percentage points |
| 5 km | 210 | 746 | 13 | 23 | 25 | 3.70 percentage points |
| 1 km | 235 | 664 | 18 | 75 | 42 | 9.14 percentage points |

At 10 km the label changed in 20 of 992 pin and direction combinations. Among the 127 combinations that **either** map flagged, 20 disagreed (15.7%). No strong contrast reversed direction at any range. A change was more common over the first kilometre, where each point has only 12 samples. We counted every direction equally, including ones the wind may rarely come from. The rows reuse the same places and shorter ranges share samples with longer ones.

## Did that translate into better wind predictions?

We repeated the [autumn model](upwind_design.md) at the six public SIVEA stations. We changed only the map used for the difference in upwind ocean fraction between the station and the IFS point. Both fits used the same opposite-region October donors and fixed penalty. We generated both sets of predictions before joining the same five previously studied weeks. This checks sensitivity on known data. It cannot establish performance at a new site or in winter.

| Model | [Brier score](summary/shore_pair_skill.csv) ↓ | [Moves called at noon](summary/shore_pair_travel.csv) | Clear gains found | Shortfalls | Unresolved calls |
|---|---:|---:|---:|---:|---:|
| Raw IFS threshold | 0.2483 | 14 | 5 | 8 | 1 |
| Speed only | 0.1759 | 2 | 1 | 1 | 0 |
| Direction | 0.1849 | 5 | 2 | 3 | 0 |
| Direction plus GSHHG difference | 0.2054 | 5 | 2 | 3 | 0 |
| Direction plus OpenStreetMap difference | 0.2045 | 5 | 2 | 3 | 0 |

Error fell slightly with OpenStreetMap in both regions. Dropping Cabo Pulmo from training reversed the small pooled difference (0.2092 to 0.2097). Both shoreline models had higher error overall than direction or speed alone. The target was a reading at or below 9 mph, scored on 7,080 scheduled readings in 1,180 complete hours. Readings from the same site and weather episode are dependent.

The models using a shoreline picked the same five moves. Two definitely gained five equivalent hours after noon setup and three fell short. Both missed ten clear opportunities. We compared individual starts, including trips in both directions, and found zero changes between shoreline sources at 9 AM and 3 PM setup too. The result also held with Cabo Pulmo omitted as a donor. The travel screen isolates the hours condition. It omits driving effort, gusts and other planner rules.

## Geometry checks and limits

- The [geometry builder](shore_pair.py) verifies the original [GSHHG 2.3.7](exposure.md#reproduce-the-experiment) archive by Wessel and Smith, LGPL v3 or later, and the December 7 state extracts from [OpenStreetMap France](https://download.openstreetmap.fr/), © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. All work used local snapshots. No queries sent individual positions to a map service.
- We combined duplicate directed edges, kept land to the left and rejected broken or ambiguous polygons. Each window extends 12 km east, west, north and south of a point. For empty windows only, the search expands to 24, 48 and 90 km. A far inland point needed the extended search. Analysis used original coordinates. The optional dashed line is clipped and rounded for display.
- The [study](shore_pair_study.py) checked nearest segment direction where available and independently counted crossings through the rendered local water fill at 57 pins with a usable fill and more than 2 m clearance. At the stations and their forecast points, direct intersections with the original segments reproduced 22,647 of 23,040 sample classifications in complete three-sample groups. The remaining groups had at least one sample without a usable intersection. The comparison checks implementation, not ground truth.
- A [wider geometry check](summary/shore_pair_coverage.csv) starting at 16 km reproduced all 113 atlas profiles. One forecast point near Playas de Rosarito lacked a closed shoreline in the wider window. A line ended within the wider extract beyond the 10 km sampling range. All 1,920 samples at this point in the original window also checked out against directed segments. The other 11 station and model profiles matched. We withheld the wider model comparison and retained the gap. The original 12 km run is the sole paired model result.

## Reproduce

Use the private [local road extracts](roads.md#what-was-checked), [geography environment](exposure.md#reproduce-the-experiment), verified local maps and the same archived inputs as [Upwind](upwind.md). The study checks the original aggregate results and preserves the paired model fits, input digests and individual cases privately. The additional wide check exercises map coverage only when any station pair is missing. Run both from the project root with the two Python 3.12 environments in one PowerShell session.

```powershell
$python = "data/experiments/exposure-v1/env/Scripts/python.exe"
$env:PYTHONPATH = (Resolve-Path "data/roads/env/Lib/site-packages").Path
& $python research/shore_pair_study.py data/roads/dec15 --verify --save
& $python research/shore_pair_study.py data/roads/dec15 --wide --verify --save
& $python -m unittest discover -s research -p test_shore_pair.py
```
