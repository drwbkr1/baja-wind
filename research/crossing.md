# Would the drive still be worth it on different roads?

**Twenty of the 25 moves in the default five-day replay crossed between the Gulf and the Pacific.** On two occasions, the wind gain covered a one-way drive on the broader road network but fell short when we limited unpaved rural roads to the approaches. Both occasions involved the same drive in consecutive forecasts. That gives us one priority for checking road conditions, with little evidence about other crossings.

[Read the map comparison in the atlas](operations.md#compare-road-surfaces) · [Check the counts in Python](learning.md#67-when-does-road-surface-change-the-answer) · [Grouped results](summary/crossing.csv) · [Analysis plan](crossing_design.md)

## What happened on the other 18 occasions?

Both road calculations fit the distance cutoff. Yet all 20 of these opposite-coast picks had the same [OpenStreetMap caution](shortcuts.md). In each case the optimistic shortcut test fit the cutoff and the stricter graph lacked a connection. The national map helps distinguish the cases where a change in road assumptions alone would erase the wind gain. The tests cannot tell us which roads are open or suitable for a van. A favorable distance can still leave too little time for setup.

## Why the search radius matters

Start with 32 eligible camps on each of 16 originally downloaded IFS forecasts. Search for free alternatives on the next five full local dates, either direction, using the default comfort preferences. There are 512 searches per radius. The 100 km search produced 359 stays, 128 watches with no comparable camp and 25 moves. Of these moves, the 20 opposite-coast picks involved five directed trips on nine different issues.

| Search radius | Allowed distance to each pin | All moves | Opposite-coast picks | Both fit | Only broader fits | Even broader exceeds | Missing broader distance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 km | 1 km | 25 | 20 | 18 | 2 | 0 | 0 |
| 100 km | 3 km | 25 | 20 | 18 | 2 | 0 | 0 |
| 200 km | 1 km | 40 | 34 | 29 | 3 | 0 | 2 |
| 200 km | 3 km | 40 | 34 | 29 | 3 | 2 | 0 |
| 300 km | 1 km | 55 | 45 | 34 | 3 | 2 | 6 |
| 300 km | 3 km | 55 | 45 | 34 | 4 | 7 | 0 |

At 300 km, increasing the endpoint allowance from 1 to 3 km changed six classifications. All six previously lacked a road match at a pin. Five went over the cutoff even on the broader graph. The sixth fit only on that graph. One of the seven broader distances over the cutoff had no connection under the stricter rule. A missing connection never counts as an overrun. Changing the rounding rule from down to up changed no classifications.

The rows overlap. Search radii reuse the same starts, issues and often the same winning trips. The larger searches include one instance per radius where the national comparison found a distance concern without a prior OSM caution at the 1 km setting. These maps could share underlying geographic information. We have no measured journeys or campsite observations in this exercise. The results cannot estimate forecast skill, actual access, travel time or the chance that a trip would pay off.

## What was held fixed?

The [adjacent-run archive](repeat.md) has 25 expected issue times from December 17–29, 2026 and 16 original receipts. We use all 16 available forecasts separately. The replay excludes later historical downloads and uses only the information present in each original forecast. The comparison keeps the selected drive, dates and decision thresholds fixed. A new drive never replaces a failed one.

For each crossing we ask how long a one-way drive the Daytime gain can cover before considering setup time. With either direction allowed, a gain of 25 points covers exactly 200 km. We round the map results down to whole kilometres in favor of moving. The planner always uses at least the direct distance in a trial. The operational display leaves the entry blank.

We use the [national road rules](rnc.md#how-the-comparison-works) over a larger area covering both Baja states. Both calculations honor mapped one-way directions, omit turn restrictions and allow a free connection from each pin to any eligible road vertex within the specified radius. The broader calculation admits unpaved roads. The limited one permits unpaved highways or rural road links only if the entire link falls within 15 km of either pin. Urban streets can have unknown surface. Neither calculation provides a driving route.

In the CSV, `within`, `surface`, `over`, `partial` and `missing` partition the crossings. A partial case would fit on the broader graph and lack a restricted distance. The missing category has no broader distance. The endpoint and disconnected columns describe gaps in each network separately. Drive counts deduplicate ordered pairs. `radius_changes` compares the two endpoint assumptions at a fixed search radius and is repeated on both rows.

## Checks and reproduction

- Fuente: [INEGI, Red Nacional de Caminos 2026](https://www.inegi.org.mx/programas/rnc/#descargas). Baja Wind calculated these scenarios. See the [source review and data dictionary](rnc.md#sources-and-checks). The separate shortcut checks use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
- The private map covers all 174 directed opposite-coast pairs within 300 km direct. The forward calculation retained 430,583 links. A second implementation scanned a wider area without the spatial index, converted geographic coordinates to three-dimensional unit vectors, and traced the directed graph backwards. It matched all 696 scenarios, including missing distances. The numerical tolerance of one millimetre checks implementation agreement only. It says nothing about map accuracy.
- The JavaScript planner made 1,536 selections across the three radii. Python independently rebuilt local dates, hourly comfort, eligibility and ranking, then scanned whole kilometres for the cutoff. The planner ran 576 road trials including the boundary and the next kilometre. These are internal checks on the same cases.
- With the private roster, map records and original weather, run `python research/crossing_study.py --verify`. Add `--verify-roads` to repeat the wider reverse calculation from the pinned national archive. See [offline build instructions](operations.md#compare-road-surfaces). The [Python exercise](learning.md#67-when-does-road-surface-change-the-answer) uses the public table alone.
