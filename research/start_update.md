# Would a newer forecast have helped us pick two hours outside?

On December 4 at one northern station, Monday's forecast offered every start from 9 AM through 3 PM. The first choice, 9 AM, turned out windy. The new forecast offered only 3 PM. All twelve readings from 3 PM through 4:50 PM met the wind limit. At another station on December 2 the useful change went the other way, from 1 PM to 9 AM.

Those were the only two times the newer forecast found a successful replacement among five failed choices with a measured alternative in the main comparison. Across 60 station days it also offered one new outing that worked. **All three gains came from a single week.** With setup at noon, gains and losses balanced.

In the [departure check](operations.md#what-is-left-after-the-drive), **2h starts** now shows the saved forecast's times below the new ones where they differ. You can keep a time that still works. The comparison leaves your plan and alerts alone.

[Design](start_update_design.md) · [Results by week or date and region](summary/start_update.csv) · [Python exercise](learning.md#81-would-we-keep-the-time)

## What would we choose if both forecasts were available?

We revisited the six stations from the [first comparison](two_hours.md). Each Monday at 00 UTC supplied forecasts for the following Tuesday through Saturday. For each of those dates we retrieved a second forecast initialized that day at 00 UTC. We compared the same local hours in each. Both downloads were historical. We cannot tell whether a camper could have obtained them in time.

The first choice starts the earliest of the longest eligible stretches. **Keep** sticks with it. **Replan** makes a fresh choice with the newer forecast. **Retain** keeps the first choice if it still qualifies and otherwise takes the new choice. The latter two can add a start where none was available or withdraw one if nothing qualifies.

The table counts successful outings. Each cell under a decision rule shows **met / failed / unknown**. A blank day with no outing contributes no success. We count it separately from a missing observation.

| Monday issues in 2026 | Ready by | Station days | Keep | Retain | Replan | Net successes with Retain |
|---|---|---:|---:|---:|---:|---:|
| Nov 30 and Dec 7 | 9 AM | 60 | 30 / 12 / 5 | 33 / 10 / 5 | 33 / 10 / 5 | +3 |
| Same two weeks | Noon | 60 | 22 / 20 / 0 | 22 / 18 / 0 | 22 / 18 / 0 | 0 |
| Nov 9, 16 and 23 | 9 AM | 90 | 55 / 19 / 2 | 55 / 19 / 2 | 54 / 20 / 2 | 0 |
| Same three earlier weeks | Noon | 90 | 28 / 40 / 0 | 32 / 37 / 0 | 31 / 38 / 0 | +4 |

In the main two weeks with 9 AM setup, Retain kept 44 starts and left 11 days without one. Both shifts worked. Of two added outings, one succeeded and one failed. The withdrawn outing would have failed. All five unknowns were unchanged choices, so they cannot change the difference. With noon setup, a shift and an addition helped, but two withdrawn outings would have succeeded.

Across **all** fully measured two-hour windows, the newer forecast made 126 errors versus 125 originally out of 410 in the main weeks. At noon the counts were 79 versus 74 out of 240. The earlier three weeks favored the newer forecast, with 226 versus 243 errors out of 620 and 132 versus 154 out of 358 at noon. A forecast can classify more windows correctly and still pick a worse time for the outing.

## Did an update arrive before departure?

For December 15–19 we used actual download times from the station archive. At 7 PM the previous evening and 8 AM that morning, we took the newest eligible 00 or 12 UTC run. It had to arrive at least six hours after initialization and strictly before the check, and be under 24 hours old at the check.

| Local date | Both missing | Only evening available | Evening and newer morning forecast |
|---|---:|---:|---:|
| Dec 15 | 0 | 6 | 0 |
| Dec 16 | 0 | 6 | 0 |
| Dec 17 | 6 | 0 | 0 |
| Dec 18 | 0 | 3 | 3 |
| Dec 19 | 0 | 0 | 6 |
| **Total** | **6** | **15** | **9** |

On December 18 the 00 UTC run arrived at 15:33 UTC. That was 7:33 AM in the north and 8:33 AM in the south. The same download missed only the southern cutoff.

For the nine paired station days, Retain kept all seven original starts and offered none on the other two days. Four succeeded, one failed and two were unknown. With noon setup the counts were three, three and one. Replan shifted one choice in each comparison without changing the totals. The new forecast missed 12 of 42 fully observed windows versus 10 originally, and 11 of 25 versus 10 after noon.

These receipts cover 168-hour station forecasts. The atlas downloads 216-hour campsite forecasts separately. We do not have evidence of an available campsite update or a traveler's access from this test.

## What the readings can tell us

- We tested starts on each whole hour from 9 AM or noon through 3 PM. Both hourly forecast speeds had to be at most 9 mph. The atlas uses both wind and gusts for its 80-point threshold. This station test covers sustained wind alone.
- A success requires all twelve scheduled ten-minute reports at or below 9 mph. One excess establishes a failure even if a different reading is missing. Other gaps leave the outcome unknown. Reports can miss wind between samples. For December we used the latest eligible report versions received before December 21 UTC.
- The error counts use only complete windows. Dividing either count by the number of complete windows gives the corresponding mean squared error for binary predictions. Missing forecasts are outside these comparisons.
- Issues share weather, adjacent starts overlap and the earlier study already identified the five opportunities. Station exposure, reporting intervals and possible assimilation of observations limit interpretation. This exploratory check cannot establish a gain at camps or justify automatic changes. The [winter study](protocol.md) remains separate.

## Reproduce the comparison

Run `python -S -m unittest discover -s research -p test_start_update.py` from the repository root for the public checks. In the CSV, use `issue=all` and `sector=all` for totals. The two main weeks are `extension`, the earlier three are `development` and the download check is `receipt`. Each setup and method repeats the availability counts.

With the private [historical inputs](local_hours.md), 25 additional dated runs and original receipts, station archive, NumPy and Node, run `python research/start_update.py --verify --save`. The [script](start_update.py) checks source hashes, grids, local times and the choices for all 180 station days before joining observations. It compares the public table and saves the detailed report privately under a content-derived name. The intervals in `gain_low` and `gain_high` allow unresolved changed choices to go either way. Unchanged choices contribute zero.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted speeds, aligned forecasts by local hour and compared two-hour choices. Station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
