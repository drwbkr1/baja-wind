# Can I still start a full wind average?

**Stage 175 · January 1, 2027 UTC · Retrospective timing study**

At 10:38 AM, a meter that has been running since 10:30 can still give a ten-minute average at 10:40. If it is off, the next ten-minute interval ending at :40 runs from **11:30 to 11:40**. The [offline guide](operations.md#plan-a-meter-reading) now shows both possibilities. A later reading describes a different hour.

[Study design](meter_start_design.md) · [Paired counts](summary/meter_start.csv) · [Python exercise](learning.md#175-what-does-a-net-gain-hide)

## How late can I start?

| Full average | Start for :40 | Start for :45 |
| --- | ---: | ---: |
| 1 min | :39 | :44 |
| 2 min | :38 | :43 |
| 5 min | :35 | :40 |
| 10 min | :30 | :35 |
| 15 min | :25 | :30 |
| 30 min | :10 | :15 |

These are clock minutes. Starting at 10:30:20 gives a full ten minutes at 10:40:20. Starting at 10:31:00 misses the printed 10:40 minute. Allow for setup, device lag and clock differences. Check the meter itself before recording an average. Record the actual time even if the display updates late.

## What would waiting an hour change?

In [five December days](meter_camps.md), 432 of 1,280 possible readings had a station within 50 km that passed the location checks. We kept the station chosen at five minutes past the hour, including the additional option when offered. We compared the planned time to the same minute one hour later. There were **377 paired opportunities**. The other 55 started in the final study hour at 4 PM local. Of those, 50 had a report at the planned time. We left their later hour unscored.

| Minute used with the selected station | Both hours matched | Earlier only | Later only | Neither | Pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Selected station’s preset | 350 | 3 | 5 | 19 | 377 |
| Nearest station’s Auto | 322 | 3 | 5 | 47 | 377 |

The selected preset gave 353 matches in the planned hour and 355 in the later hour. **Eight cases changed status.** Three lost a potential comparison and five gained one. Of the 353 earlier matches, 117 reached the archive within six hours of that target. For the later matches, 136 of 355 arrived within six hours of the later target. The deadlines also moved an hour later. This comparison gives no reason to delay an available reading.

The earlier matches used 162 distinct station-hours. The later ones used 163. They shared 139 across the two schedules because adjacent plans often involved the same station. The two counts cannot be added as independent evidence.

All six selected stations used :40. Auto followed a different nearest station at :45 in 36 of the 377 pairs. In those 36 cases neither hour matched at :45. The [aggregate table](summary/meter_start.csv) splits Auto by minute. It also lists the 4 PM opportunities under `last_hour` and their original matches under `last_matched`. We never changed the chosen station or shortened the average based on which reports appeared.

The data measure whether the archive contains a usable speed at a unique nearest printed minute within five minutes in the same hour. They say nothing about whether two instruments sampled the same seconds or wind. Before comparing real measurements, check the device clock, export timestamp convention, averaging period, height and local exposure. No personal meter readings or winter evaluation results entered the analysis.

## Reproduce the checks

From a public checkout run `node --test research/test_wind_log.js` and `python -S -m unittest discover -s research -p test_meter_start.py`. The [Python exercise](learning.md#175-what-does-a-net-gain-hide) works with the public table alone.

With the private archive, `python -S research/meter_start.py --verify` checks 120 readiness cases against the guide, verifies both designs and reproduces the [original replay](meter_camps.py) before counting transitions. A separate reconstruction using normalized report times, independent distance calculations and a second minute search reproduced every field. With the private atlas, `node research/check_meter.js` tests both Baja clocks and all six durations offline. The synthetic tests cover the skipped and repeated hours in northern Baja and a device set to Tokyo time.
