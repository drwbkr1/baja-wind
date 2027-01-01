# Will there be time for an outing?

**Three comfortable hours in a day can come in separate pieces.** To count a date for a three-hour outing, all three hours must be consecutive. In the atlas, **Days with time outside** compares how many dates work for outings of different lengths at each camp. The counts use forecasts. Wind can still change within an hour.

[Comparison design](outing_days_design.md) · [Aggregate results](summary/outing_days.csv) · [Python exercise](learning.md#166-can-we-fit-in-a-three-hour-outing)

## Five days with noon setup

The December replay included 640 searches. The original planner picked 33 moves, recommended staying 447 times and found no comparable alternative in 160. For this table, keep the original leading alternative only when it offered at least five extra comfortable hours after noon setup. That left all 33 move recommendations and 93 alternatives to stays. We compared the number of dates with at least three consecutive comfortable hours.

| Original decision | Comparisons | More outing days away | Same number | Fewer away |
| --- | ---: | ---: | ---: | ---: |
| Move | 33 | 32 | 1 | 0 |
| Stay | 93 | 66 | 23 | 4 |
| Move, earliest forecast only | 21 | 20 | 1 | 0 |
| Stay, earliest forecast only | 56 | 38 | 15 | 3 |

The move group covered nine start dates, nine ordered routes and eight ordered pairs of forecast cells. The stay group covered 12 dates, 18 routes and 17 cell pairs. We repeated the comparison using only the earliest available issue per starting camp and local start date. The results describe overlapping forecasts, with some camps and weather counted repeatedly. They cannot establish probabilities for a future trip.

## What makes the difference?

**Gaps.** Nine of those 93 alternatives had at least one date with three comfortable hours but no continuous three-hour stretch. In two comparisons, the destination offered more dates with three hours in total, yet failed to offer more dates with three in a row. None of the 33 move recommendations had that discrepancy at three hours. A different problem also matters. Packing many calm hours into a few days can leave fewer days for outings even when there are no gaps.

**Duration.** Among the same 93 alternatives, 63 offered more days with a two-hour stretch and 77 offered more days with a four-hour stretch. A longer outing can reduce the number of usable dates at both camps while reducing it more at home. No individual camp gains dates from a stricter requirement.

**Travel.** With 9 AM setup, 137 alternatives to stays cleared the five-hour test and 98 of those added a three-hour outing day. By 3 PM, 69 cleared it and 37 of those added a day. The groups have different membership. The planner can still favor staying because of the other wind and travel checks. No new setup time is assumed for a saved plan.

## Reading the evidence

The [two-hour study](stretches.md) used a different archive. This replay keeps the [December travel-day sample](travel_day.md) and its existing scores, destinations and local dates. On the travel date only, the destination loses hours before setup. Count scores of at least 80 from 9 AM through the hour starting at 4 PM. Compare camps on their own local clocks. Each date counts once per duration. No hour carries into the next day.

Run `python -S research/outing_days.py --verify` with the original private forecast and road inputs and Node. Python rebuilds scores from wind and gusts, tries every possible local start and checks both camps against the browser calculation for 3,840 searches, including watches. JavaScript checks each setup time alone and in the full range. The tests also check the earlier two-hour totals and the earlier travel gains.

Each [table row](summary/outing_days.csv) fixes the number of days, forecast subset, original decision, setup hour and duration. `first=1` keeps the earliest available forecast. `pairs` counts all comparisons in that group. `enough` keeps those gaining at least one hour per date on average after setup. All later columns use that subset. `more`, `same` and `fewer` compare days with a qualifying stretch. `split_stay` and `split_move` count comparisons with at least one date at that camp where the total is sufficient but the stretch is too short. `lost_edge` counts a lead in days by total hours that disappears using consecutive hours. The remaining columns count distinct start dates, ordered routes and ordered forecast cell pairs.

This exercise assesses the meaning of a forecast for planning an outing. It does not measure uninterrupted weather, road access, actual activities, prediction accuracy or the benefits of relocation. The winter evaluation remains separate.
