# How much extra driving would change the decision?

**For the first five days, only one of four starting camps had a recommendation to move. It still passed after adding 25 km.** With either direction allowed, we tried 21 date ranges of two to seven days from each start. Those 84 searches produced 21 recommendations to move across five drives. Adding 25 km changed two of those recommendations to stays.

[Try the counts in Python](learning.md#63-how-many-drives-would-a-detour-change) · [Grouped results](summary/road_margin.csv) · [Check a drive in the atlas](operations.md#check-the-road-distance)

## Which moves survived?

We replayed the [beach comparison](gulf.md) from the four original northern Gulf starts, with the two new paid destinations available. We used the December 15, 2026 12 UTC IFS forecast, December 16–22 local dates, the default comfort settings, all beach fees and a 100 km straight-line search. The table uses the national road network with unpaved highways and rural links allowed only on the approaches, endpoints within 1 km and distances rounded up.

| Direction preference | Wind picks | Distinct drives | Pass at mapped km | +5 km | +10 km | +25 km | Drives losing at least one pick at +25 km |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Either way | 21 | 5 | 21 | 21 | 21 | 19 | 2 |
| Northbound | 17 | 3 | 17 | 17 | 17 | 16 | 1 |
| Southbound | 20 | 5 | 20 | 20 | 19 | 18 | 1 |

Each column adds the indicated distance once to the one-way journey. The planner keeps the original destination, dates and backtracking penalty. A move needs a gain of at least 15 Daytime points plus 0.05 per kilometre and five more points for backtracking. We also applied the usual comfort and setup rules. Here, setting up at noon or 3 PM local time gave the same counts. No move landed exactly on its distance cutoff in the primary comparison before adding kilometres.

The two new paid destinations accounted for four changes from staying to moving with either direction allowed. Three of the four still passed with 25 extra km. With a southbound preference, the new beaches accounted for five changes and three still passed. Both losses came from one drive on different dates. No new moves came from those beaches with the northbound preference.

These are overlapping searches on one forecast. The three preferences together used six distinct directed drives. Adding the rows would repeatedly count the same weather and many of the same journeys. This exercise measures sensitivity to a travel assumption. It provides no estimate of forecast accuracy, road safety or the frequency of detours.

## Why the distance source matters

With either direction allowed, using straight-line distance plus 25 km kept all 21 moves. The directed OpenStreetMap check plus 25 km kept 19, as did the primary national network calculation. With a southbound preference, the OpenStreetMap check lost a move at +5 km. The national network first lost one at +10 km.

The [network rules](rnc.md#how-the-comparison-works) allow free travel from the pin to a qualifying road vertex within an endpoint radius. A larger radius can omit part of the drive. In the either-way comparison with 25 extra km, moving from 1 to 3 km raised the count from 19 to 21. At 1.25 km, rounding up kept 19 and rounding down kept 20. At 1 km those rounding choices agreed.

Removing the unpaved approach exception left four of the 21 picks without a qualifying endpoint at 1 km, including all four newly enabled picks. Of the 17 with a distance, all passed initially and 16 passed with 25 km added. A missing endpoint leaves the distance unknown. Changing a rule on the map cannot establish that a van can reach a camp.

**Practical use.** Verify the one-way distance between the actual entrances and the likely time you will be set up. The planner shows how much farther you could drive before losing the Daytime gain. Dated road reports provide leads to check locally. The atlas never fills in your distance from this experiment.

## Reproduction and limits

The [comparison plan](road_margin_design.md) records what was already known before measuring the new national network distances. This is exploratory. We used no held-out winter observations. Source credit for the network is Fuente: INEGI, Red Nacional de Caminos 2026. The older map check uses [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [OpenStreetMap France](https://download.openstreetmap.fr/extracts/north-america/mexico/).

From the repository root with the matching private snapshots and road archive, run `python research/road_margin.py --validate --verify`. The [Python replay](road_margin.py) verifies the earlier counts and input digests, searches whole kilometres for the first failure and checks all 54 national road scenarios in reverse. The [planner replay](road_margin.js) checks 2,424 combinations of dates, preferences, distances and setup times, including each cutoff and the next kilometre. The atlas and input files stay private.

The public [CSV](summary/road_margin.csv) has one row per map assumption, direction and sample. Use `all_windows` for the table above. Both `first_five` and `added` are subsets. `calls` counts wind picks and `drives` counts ordered endpoint pairs. `endpoint`, `disconnected` and `missing` separate unavailable distances from `over`. `at_limit` is included in `within_0`. For an addition of N kilometres, `within_N` counts picks still passing distance, `noon_N` and `afternoon_N` also require the corresponding setup test, and `lost_drives_N` counts distinct drives with at least one initially passing pick that now fails.
