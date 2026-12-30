# What happens if the van cannot park there?

One of 25 proposed free beach moves lost its only comparison when we treated three uncertain beach areas as unavailable. Repeating that search with paid beaches allowed produced one alternative. This is a reason to offer a fee choice after a driver rules out a trip. It does not tell us how often a beach is inaccessible.

## The comparison

The [design](parking_design.md) fixed 16 archived forecasts, 32 eligible starting camps and a five-day stay beginning the next local day. Each fee filter has 512 searches, with a 100 km direct limit and no preferred direction. The dates overlap. The same origin can propose the same drive repeatedly. Nine other forecast slots lacked timely original receipts in the frozen [manifest](repeat.md). No later reconstructions or winter observations enter the replay.

Nine of 62 pins fell in water on at least one of the [two maps](shore_pair.md). Two were on hold and two were short stops. The initial inventory included a short stop with local review among possible overnight destinations. Applying the existing camp type rule left five eligible destinations in the widest test, including three area pins. We kept every starting camp available to its current occupant.

Each row below starts from the original roster. **Affected** means the original move selected a destination excluded in this scenario. A **stay** means the planner could compare alternatives and none passed. **No comparison** means no other eligible forecast was available under those settings.

| Destinations excluded | Filter | Original moves | Affected | Replacement | Stay | No comparison |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Area pins in water on either map | Free beaches | 25 | 1 | 0 | 0 | 1 |
| Same | All free camps | 25 | 1 | 0 | 0 | 1 |
| Same | Beaches at any price | 39 | 1 | 1 | 0 | 0 |
| In water on both maps | Free beaches | 25 | 0 | 0 | 0 | 0 |
| Same | All free camps | 25 | 0 | 0 | 0 | 0 |
| Same | Beaches at any price | 39 | 0 | 0 | 0 | 0 |
| In water on either map, any pin type | Free beaches | 25 | 1 | 0 | 0 | 1 |
| Same | All free camps | 25 | 1 | 0 | 0 | 1 |
| Same | Beaches at any price | 39 | 10 | 7 | 3 | 0 |

The three affected rows in the first scenario describe **one drive**. The forecast initialized on December 22 at 00 UTC favored a free camp for December 23–27 by seven comfortable daytime hours. The paid replacement had a different forecast point and gained ten hours over staying. Both figures assume full days before accounting for setup. The replacement still passed with setup by local noon on day one. Actual driving distance and overnight access remain unknown.

In the widest scenario, the ten affected selections at any price came from eight forecasts, four origins, two destinations and four distinct drives. All seven replacements changed forecast point and passed the noon check. These cases illustrate sensitivity to which pins we exclude. They provide no measurements of actual conditions, forecast accuracy or whether moving improved a trip.

## Reproduce the result

With the frozen private roster, paired shorelines, original receipts, Python and Node, run `python research/parking_study.py --verify`. Add `--save` to preserve the detailed rows under the private experiments directory. The [JavaScript replay](parking_study.js) runs the existing planner before and after each exclusion. [Python](parking_study.py) reconstructs local dates, candidates, order, score gains, hours and noon outcomes from hourly weather across 4,608 comparisons. Verification also checks that the example really matches across all three filters. The example was identified after counting the results.

The [public table](summary/parking.csv) includes one row per scenario and filter and the primary free beach breakdown by forecast. `with_other_drive` and `with_other_point` count affected moves with another passing option before removal. `shared` counts replacements with the original destination's forecast point. `noon` counts replacements that still pass after setup. [Try the Python exercise](learning.md#73-what-changes-when-a-beach-is-unavailable).

The operational atlas never removes a destination based on the shoreline test. [Comparing a paid beach](operations.md#a-paid-beach-backup) requires a driver to rule out the qualifying free drives. To exercise the change from the earlier evidence to the reviewed roster with a disposable offline browser, run `node research/check_parking.js` with Playwright Core and Chromium.
