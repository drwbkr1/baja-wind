# Would a shorter drive be enough?

**Stage 131 · 31 December 2026 UTC · Exploratory five-day forecast replay**

A move can add plenty of comfortable hours while improving the average
Daytime score very little. For example, an hour that rises from 79 to
81 adds one comfortable hour but improves that day's eight-hour mean by
only a quarter point. The [atlas](operations.md#what-if-the-wind-is-off-by-2-mph)
now tells you when it's worth checking the drive length in a wind example.

With a hypothetical 25 km detour and noon setup, 157 of 181 original
moves still qualified. When it was 1 mph calmer here and 1 mph windier
there, **33 still passed, 9 could pass with a shorter drive, and 115
would fail even with the shortest allowed drive**. Those nine cases
covered four ordered pairs of camps and six forecast issues.

![Changing only distance could rescue seven, ten or nine of the same 157 moves depending on the wind example.](summary/wind_distance.svg)

[Design](wind_distance_design.md) · [Direct comparison](summary/wind_distance_direct.csv) ·
[Distance trials](summary/wind_distance_detours.csv) · [Python exercise](learning.md#131-would-a-shorter-drive-help)

## Why the shortest drive can still fail

Start with the original 181 moves and allow setup by 9 AM. Each row
applies the same change to hourly wind and gusts on all five travel
dates. The first failed test determines the column. Multiple problems
can occur at once.

| Wind change | Below 15 Daytime points | At least 15, still too far direct | Other test | Passes |
|---|---:|---:|---:|---:|
| 2 mph calmer here | 61 | 36 | 48 | 36 |
| 2 mph windier there | 64 | 30 | 43 | 44 |
| 1 mph at each camp | 62 | 33 | 44 | 42 |

The planner checks the current and destination scores before the
Daytime difference. Then it checks General, extra hours and daily
consistency, including the worst day. Any shorter drive still has to
pass all of these. The 15-point minimum increases by 0.05 per kilometre.
Backtracking adds another 5 points when a direction is chosen. This
sample allowed either direction.

A driver enters whole kilometres. The minimum accepted entry rounds
the direct distance to the nearest kilometre with a floor of one.
The cost always uses at least the true direct distance. A small margin
can clear the direct test but fail for every whole entry. This occurred
zero times among direct passes. A synthetic test covers it.

## A detour and a change in wind

For each trip round the direct distance up, add the chosen detour
and leave the dates, camps and setup unchanged. Keep only moves
the original forecast still supports with those inputs. For noon
and 25 extra kilometres, 24 of 181 no longer qualified even before
the wind change. All three rows of the figure start with the remaining
157. The following counts cover the **1 mph change at both camps**.

| Extra km | Setup | Original still qualifies | Still passes after shift | Shorter alone works | Shorter alone fails |
|---:|---|---:|---:|---:|---:|
| 10 | Noon | 171 | 38 | 4 | 129 |
| 25 | Noon | 157 | 33 | 9 | 115 |
| 50 | Noon | 143 | 31 | 11 | 101 |
| 25 | 9 AM | 161 | 33 | 9 | 119 |
| 25 | 3 PM | 152 | 33 | 8 | 111 |

Of the 115 noon failures that shortening could not fix, 46 were below
15, 33 failed even the direct distance penalty, and 36 failed another
test. Three of the nine recoverable cases came from the 64 free-camp
proposals and six from the 93 beach proposals allowing any fee.
The two searches can return the same trip.

Timing can matter too. With 2 mph stronger winds at the destination,
25 extra kilometres and a 3 PM setup, one proposal required **both**
a shorter drive and earlier setup. A distance limit alone would have
been misleading.

In the distance table, `shorter` counts trips that pass at the same
setup when the entered distance is reduced enough. `both` in the
outcome columns requires changing both distance and setup. `late`
fails on setup alone. `other` includes any independent veto before
Daytime or one still present after removing the detour. `no_entry`
counts otherwise eligible direct comparisons without a whole input.
The table reports routes and issues for `shorter` only.

## What we can infer

The 181 proposals cover 21 directed routes across 19 issues, with
repeated filters and overlapping dates. The rows are alternative
scenarios for the same trips. They provide no frequency estimate for
real forecast errors. We did not check whether a shorter road exists,
time a drive, observe comfort or adjust any forecast. Test with actual
entrance distances and paired local observations before using this
sensitivity to change recommendations.

## Reproduction

From the repository root, the public counts, synthetic checks, figure
and lesson work without the private archive.

```sh
python -S -m unittest discover -s research -p test_wind_distance.py
python -S research/wind_distance_chart.py --verify
node --test research/test_planner.js research/test_review.js
```

For the full replay use the private [forecast calendar](gain_hours_design.md),
the original [setup record](setup_wind.md), Node and Python. The study
checks the archived files, issue and receipt times, original choices,
dates and example results. The [Python calculation](wind_distance.py)
rebuilds scores from km/h arrays and scans whole distances. The
[planner replay](wind_distance.js) repeats 2,432 opening searches,
1,629 distance and setup trials and 602 checks around limits. For
each trial it checks the preview and the saved-plan comparison.
`--save` stores the private replay and only writes missing public
tables after comparing any existing ones.

```sh
python -S research/wind_distance.py --verify
node research/check_setup_wind.js
```

The final browser check uses the rebuilt local atlas, Playwright and
three archived forecasts with disposable offline storage. Neither the
study nor these tests open the winter evaluation outcomes.
