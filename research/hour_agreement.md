# Would two calm hours survive another forecast?

**Keep the latest option visible.** On 57 occasions the latest forecast offered two hours together but the previous one did not support those same hours or any other common pair. At the next update, the original start still had two scores of 80 or higher in 30 cases. It fell short in 27.

In the [atlas](operations.md#comparing-daytime-hours), expand **Compare forecasts** to check the earlier run. If both forecasts offer a common stretch, that can give you another time to consider. The comparison never changes your plan.

![Out of 819 opportunities, 747 choices using the latest forecast and 725 requiring agreement still passed in the next forecast. Requiring agreement withdrew 57 starts.](summary/hour_agreement.svg)

## What changed?

Imagine the latest forecast shows a comfortable stretch from 9 AM to 3 PM. The earlier forecast shows noon to 4 PM. Starting at 9 AM gives you the first two hours of the latest stretch. Starting at noon gives you the first two hours that both forecasts favor. We checked each choice against a third forecast, at the same camp and the same local hours.

| Among 819 dates with a start in the latest forecast | Cases | Latest start passed next time | Shared start passed next time |
| --- | ---: | ---: | ---: |
| Same start | 740 | 705 | 705 |
| Different start | 22 | 12 | 20 |
| No shared start | 57 | 30 | 0 offered |
| Total | 819 | 747 | 725 |

Of the 22 shifts, eight turned a failing forecast pair into a passing one. Twelve passed either way, two failed either way and none went from passing to failing. A follow-up count found that the eight gains covered seven distinct combinations of model point and target date. Five of the eight came from two issues on December 27. Weather and places recur.

Requiring agreement improved the share of **offered starts** passing at the next update, from 747 of 819 (91.2%) to 725 of 762 (95.1%). It also left 22 fewer passing options overall. The result varied with the date. Tomorrow gained two passing options and day five lost twelve. The [table by date offset and issue](summary/hour_agreement_choices.csv) separates changes of start time from withdrawals. A traveler can use the comparison without requiring agreement.

## Did scores change when hourly coverage began?

For each hour we compared its score in the earlier run with the new score for that same time. We used the [model schedule](steps.md) to distinguish the first 90 hours from later ones. A crossing in either direction counts once. The band close to the cutoff uses the earlier unrounded score, from 75 inclusive to 85 exclusive.

| Forecast spacing for that time | Crossings near 80 | Crossings outside the band |
| --- | ---: | ---: |
| Already hourly | 240 / 664 | 332 / 5,806 |
| Entered hourly coverage | 54 / 103 | 70 / 1,362 |
| Still beyond 90 hours | 275 / 698 | 526 / 6,447 |

Among the 103 hours near the cutoff entering hourly coverage, 33 lost a passing score and 21 gained one. These groups have different dates, local hours, forecast leads and weather. A new model run changes more than the time step. The [crossing counts](summary/hour_agreement_changes.csv) cannot establish a causal effect of interpolation or a reason to change the cutoff.

## What was available?

The [design](hour_agreement_design.md) used the original 25 scheduled December campsite issues. Sixteen complete files gave 13 adjacent pairs and 10 consecutive triplets. For each pair, the second forecast's final receipt set the decision time. We evaluated the next five full local days at 32 possible starting camps. Shared forecast points and clocks reduced this to 29 comparisons per date. All 1,885 comparisons contribute to the hourly table.

The next forecast was outside the study period for 145 comparisons, missing for 290 and too late for 29. A follow-up needed to arrive strictly before 9 AM at the camp. Of 1,421 timely comparisons, 602 had no two-hour choice even in the latest forecast. The remaining 819 form the table above. Only the first two hours of the earliest longest qualifying stretch are tested. No measurements enter this replay. A repeated forecast can be wrong, and an apparent improvement here may fail in the field. The [station exercise](start_update.md) has a different outcome and uses sustained speed alone.

## Reproduce the comparison

- Try the [Python exercise](learning.md#101-can-a-better-percentage-leave-fewer-options) with the public table. Run `python -S -m unittest discover -s research -p test_hour_agreement.py` and `node --test research/test_wind.js` for synthetic cases.
- With the private forecast archive and Node, run `python -S research/hour_agreement.py --verify`. The [replay](hour_agreement.py) uses the [original manifest](repeat_design.md) and checks the application’s choices against separate interval calculations before joining later forecasts. Add `--csv changes` or `--csv choices` to print a table, or `--save` to preserve local evidence in `data/experiments/hour-agreement-v1`. No downloads are needed.
- Separately, we read the original forecast responses, checked request coordinates, units and UTC labels, grouped consecutive hours and reproduced every public row. The [interface check](check_hour_agreement.js) uses synthetic wind with the private build offline.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Individual forecasts, pins and decisions remain private.
