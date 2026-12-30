# Did the wind change, or did the morning pass?

One December drive looked **seven hours better than staying** both the night before and at 10:30 AM. Two changes had canceled each other. The [departure check](operations.md#why-the-gain-changed) now shows them separately.

| Forecast for a five-day stay with noon setup | Stay | Move | Move minus stay |
| --- | ---: | ---: | ---: |
| Evening forecast, all planned hours | 7 h | 14 h | +7 h |
| Evening forecast, hours still ahead | 6 h | 14 h | +8 h |
| Morning forecast, hours still ahead | 7 h | 14 h | +7 h |

By 10:30 AM on December 21, one of the comfortable hours at the start was past or underway. Removing it raised the apparent advantage of moving by one hour. The update added a comfortable hour to the remaining forecast for staying, undoing that change. There was no improvement in the destination total. All numbers describe forecasts with a hypothetical noon setup.

## Could we check before leaving?

For each of 11 evenings we checked both state clocks separately. The computer had a usable original forecast at 8 PM on six evenings in each state. Files were missing or expired on December 22–25 and 28. Of the **12 state and date combinations** with a usable evening forecast, ten had a newer usable issue at 8 AM the next day. By 10:30 AM all twelve did. In the two gaps at 8 AM the original issue had expired.

**One file explains both gaps.** The December 22 00 UTC run arrived at 17:29:30 UTC. That was 9:29:30 AM in Baja California and 10:29:30 AM in Baja California Sur. In the south there were just 30 seconds left before our second cutoff. A [follow-up using build reports](atlas_history.md) confirmed local publication by 17:29:31.593 UTC. Transferring and opening the atlas can take longer.

| Evening search | Starts | No forecast | Stay | Watch | Move | Distinct routes | Evenings with moves |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Free | 352 | 160 | 135 | 48 | 9 | 5 | 4 |
| All fees | 352 | 160 | 177 | 0 | 15 | 9 | 5 |

Each scope used 32 starts on each evening. The two checks are independent openings of the same evening plans. No check had to exclude a move for a wind warning or a repeat of the same usable issue. The number of checks with an update equaled the number of distinct pairs of forecast cells, runs and time windows within each row below.

| Opening at start | Search | Update available for moves | Time alone raised gain | Wind reduced gain | Wind left gain unchanged | Wind raised gain |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 8 AM | Free | 5 of 9 | 0 | 0 | 1 | 4 |
| 8 AM | All fees | 9 of 15 | 0 | 1 | 2 | 6 |
| 10:30 AM | Free | 9 of 9 | 5 | 4 | 1 | 4 |
| 10:30 AM | All fees | 15 of 15 | 7 | 7 | 2 | 6 |

After noticing the late receipt, we counted updates received less than a minute before each cutoff. At 10:30 AM that included **four free and five all-fee comparisons**, all relying on the same download. None at 8 AM did. This extra diagnostic is the `last_minute` column. It makes no assumption about how long a device took to update.

The first example was the only cancellation in the all-fee search. Neither the clock nor the update moved a comparison across the five-hour minimum in this sample. Crossing it would still leave other requirements such as road distance and wind scores to consider. The all-fee and free searches overlap. The two openings also cover different sets of usable comparisons. These counts give no reason to delay departure, change collection times or revise the relocation rules.

## What the calculation holds fixed

Use the same two camps, five local dates, default comfort settings and noon setup in all three rows. Count daytime hours scoring at least 80. Remove any hour already in progress when the check runs. Noon is still ahead at the destination at both opening times, including across the state line. Only the stay side can lose comfortable hours to elapsed time at this fixed setup. A change in the forecast can affect either camp.

**Time passed** is the second row's gain minus the first. **Wind update** is the third minus the second. Unknown setup in the atlas repeats that calculation separately for every feasible whole-hour setup, then shows the minimum and maximum wind effects. It never subtracts mismatched endpoints of two ranges.

## Reproduction and limits

The [design](morning_design.md) uses previously studied forecasts. The [archive reader](repeat_study.py) checks the roster, manifest, receipts and original forecast files. The [JavaScript replay](morning.js) runs the actual planner and [Python verification](morning.py) independently checks issue availability, endpoint cells, local clocks, units, hour counts and changes. The computer archive is private. Only the [aggregate results](summary/morning.csv) are published.

With that archive and Node, run `python research/morning.py --verify`. Without it, use `python -m unittest discover -s research -p test_morning.py`, `node --test research/test_review.js` or the [Python exercise](learning.md#89-why-did-the-gain-stay-the-same).

The archived runs share weather and sites. These are simulated decisions with no ground observations, actual travel, measured setup or device logs. They test availability and interpretation. They cannot tell us whether a forecast improved, a move paid off or a traveler saw an update in time.
