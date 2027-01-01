# Which entrance needs checking?

**Stage 145 · January 1, 2027 UTC · Exploratory map comparison**

The two-day replay had 48 possible moves from 640 starts. The national road comparison was incomplete for 21 of them. **Four approximate pins accounted for every gap.** One pin was involved in 13 of the 21 searches. Verifying that entrance first would address the most repeated uncertainty. Some drives also have an uncertain entrance at the other end.

In the [atlas](operations.md#which-entrance-needs-checking), open the start or destination map from the road warning. Check the location of the van, the approach and permission to stay. The local map and national road tests use different sources. A match within a circle cannot establish usable access.

## Where the narrower search failed

| Stay | Possible moves | Incomplete | Start only | Destination only | Both ends | Different routes |
|---|---:|---:|---:|---:|---:|---:|
| 2 days | 48 | 21 | 1 | 11 | 9 | 8 |
| 5 days | 33 | 1 | 0 | 0 | 1 | 1 |
| 7 days | 37 | 5 | 0 | 1 | 4 | 2 |

The 21 two-day cases come from 12 issues, seven starting camps and five destinations. They contain **30 missing endpoint matches** because nine drives lacked both. The same pin can be a start in one comparison and a destination in another. The frequencies describe the roster and forecasts we replayed. They do not measure how often a traveler will visit any camp.

Across all 32 eligible pins, 27 had an eligible motor road point within 1 km. Four more matched only at 3 km. One had no match within 3 km. All five outside the narrow search marked areas. Checking the nearest point anywhere on the road segments left every pin in the same distance band. Sparse road points alone did not explain a missed match in this sample. More detailed maps, different filters or a verified entrance could change the result.

## How often did the wider estimates fit?

Hold the original destination, forecast and dates fixed. Allow a 3 km search around each pin. Compare the two estimated distances with the Daytime limit, first without an arrival time and then assuming setup at noon.

| Stay | Incomplete at 1 km | Both fit | One fits | Both over | Still missing | Both fit with noon setup | One fits with noon setup |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 days | 21 | 16 | 3 | 1 | 1 | 14 | 2 |
| 5 days | 1 | 1 | 0 | 0 | 0 | 1 | 0 |
| 7 days | 5 | 5 | 0 | 0 | 0 | 4 | 0 |

For the two-day stay, switching to noon setup removed two of the 16 cases with both distances within the limit. It also removed one of the three cases with only one fit. The unmatched drive remains unknown. Noon is a sensitivity check. Longer distances do not imply a specific arrival time. Both map estimates use the same underlying roads, with different assumptions about unpaved sections.

## How to check the evidence

[Design](road_ends_design.md) · [Counts by stay](summary/road_ends.csv) · [Two-day counts by issue](summary/road_ends_issues.csv) · [Road points and segments](summary/road_ends_pins.csv) · [Python exercise](learning.md#145-how-many-entrances-need-checking)

The [previous replay](card_roads.md) had already identified the high number of incomplete two-day proposals. We chose that duration for this follow-up. We used the 20 received issues across 29 scheduled starts from December 17–31, 2026. Each stay began the day after the forecast arrived, with free alternatives within 100 km direct, either direction, both coasts and default comfort settings. Missing issues have blank counts. All three stay lengths reuse the same starts and weather. Do not add across durations or interpret them as independent trials.

**Road source.** Fuente: INEGI, Red Nacional de Caminos 2026. We used the [existing source, motor filters and validation](rnc.md#sources-and-checks). [One calculation](road_ends.py) queries the spatial index, measures vertex distances on a sphere and projects local segments onto a plane. A second scan uses the source envelopes, separate SQL eligibility filters, three-dimensional unit vectors and nearest points on spherical arcs. Both must agree on the distance bands. Within 3 km they must agree to within 1 mm at vertices and 5 m for segments. These are computational checks of the same geometry. Motor endpoint flags matched the original 368 directed pairs at both radii. The app uses only the bands. It does not infer an entrance or move the pin.

**Decision check.** [Python](road_end_study.py) reconstructs the [original card comparison](card_roads.py) and checks all earlier totals. [JavaScript](check_road_ends.js) repeats the planner's actual distance and setup entries. Both use the whole-km road totals including approaches and exclude first-day comfortable hours before noon. The field `noon` uses direct distance only. `noon_both` and `noon_one` require both map distances to be available. `unmatched` records a missing 3 km road point. `incomplete` covers other missing comparisons. Neither is a measured excess. A single pin can count once per search toward `max_cases`, even when both endpoints need checking. `tied_max` counts pins attaining that maximum.

The first two commands use synthetic examples and public tables. The last three require the pinned private inputs. The browser check also uses Playwright Core, Chromium and a built atlas. Verification does not download new data or open held study outcomes.

```sh
python -S -m unittest discover -s research -p test_road_ends.py
node --test research/test_pick_fit.js
python -S research/road_ends.py --verify
python -S research/road_end_study.py --verify
node research/check_road_ends.js
```
