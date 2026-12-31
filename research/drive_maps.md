# When both forecasts favor moving, does the drive fit?

**In the default five-day search, both forecasts supported 10 of 16 moves.** All ten had two road tests below the shorter wind limit and still qualified with setup by 3 PM. The ten cases were just three directed drives across four forecast issues. A national road map can miss the entrance to a beach, and two forecasts from one model can agree and still be wrong.

[Use the comparison in the atlas](operations.md#did-the-previous-forecast-agree) · [Study design](drive_maps_design.md) · [Public counts](summary/drive_maps.csv) · [Python exercise](learning.md#119-where-did-the-moves-drop-out)

![Five-day moves passing both forecasts, the two map checks and setup by 3 PM. Free camps tomorrow 10 of 16, free camps after a one-day wait 15 of 24, beaches tomorrow 13 of 24, beaches after a one-day wait 21 of 39.](summary/drive_maps.svg)

## Reading the checks

Start with a move that qualifies on wind at the direct distance. Keep the camps and five local dates fixed. First check the earlier forecast for the same drive. Then compare two one-way distances from the [national road map](rnc.md) against the shorter whole-kilometre limit from those two forecasts. Finally, remove hours before 3 PM on arrival day and retest both forecasts. Earlier days spent at the starting camp do not count toward the five days away.

| Search | Leave | Current moves | Both forecasts | Both road tests below limit | Still qualify at 3 PM | Distinct drives at 3 PM |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Free camps | Tomorrow | 16 | 10 | 10 | 10 | 3 |
| Free camps | After one day | 24 | 17 | 17 | 15 | 6 |
| Beaches at any fee | Tomorrow | 24 | 15 | 14 | 13 | 4 |
| Beaches at any fee | After one day | 39 | 26 | 25 | 21 | 8 |

Each row follows the same proposals from left to right. In the third row, nine dropped out on the earlier forecast. Even allowing unpaved rural roads throughout, one more drive exceeded the shared wind limit. Another lost too many comfortable hours before setup. In the last row, one drive exceeded the limit only when unpaved rural roads were restricted to within 15 km of a camp. Four more lost the required gain by 3 PM. Weather, camps, dates and searches overlap. The rows do not measure the benefit of waiting.

The atlas rounds road distances down. A displayed distance equal to the limit warrants a separate check because the unrounded length may exceed that limit. We counted such cases separately from missing distances and from distances strictly below or above the limit. None of these agreements landed on the boundary or lacked a complete comparison. Matching the road network within 3 km instead of 1 km of each pin changed no classifications in this sample. The stricter distance never exceeded only the earlier limit. These small counts cannot rule out any of those cases elsewhere.

## What a driver can conclude

A wind limit is the distance the projected gain can justify under the planner's provisional scoring rules. A road test measures one scenario on a map. The actual drive can be longer, shorter or unavailable. Enter a one-way estimate and the first hour you expect to have free after setup. The atlas keeps the earlier forecast and road tests advisory. Only the current forecast and the travel details you enter can change the preview.

There were no observations at the vans, measured journeys or verified arrival times. The 3 PM scenario is a sensitivity check, independent of the distance tests. No speed was assumed. This study cannot establish forecast accuracy or validate the choice to relocate.

## Reproduce the comparison

The [earlier replay](repeat_design.md) scheduled 25 issues between December 17 at 12 UTC and December 29 at 12 UTC, 2026. Sixteen were available. Ten of 23 possible middle issues had both adjacent issues. The later issue determines eligibility for that earlier study and supplies no wind values to the decision here. Each search uses 32 starting camps per middle issue, a 100 km direct radius and default comfort scores. Selection used the [original travel comparison](agreement.md). The December 31 example that motivated this check is outside the sample.

With authorized local inputs, run `python -S research/drive_maps.py --verify --save`. The [Python replay](drive_maps.py) verifies the roster, forecast receipts, earlier study and both road layers. It compares unrounded map measurements with the [JavaScript replay](drive_maps.js) for each directed drive. That replay also enters a 3 PM setup in the actual planner and checks that the destination stays fixed. Only the grouped counts are public. To reproduce the figure from the public repository, run `python -S research/drive_maps_chart.py --verify`.

Fuente: INEGI, Red Nacional de Caminos 2026. Baja Wind calculated road scenarios and compared local hours using modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
