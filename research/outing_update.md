# Does the same outing still fit?

One five-day forecast offered three consecutive comfortable hours on all five days. The next forecast did too. On one date, though, the original choices were 9 AM, 1 PM and 2 PM. **Only 2 PM survived the update.**

For a saved move, open [Check before leaving](operations.md#does-the-same-outing-still-fit) and look under **Time outside · Latest → Days with time outside**. Pick an outing length. **Both** gives the earliest start the two forecasts agree on. Look for **Later** if you had planned around the first time in the saved forecast. The comparison changes no saved plan, comfort setting or relocation rule.

[Comparison design](outing_update_design.md) · [Aggregate counts](summary/outing_update.csv) · [Python exercise](learning.md#167-can-we-keep-the-same-start)

## Which updates were available?

The [December comparison](outing_days.md) covered 640 five-day searches over 20 complete issues. We followed all 33 leading moves with noon setup. We kept the original destination and dates and looked for the next scheduled IFS issue, 12 hours after the original initialization. We used the time the complete forecast was actually received.

| Next issue | Moves |
| --- | ---: |
| Received before midnight at both camps | 14 |
| Received by the earlier 9 AM cutoff that morning | 7 |
| Received too late | 4 |
| Missing | 6 |
| Beyond the study period | 2 |
| Changed forecast points or wind warning | 0 |

Only 21 moves had a usable update. We did not fill gaps from later forecasts. The 21 moves covered 11 original issues, eight start dates, four destinations, eight ordered routes and seven ordered pairs of forecast cells.

## What was still available at the destination?

We checked every whole-hour start that could finish by 5 PM local time, from noon on the first date and 9 AM thereafter. All hours had to score at least 80 before rounding. Each of the 21 moves contributed five dates. The same calendar date can occur on several moves.

| Outing | Originally possible | Earliest start kept | Only later starts shared | No shared start but still possible | Lost | Newly possible | Neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 hours | 91 | 90 | 0 | 0 | 1 | 1 | 13 |
| 3 hours | 89 | 86 | 1 | 0 | 2 | 0 | 16 |
| 4 hours | 80 | 72 | 0 | 0 | 8 | 3 | 22 |

**Three hours was the main comparison.** On 87 of the 89 dates that qualified originally, the forecasts shared at least one start. On 19 of 21 drives, every originally qualifying date kept a start. That happened on 20 drives for two hours and 14 drives for four hours. A longer outing left fewer options when the forecast changed.

For two hours, the overall count held at 91. The lost date and the new date occurred on different drives. Within an individual drive, we found no case where equal day counts concealed the loss of a whole date or all its original starts. They could still conceal the loss of the earliest start, as in the example above.

## How often did we count similar weather?

We repeated the three-hour comparison twice, selecting the subsets before inspecting the follow-up.

| Selection | Moves | Timely checks | Original dates with an outing | Kept some start | All outing dates kept a start |
| --- | ---: | ---: | ---: | ---: | ---: |
| All leading moves | 33 | 21 | 89 | 87 | 19 of 21 |
| Earliest issue per starting camp and start date | 21 | 15 | 64 | 62 | 13 of 15 |
| First move per ordered pair of cells and start date | 23 | 16 | 68 | 67 | 15 of 16 |

Weather and locations still repeat. The moves were selected for favorable wind, and 12 lacked a timely comparison within this archive. **These counts measure agreement between forecasts.** Both forecasts could miss the same gusts. We have no observations for these campsite outings and no record of a camper choosing a time. The [earlier station exercise](start_update.md) checked measured sustained wind for two-hour choices. The benefit of changing times varied by week. Neither result justifies automatic rescheduling.

## Reproduce the check

The [public exercise](learning.md#167-can-we-keep-the-same-start) uses only Python and the nine aggregate rows. In each row, `kept + later = common`, and `common + shift + lost = original`. Add `added` and `none` to `original` to recover five dates per usable check. The `hidden` column counts drives with equal day totals that lost all original starts on at least one formerly possible date.

With the private December inputs, Python and Node installed, run from the repository root.

```text
python -S research/outing_days.py --verify
python -S research/outing_update.py --verify
node research/check_departure.js
node research/check_travel_day.js
```

The [Python replay](outing_update.py) checks the design, archive and six relevant opening rows, then reconstructs scores from wind and gusts. The [JavaScript replay](check_outing_update.js) issues a plan for each selected route, checks the next forecast against the saved plan and compares start lists for every date and duration. Differences stop verification. Browser checks need the local atlas, Playwright Core and Chromium. All travel examples are simulations. No winter evaluation results were opened.
