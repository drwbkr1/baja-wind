# Was there a forecast before the check-in hour?

Keeping the preceding forecast recovered **three of 88 daylight hours in each state** in a December replay at half past the hour. A newer forecast was available by the simulated check-in, but its download finished during that hour. The earlier file lets us preserve what was available before the hour started.

Consider an 11:30 AM check-in. A forecast downloaded at 11:03 cannot supply an advance prediction for the 11 AM hour. The [check-in](operations.md#wind-check-ins) can use the adjacent earlier run if it arrived before 11 AM and remains current. Otherwise it keeps just the report. The main atlas continues to use the newer run.

## Local timing

For each of the eleven complete local dates from December 18 through 28, 2026, we simulated a check-in during each hour starting at 9 AM through 4 PM. We assumed immediate opening at receipt of each complete file. The [design](checkin_coverage_design.md) fixes the comparison and uses the [same original files](daylight_gap.md) as the earlier availability study.

The following counts apply separately to each state. The totals happen to match despite the different clocks. Adding the two rows of states would double-count most forecast hours.

| Minute of the hour | Active issue arrived before the hour | Recovered with previous issue | Only a late issue | File absent or too old |
|---|---:|---:|---:|---:|
| 00 | 54 | 0 | 0 | 34 |
| 30 | 51 | 3 | 2 | 32 |
| 59 | 49 | 5 | 2 | 32 |

At half past, accepting any current issue at save time would have supplied 56 hours. Five of those would use a download from inside the target hour. Looking back one run retains 54 earlier forecasts. The other two keep a report without a match. A later check-in gives a download more time to finish, but waiting never makes the forecast arrive before that hour.

## Does it matter which issue we keep?

At half past, the earlier and active forecasts fell on opposite sides of the unrounded 80 cutoff in **1 of 45** comparisons in BC and **8 of 51** in BCS. Each denominator is only three hours multiplied by the eligible camps. At minute 59 the counts were 1 of 75 and 11 of 85. These are overlapping forecasts on a small set of dates. No one rated the weather in this exercise.

The [table](summary/checkin_coverage.csv) reports hours of file coverage separately from camp-hour comparisons. The study excludes historical replacements, browser updates, failed refresh warnings and time needed to transfer or reopen a file. It cannot establish field reliability or tell us which forecast better reflected comfort.

## Reproduce

With the original private inputs, run `python research/checkin_coverage.py --verify`. The [JavaScript replay](checkin_coverage.js) calls the production capture function with invented responses. [Python](checkin_coverage.py) searches all timely originals independently, checks every UTC target, local hour, model point and weather value, and recomputes the hourly score. It compares 8,448 captures with the fixed roster and aggregates. No reports, campsite identities or coordinates are published. Try the [short Python example](learning.md#85-which-forecast-came-first).
