# Did the same hours still favor moving?

**Stage 127 · 31 December 2026 · Exploratory comparison of consecutive IFS forecasts**

Suppose both forecasts say the drive adds 13 comfortable hours. Did the
afternoons you wanted survive? In one of our five-day comparisons, the
first forecast gave the destination 17 hours that the starting camp
lacked. Staying had four advantages of its own. The next forecast took
away four of the destination's extra hours, added three different ones
and cut the advantage of staying from four hours to three. Both net
gains were 13. Only 13 of the original 17 extra hours still favored moving.

In the [atlas](operations.md#which-extra-hours-survived), open **Check before
leaving → Time outside → Gains**. The grid outlines the hours that changed
and shows when losing one stretch would put the move below the hour minimum.

![With noon setup, the forecasts had 308 extra hours in common. The original had 71 others and the next added 68.](summary/gain_hours.svg)

[Study design](gain_hours_design.md) · [Availability](summary/gain_coverage.csv) ·
[Results](summary/gain_persistence.csv) · [Python exercise](learning.md#127-did-the-same-hours-survive)

## What counts as a gain?

For each date, compare 9 AM through 4 PM starts on each camp's local clock.
A comfortable hour scores at least 80 using unrounded speed and gust inputs.
If staying is comfortable but the destination is windy or you are still
traveling, moving **costs** an hour. If only moving offers a comfortable
hour, moving **adds** one. Other hours contribute zero. Subtract costs from
additions to get the net gain. The five-day comparison asks for at least
five net extra hours. The planner also checks Daytime, General, distance
and the pattern across days. Passing the hour test alone cannot justify a drive.

We used the [original search](repeat_design.md) at 32 eligible starting
camps, with the same 62-camp roster, 100 km direct limit, either direction,
default thresholds and five full local days starting tomorrow. We selected
moves without specifying setup. We held the two camps, forecast points
and dates fixed, then applied the **same setup** in both forecasts. This
separates changes in predicted wind from hours spent on the road.

## How often could we check?

We found 20 of 29 scheduled campsite files from December 17 at 12 UTC through
December 31 at 12 UTC. The last could only be used for follow-up. The
other 19 supplied 608 searches per setting. We required the very next
12-hour issue, received by 9 AM on departure day at both camps. Missing
issues stayed missing. A wind warning took precedence over the hours grid.

| Camps | Depart | Watch | Stay | Move | Missing next | Too late | Warning | Compared | Distinct routes compared |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Free | Tomorrow | 152 | 425 | 31 | 6 | 4 | 0 | 21 | 8 |
| Free | Wait one day | 152 | 416 | 40 | 8 | 0 | 1 | 31 | 7 |
| Beach, any fee | Tomorrow | 19 | 542 | 47 | 10 | 6 | 3 | 28 | 12 |
| Beach, any fee | Wait one day | 19 | 526 | 63 | 11 | 0 | 5 | 47 | 15 |

The first row is the primary comparison. Of those 21 moves, 14 had an
update before the travel date and seven by the start of daytime on the
travel date. All 21 had a full set of daytime hours. Seven updates arrived
after at least one local midnight, when the full-day General test no longer applies.
This is a different question from [repeating every decision test](repeat.md).

## Nearly equal totals can hide different hours

With setup by noon, **308 of 379** extra hours (81.3%) still favored moving.
Another 68 appeared, for a total of 376. These are sums across 21 comparisons.
A date can appear in more than one. All 21 cleared five net hours in both
forecasts, yet every comparison changed at least one extra hour. Four even
kept the exact same net gain. We checked each setup from 9 AM to 5 PM.

| Five-day window | 9 AM | Noon | 3 PM |
|---|---:|---:|---:|
| Free, tomorrow | 21 / 21 | 21 / 21 | 21 / 21 |
| Free, wait one day | 31 / 31 | 28 / 29 | 25 / 28 |
| Beach, any fee, tomorrow | 27 / 28 | 27 / 27 | 25 / 25 |
| Beach, any fee, wait one day | 46 / 47 | 39 / 43 | 36 / 40 |

Each fraction counts moves that still met the five-hour minimum out of
those meeting it in the first forecast at that setup. For example, at
3 PM on the last row, seven of 47 moves already fell short after allowing
for setup. Four more fell short in the next forecast. The denominators
change because a later setup removes first-day hours at the destination.

## How much rests on one stretch?

As a stress test we removed the longest consecutive block of hours favoring
the destination on any single day. When two blocks tied, we used the first.
The atlas applies this question to the forecast being viewed. For the
study we formed groups using only the original forecast and then checked
the **unmodified** next forecast.

With 3 PM setup, nine of 21 free-camp moves for tomorrow depended on one
stretch. All nine still cleared five hours at the next update. After
waiting a day, four of 28 depended on one stretch and only one of those
four still cleared five hours. The other 24 all passed again. A warning
about a particular stretch is useful when planning what to do that day.
These few, overlapping weather episodes give us little basis for predicting
a reversal or changing a saved decision automatically.

These are comparisons of the same model on related inputs. We have no
campsite measurements, actual drive times or reported comfort for these
trips. Late forecasts and alerts could systematically exclude difficult
conditions. No personal travel records, station observations or winter
evaluation outcomes entered the replay.

## Reproduce the comparison

The public checkout supports `python -S research/gain_hours_chart.py --verify`,
`python -S -m unittest discover -s research -p test_gain_hours.py` and
`node --test research/test_planner.js`. In the results, `changed` counts
retained passes with different sets of extra hours. `same_net` is the
subset whose net gain stayed equal. `single_block` and `other` split initial
passes by the stress test. The coverage columns `routes` and `starts`
count distinct directed drives and initial issues among comparable moves.

With the original local roster and cache, run `python -S research/gain_hours.py --verify`.
Add `--save` for a private replay. The [JavaScript driver](gain_hours.js)
uses the atlas planner. [Python](gain_hours.py) verifies receipts, selection,
local times, warnings, scores, signs and overlaps separately. The two
implementations agreed on all 2,432 searches and 45,720 pairs of hourly
cells across all nine setup times. Fixed offsets apply only to these dates.
Run `node research/check_departure.js` and `node research/check_alternatives.js`
with the private atlas, Chromium and Playwright Core for browser checks.

Forecasts derived from ECMWF IFS via [Open-Meteo](https://open-meteo.com/)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted
units, aligned local hours and computed comfort scores and counts.
