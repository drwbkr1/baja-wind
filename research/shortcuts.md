# How often could a detour erase the wind advantage?

**For five-day stays, 27 of 736 comparisons favored moving on wind alone. In five of those 27, even an optimistic map test put the leading choice beyond its distance cutoff.** A sixth had conflicting map results. These are reasons to check a drive before committing. There were no measured drives in this study.

The [offline atlas](operations.md#check-the-road-distance) flags these two situations. It never supplies a driving distance, changes a destination or infers access from the map.

## What counts as a long drive?

Suppose the forecast gives a 20-point improvement in Daytime comfort. With no backtracking the [current rule](operations.md#stable-relocation-plans) allows 100 km. A drive of 101 km loses the required margin. Every pair of camps and set of dates has its own cutoff. The study checks the distance part of the decision before setup time.

We replayed the [original three-day comparison](road_choices.md) across eight autumn weeks in 2026. We then checked **five days**, the default on the home screen. Each opening is one of 23 starting camps on the morning of an issue. We used free alternatives within 100 km direct, either direction, both coasts, the default scores and no travel delay. Monday openings are the original weekly sample. Tuesday through Thursday are overlapping follow-ups.

| Stay and opening day | Starts | Wind favors a move | First pick over even with shortcuts | First pick with conflicting tests | All wind choices | Choices over even with shortcuts |
|---|---:|---:|---:|---:|---:|---:|
| 3 days, Monday | 184 | 17 | 2 | 3 | 22 | 4 |
| 3 days, Tue–Thu | 552 | 39 | 2 | 5 | 62 | 5 |
| 5 days, Monday | 184 | 8 | 0 | 1 | 10 | 0 |
| 5 days, Tue–Thu | 552 | 19 | 5 | 0 | 27 | 8 |

**Counting drives versus counting decisions matters.** One start can yield several alternatives. For five days, the eight flagged choices represented five distinct directed trips, with four occurrences of one trip. Every flagged first pick also had all its qualifying alternatives over the cutoff, if any. None of the five flagged first picks came from the Monday sample. The study does not establish a general rate for the peninsula.

**How often did the preferred stay length matter?** Of the same 736 openings, 34 favored moving only over three days, five only over five, and 22 over both. Twenty-one of those 22 had the same leading destination. Extending the stay added a detour warning twice and cleared it once among those 21. The other 675 openings favored no move in either comparison. This includes openings without comparable camps. The windows use the same issue. A weather update could have a different effect.

## Two different questions for the map

- **Screened roads.** Use the earlier [directed graph without tracks](roads.md#method-and-limitations) and its original nearest-node matches. It excludes some legitimate roads. Of 84 three-day wind choices only 13 had screened lengths. Of 37 five-day choices only four did. Missing connections give no distance.
- **Optimistic shortcuts.** Could the trip still be too long if we gave it every advantage on this network? Let every complete way tagged `highway` connect consecutive node IDs in both directions. Disregard turn and access restrictions, surface, road class and crossing conditions. Allow free endpoint segments near either pin. These assumptions deliberately allow impossible journeys. No path or travel instructions are produced.

For each end we use a 3 km radius. A segment qualifies when the sum of distances from the pin to its endpoints is at most its own length plus twice that radius. If any point along the segment is within the circle, the triangle inequality guarantees it passes. The test can also admit other segments. Both endpoints are free, so the test can skip a long segment. Multi-source Dijkstra gives the minimum distance between the two sets, including zero for overlapping sets. Unknown stays unknown if either set is empty or they do not connect. Compile each state separately. We round both test lengths down to whole kilometres and flag only a strict excess over the score cutoff.

The generous graph supplied a comparison for every wind choice in this sample. Reducing the radius at each end from 3 km to 1 km raised the over-cutoff count from nine to 13 of 84 for three days and from eight to nine of 37 for five days. Only the 3 km version drives the caution. On three-day choices where both graphs had a length, eight disagreed about the cutoff. Seven of those eight involved one trip. On five-day choices the graphs disagreed once. A disagreement means the screened length exceeds the cutoff while the optimistic one fits. A missing screened connection cannot produce this label.

A shortcut that passes provides no evidence of a usable road. Even an excess applies only to this network and these pin assumptions. Missing geometry, state boundaries and errors in the actual entrance locations can invalidate the warning. We still need verified entrance pairs, access checks, independent driving distances and setup times, and observations of the wind at both ends to test whether the cautions improve real decisions.

## Evidence and reproduction

The [fixed three-day design](detour_design.md) followed earlier road studies. The [five-day follow-up](detour_five.md) was specified after seeing the three-day counts. Both reuse the same October and November issues, with availability simulated ten hours after initialization. The [December extracts and receipts](roads.md#inputs-and-privacy) are later than those forecasts. Two northern highway ways lacked complete node references. We used 138,480 complete ways in BC and 38,018 in BCS. A separate calculation reread both PBF files, checked endpoint sets and recomputed the lengths in reverse for 112 same-state pairs at both radii. It agreed within one millimetre where connected. This tests numerical reproducibility only.

The [Python replay](detour_study.py) checks every opening, ordered list of qualifying drives, date and cutoff against the [JavaScript planner](planner.js). It checks the frozen wind inputs, both maps, geographic matches and earlier aggregate tables. Neither the prospective winter outcomes nor personal travel history entered the replay.

- [Weekly rows](summary/map_shortcuts.csv) separate stay length, week and opening group. `choices` includes alternatives. For each of `screen`, `wide` (3 km) and `tight` (1 km), the missing, over and within counts partition those choices. `common` counts choices with screened and wide lengths. `split` counts their disagreements. `lead_over`, `every_over` and `lead_split` count openings with a wind pick.
- [Distinct trips](summary/map_shortcut_support.csv) deduplicate by ordered pair within each row. The over and split columns count pairs with any such result. The last two fields give the most repeats of an over-cutoff pair and the number of affected weeks for the wide test. Do not add the combined row to the component rows.
- [Paired openings](summary/map_shortcut_pairs.csv) compare the two durations. `unknown`, `new_over` and `cleared` count outcomes among openings with the same leader.

From the repository root the first command uses public fixtures only. The others require the [private road and forecast archives](road_choices.md#reproduction) and the frozen shortcut snapshot `replay-415d1df1cdcd826a2afb.json` in `data/experiments/detours-v1`. The final command also needs Pyosmium. See [building the optional layer](roads.md#detour-cautions) and [Python exercise 43](learning.md#43-would-a-longer-stay-change-the-drive).

```sh
python -S -m unittest discover -s research -p test_detour.py
python -S research/detour_study.py --verify
python -S research/detour_study.py --save
python research/detour_study.py --rebuild --verify
```

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via [OpenStreetMap France](https://download.openstreetmap.fr/). Forecast summaries derived from modified [ECMWF IFS runs via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
