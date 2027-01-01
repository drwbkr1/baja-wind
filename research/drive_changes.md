# Which camp changed the decision?

**Stage 148 · January 1, 2027 UTC · Exploratory forecast comparison**

All 14 five-day moves with complete updates still offered at least five extra comfortable hours after noon setup. **Only nine still qualified.** Three improved by 10 points on fewer than three days, one lost more than 10 points on a single day and one lost too much of its overall Daytime lead. All five still fell short when we removed the distance charge.

[How to check a saved move](operations.md#why-a-saved-move-falls-short) · [Study design](drive_changes_design.md) · [Python exercise](learning.md#148-would-an-earlier-warning-have-helped)

## Why hours and scores disagree

The hour count treats an hour scoring 81 the same as one scoring 100. Daytime comfort uses all eight hourly scores, including those below 80. To justify moving for five days, the destination needs at least three days with a gain of 10 points or more and no loss greater than 10 on any day. The average also has to clear the trip threshold. A few exceptional afternoons can add plenty of comfortable hours without improving the rest of the week.

The [decision table](summary/drive_tests.csv) counts every failed test. Each of these five proposals missed only one. No update failed the General comfort requirement, the starting or destination score limits, the setup test or just the extra margin for distance. The one average shortfall fell below the basic 15 points.

## What changed at each camp?

We kept the original dates and noon setup, substituted the new forecast for one camp at a time and repeated all the tests. Combining two forecast issues this way is a sensitivity check. It does not reconstruct the actual weather.

| Which update alone would have stopped the move? | Fell short with both updated | Still qualified with both updated |
|---|---:|---:|
| Starting camp only | 0 | 2 |
| Destination only | 2 | 0 |
| Either one alone | 1 | 0 |
| Neither alone | 2 | 7 |

In two cases the drive failed only when **both** forecasts changed. In two others, updating just the starting camp would have rejected a drive the full update still supported. The destination's average Daytime score fell in four of the five misses and in five of the nine passes. Its direction alone tells us little. [Both camp comparisons](summary/drive_sides.csv) include changes in the average and the results of repeating the full tests.

## Would the earlier forecast have helped?

Look back exactly one scheduled issue from the opening decision. Repeat the same drive for the same dates, even if another destination would rank higher. One of the nine retained moves had no previous issue available. Compare the approaches on the remaining 13 proposals.

| What the traveler could see at opening | Flagged among 5 later misses | Flagged among 8 later passes |
|---|---:|---:|
| No extra warning | 0 | 0 |
| Exactly three qualifying days | 4 | 5 |
| Previous issue would reject the drive | 5 | 2 |

The [warning counts](summary/drive_signals.csv) include the full sample, the matched comparison and overlap between indicators. The earlier issue disagreed before every miss in this slice. The [broader road comparison](road_history.md) had more false alarms than correct warnings. The two analyses use different selections and outcomes and reuse weather. Neither warrants a new alert. The existing [weekly study](weekly.md) tests an earlier forecast on separate travel windows under its original rules.

## How much evidence is there?

The [calendar](summary/shared_dates.csv) covers 29 scheduled IFS issues from December 17 through 31, 2026, with 20 received. The 33 five-day proposals came from free overnight searches within 100 km direct, in either direction, starting tomorrow. Two reached the archive end, six lacked the next scheduled issue, four received it after 9 AM at one or both camps and seven already had a partial day. No grid changes or wind warnings excluded further proposals. The remaining 14 came from six opening issues covering seven directed trips and 15 distinct travel dates in two stretches. All five misses came from just three opening issues.

**Shared cells matter.** After seeing identical changes, we added a sensitivity check. Counting each opening issue, travel start and ordered pair of model cells once leaves 13 cases and four misses. One duplicated consistency failure accounts for the difference. The previous forecast flagged all four misses and two of eight matched passes. The same weather still appears across trips and dates. These are descriptive counts of forecast revisions, with no independent estimate of wind accuracy or of the benefit of driving.

## Reproduce

Run `python -S -m unittest discover -s research -p test_drive_changes.py` and `node --test research/test_drive_changes.js` with public files only. The CSV rows labeled `drives` count each original proposal. Rows labeled `cells` use the shared-cell check, including distinct ordered cell pairs in the drives column. In the warning table, `previous` and `minimum_matched` use only proposals with a previous forecast. In the decision table, `base` and `distance` split the Daytime gain test into mutually exclusive reasons.

With the original private [December replay inputs](shared_hours.md), run `python -S research/drive_changes.py --verify`. Python recomputes hourly comfort and checks the earlier comparison, saved and updated scores, net gains, all missed requirements and displayed changes against [the JavaScript replay](check_drive_changes.js). The [offline browser check](check_road_followup.js) exercises saved trips across screen sizes. The study reads no personal plans, station outcomes or winter test data.
