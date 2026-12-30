# How much of the downtime fell during the day?

The original campsite files left **34.0 hours** without a current forecast during the daytime window in Baja California and **34.7 hours** in Baja California Sur. A single interruption accounted for 31.2 hours in each state. These are two local clocks applied to the same files. Adding them would count most of the same time twice.

This is an exploratory follow-up to the [archive check](cache.md). The [analysis plan](daylight_gap_design.md) keeps the same 25 expected model runs, 16 complete original downloads and seven gaps. Coverage starts at 18:00 UTC on December 17, 2026 and ends at the final receipt at 22:38:32 UTC on December 29. A file covers the interval from receipt of the last batch up to 24 hours after model initialization. That assumes someone opens each file immediately and no failed attempt pauses comparisons earlier. We have no record of actual device use.

## When did the files arrive?

| Model run UTC | Expected | Received | Median wait after eligibility | Prior file present | Arrived before that file expired |
| --- | ---: | ---: | ---: | ---: | ---: |
| 00 | 12 | 8 | 7 h 59 min 44 s | 7 | 3 |
| 12 | 13 | 8 | 2 h 51 min 01 s | 8 | 6 |

Each full run becomes eligible six hours after initialization. That leaves six hours before the preceding run expires. Only three of seven midnight runs with a preceding file arrived in time to avoid a gap. The median uses the eight receipts per row. A missing download has no measured delay.

The [receipt table](summary/daylight_receipts.csv) also counts all scheduled predecessors within the sample, whether received or missing. One of the seven afternoon receipts that beat a scheduled deadline followed an absent file. The last two columns restrict the count to actual predecessors. The first slot has no observed predecessor.

A station collection started during each of the 16 windows with a receipt, and in none of the nine missing windows. Count starts from eligibility until the next eligible run or the end of the study, whichever comes first. These separate logs cannot distinguish an offline computer, a missed timer or another cause. The sample gives little reason to change the collection schedule.

## Would a manual check have helped?

Consider a camper with a separate internet connection who checks once a day at a fixed local hour. Try only if there is a gap at the time of the check. Assume immediate success and use the latest eligible issue until its normal cutoff. Count covered seconds only when they fall inside a gap between 9 AM and 5 PM. Allow a download to remain valid through the following morning. Use December local time, UTC−8 for BC and UTC−7 for BCS.

| Local time | BC downloads | BC hours restored | BCS downloads | BCS hours restored |
| --- | ---: | ---: | ---: | ---: |
| No success | 0 | 0 | 0 | 0 |
| 9 AM | 5 | 27.7 | 6 | 33.4 |
| Noon | 4 | 18.2 | 5 | 19.5 |
| 4 PM | 5 | 5.0 | 4 | 3.2 |

At 9 AM in either state, the latest eligible forecast started at 00 UTC. It expires at 4 PM in BC and 5 PM in BCS. In BC a morning check can leave an hour uncovered even after a successful update. That helps explain why the morning scenario still leaves gaps on six dates in BC and just one in BCS.

The [full table](summary/daylight_gap.csv) includes 100.6 daytime hours in each state, seven affected dates, and separate losses inside and outside the longest interruption. Outside that interruption the baseline loss totaled only 2.8 hours in BC and 3.4 in BCS. The comparison combines timing and number of opportunities. It gives optimistic coverage under those assumptions. It cannot establish connection reliability, a best time for future trips, changes in wind accuracy or better decisions.

## Reproduce

Run `python research/daylight_gap.py --verify` with the private original roster, forecast cache and collection log. The [script](daylight_gap.py) checks the design digest and reuses the [fixed input manifests](repeat_study.py). It reads only start times from the station database. No historical replacement files, saved trips or station outcomes enter the calculation. An independent second-by-second check with the two named time zones reproduced all eight scenarios.

The [Python exercise](learning.md#66-when-would-a-manual-download-help) and `python -m unittest discover -s research -p test_daylight_gap.py` work without the private records. See [updating on the road](operations.md#updating-wind-on-the-road) for how the real browser handles an interruption.
