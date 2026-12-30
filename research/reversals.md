# When should the forecast change our usual choice?

**Imagine you are already at the station where more October afternoons were calm.** Would the coming week give you a reason to pack up? In 20 comparisons, the other station offered more usable noon outings just once. The raw IFS forecast caught that opportunity. Following all 15 suggested moves would have cost **19 outings in total** compared with staying.

![Of 15 moves using raw wind, one gained outings, four tied and ten lost outings. Adding terrain to direction reduced losses.](summary/reversals.svg)

This is a [development study](reversals_design.md) with six weather stations and four repeated pairs. The same three southern stations supply three pairs. A camper starting elsewhere faces a different decision. **The atlas still uses its existing [relocation rules](operations.md#stable-relocation-plans).**

## Start at the October favorite

The [previous comparison](outing.md) counted both directions of each trip. A rule based on October history repeatedly chose three drives, even as the weather changed. Here we start at the historically better end of each pair and ask whether a forecast can tell us when to leave. We compare the two October success rates directly so two places on the same side of 50% can still have a clear order.

We used the four October Monday issues and their Tuesday through Saturday dates. An outing required all twelve scheduled ten-minute wind speeds from noon to just before 2 PM local to be at most 9 mph. We compared only dates with complete reports at both ends, giving 17 to 19 of 20 possible dates per pair. We required at least ten dates and a strict winner. All four pairs qualified.

**The northern choice was fragile.** Its October advantage was a single outing across 19 dates. Leaving one October week out at a time reversed it twice in four checks. The three southern choices held in all twelve checks. We kept the full October order in every evaluation. [History checks](summary/reversals_history.csv)

## What happened on the five familiar weeks?

Each Monday 00 UTC issue gave one decision per pair for the next Tuesday through Saturday. We assumed the camper could finish setting up by noon Tuesday. Raw IFS counted a date when both hourly speeds met the 9 mph limit. Leaving required at least one more forecast outing across five dates. We scored both options on the scheduled station reports.

| Monday issue in 2026 | Choices | Moves | Gained outings | Tied | Lost outings | Net outings |
|---|---:|---:|---:|---:|---:|---:|
| Nov 9 | 4 | 3 | 0 | 1 | 2 | −8 |
| Nov 16 | 4 | 4 | 0 | 0 | 4 | −7 |
| Nov 23 | 4 | 3 | 0 | 1 | 2 | −2 |
| Nov 30 | 4 | 3 | 1 | 1 | 1 | −1 |
| Dec 7 | 4 | 2 | 0 | 1 | 1 | −1 |
| **All five** | **20** | **15** | **1** | **4** | **10** | **−19** |

The three middle outcome columns count **moves**. The last column sums the change in **days** across all choices. A stay contributes zero. The only gain came on November 30 in the north and was worth one day. The ten losing moves cost twenty. The southern choices accounted for 17 of the 19 net lost outings. None of the 15 southern opportunities favored leaving, including the two times raw wind suggested staying.

This is a narrower question than [gaining hours across the day](week_match.md). The noon window gives no credit for a quiet morning or a late afternoon. We exclude the reverse journeys, and a single high reading can spoil the outing. A good result for total hours can coexist with a poor result at a specific time.

## Did the models identify a change?

The [two-hour models](two_hours.md#does-local-geography-help) use October data from the opposite region. For the original rule, count each date with a score of at least 0.5. For the alternative, add the five daily scores before comparing locations. Both require at least one extra predicted day. For example, moving from 0.49 to 0.51 on every day gives five extra dates under the cutoff and only 0.10 extra expected days under the sum. The sum depends on probability calibration. It does not require the dates to be independent.

| Method | Moves using cutoff | Net outings | Moves using sum | Net outings |
|---|---:|---:|---:|---:|
| Stay | 0 | 0 | 0 | 0 |
| Raw IFS | 15 | −19 | 15 | −19 |
| Speed | 15 | −21 | 2 | −1 |
| Speed and time | 14 | −18 | 1 | −1 |
| Add direction | 15 | −20 | 10 | −7 |
| Add terrain and water | 11 | −11 | 9 | −6 |
| Reverse exposure bearings | 13 | −15 | 13 | −15 |
| Local speed correction | 10 | −7 | 10 | −7 |

Adding terrain and water to direction with the cutoff avoided four losing moves in the south, saving nine outings. The northern choices were identical. Summing scores narrowed that nine-day advantage to **one**. The speed and time model almost matched staying by moving just once. It missed the only opportunity and lost an outing on its one move. Neither frequency baseline ever moved. The local speed correction and local frequency both require earlier readings at the destination.

**Does the week matter?** We reassigned the five forecast weeks in all 120 possible orders. Each assignment kept every station together and preserved how often the rule moved. This includes the true order as well as orders that leave some weeks in place. For raw IFS, 70 assignments were worse than the actual −19, 20 were equal and 30 were better. Even the best lost 15 outings. With the cutoff, the direction model scored −20 in every order. The geographic model achieved its best value of −11 in 48 orders. The assignments reuse the same weather and some put future forecasts in the past. They diagnose timing without providing independent trials or a significance test. [Timing results](summary/reversals_timing.csv)

## One more Monday with a recorded receipt

We kept December 14 separate. The archive received its Monday forecast before the first target date. In 30 station dates, 36 absent reports left three dates unresolved in the north. Even assigning all three in favor of moving left the alternative at least two outings behind. Raw IFS stayed there. In the south it suggested two moves, one tie and one loss of a day. **Net change across four choices was −1.** The direction and geographic models using the cutoff each lost between three and six outings overall. A known loss can have uncertain size.

The first five issues were recovered retrospectively. All six weeks were already familiar from earlier research. Freezing the choices before matching outcomes guards against accidental changes during this replay. It cannot turn these weeks into a new test. Repeated stations, instrument exposure, reporting conventions and possible assimilation limit generalization. Discrete readings cannot prove continuous calm. We did not evaluate gusts, access, actual travel or campsite comfort. The winter evaluation and reserved location remain separate.

For a future test, collect more independent weather episodes with simultaneous observations at both ends. Keep the starting point and decision fixed before observing the weather. Report how often a reversal actually happened, how many were caught and the cost of false moves. With one genuine reversal, these results give little information about detecting the next one.

## Reproduce

- Start with the [Python exercise](learning.md#104-what-did-it-cost-to-catch-one-good-move). The [choice table](summary/reversals.csv) includes the five weeks together, the earlier three, the main two, individual dates and each region. Filter to one period and one sector to avoid double counting. Use `count` for the original threshold or `sum` for the sum of scores.
- `better`, `tied`, `worse` and `unknown` cover all choices. The `move_` columns apply only to chosen moves. `missed` counts definite gains left behind. `pairs_better` and `pairs_hit` count distinct pairs with an opportunity and a successful move respectively. `low` and `high` bound the net change in outings. One excess settles a failure. Otherwise a missing report leaves a date open. Signed contributions to the same station date are combined before bounding the total.
- Public checks from the repository root are `python -S -m unittest discover -s research -p test_reversals.py` and `python -S research/reversals_chart.py`. Add `--write` to the second command to redraw the chart.
- With the private [pilot files](local_hours.md), terrain inputs, [receipt archive](start_update.md), NumPy and Node, run `python research/reversals.py --verify`. Add `--save` for a private record in `data/experiments/reversals-v1`. The [script](reversals.py) checks the earlier decisions, receipt hashes, training, forecasts and clocks, then verifies the frozen choices before joining reports. The last week uses only receipts before December 21 at 00 UTC. A separate check read the original sources, verified all 180 station dates and evaluated all eight assignments of the missing dates, all 540 result rows and all 60 timing rows.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. Shorelines from GSHHG 2.3.7 by Paul Wessel and Walter H. F. Smith. [Geographic credits](exposure.md#data-credits-and-spatial-conventions).
