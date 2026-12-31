# A newer file can still contain old reports

**Stage 135 · December 31, 2026 UTC · Retrospective operations check**

The [three-day gap](station_delay.md) began with a download that
looked successful. Its newest report had advanced since the previous
file, yet it was already **6 hours 55 minutes old**. The speed check
still passed. At the next download, the report time was unchanged
and the speed check failed.

The new [report clock advisory](operations.md#report-age-at-download)
would have appeared **20 hours 19 minutes earlier** in the recorded
collector checks. This is one known episode. We have no evidence that
a new request at that point would have recovered a measurement.

![Three delayed downloads preceded empty windows. Two timely downloads preceded partial gaps. Six windows lacked follow-up.](summary/report_lag.svg)

[Design](report_lag_design.md) · [Window counts](summary/report_lag_windows.csv) ·
[Detection timing](summary/report_lag_detection.csv) · [Python exercise](learning.md#135-how-early-was-the-warning)

## The clocks answer different questions

* **Report time** is the last accepted timestamp in this particular
  response. Its speed field can be blank.
* **Download time** is when the collector received the file. The
  advisory compares those two times. It never ages a normal file
  into a delayed one while waiting for tomorrow's download.
* **Check time** is when a collector attempt finished. The existing
  check looks for a usable speed in the preceding 24 hours and also
  flags an all-zero series over 48 hours. It can change between
  downloads. Those flags still control the collector's exit code.

The first six-hour advisory would have appeared 73,126 seconds before
the first speed flag. Waiting for the latest report to stop advancing
would have offered no lead. Three hours gave the same result as six
here. Twelve and 24 hours first flagged the file when the speed check
also failed. We retained the six-hour comparison fixed in the design
because it spans one nominal collection interval. This sample cannot
tell us which threshold works best.

## How often did the check help?

The six core SMN stations each supplied seven downloads during
December 14–20, 2026. We inspected all 30 recorded collector checks
across the six stations. The first available checks already included
the second round of files. Six first downloads therefore have no
observed speed-check baseline and no preceding file to compare.

For each download, look at the next six full UTC hours. An hour counts
when the archive eventually contains a usable speed in that hour. We
required a later download at or after the end of the sixth hour and
strictly before December 21 at 00 UTC. The final download for each
station lacks this follow-up.

| Signal at download or first recorded check | Files signaled | Empty windows after signal | Empty windows missed | Missing baseline |
| --- | ---: | ---: | ---: | ---: |
| Newest report over 6 hours old | 4 | 3 | 0 | 0 |
| Report time failed to advance | 3 | 2 | 1 | 6 |
| Existing speed flag | 3 | 2 | 1 | 6 |

All three empty windows came from the **same station and the same
gap**. Counting each file as a separate incident would overstate
the evidence. One signaled file in each row has unresolved follow-up.
Removing the known gap station leaves 35 files, no six-hour signal,
28 full windows, two partial windows and five unresolved windows.
The other destination reference had six full windows and one
unresolved window. Even timely reports can be followed by missing
hours. These counts cannot establish instrument failure, a general
false-alarm rate, or the reliability of a forecast at a campsite.

## Reproduction

The [driver](report_lag.py) checks the prior record, catalog, holds,
source files, receipt hashes and collector history. It replays each
recorded status with the information available then. For follow-up,
the latest copy at the cutoff must have a usable speed. Tied conflicts,
multiple timestamps in one printed minute and reports first received
before their valid time are excluded. A valid zero counts. No winter
outcomes or personal trips entered this study.

The grouped files can be checked from a public checkout.

```sh
python -S -m unittest discover -s research -p test_report_lag.py
python -S research/report_lag_chart.py --verify
```

With the original private inputs run `python -S research/report_lag.py --verify`.
The separate `--save` option writes the detailed local replay and
creates missing grouped tables. Prior replay files remain intact.
[Station observations from SMN via CONAGUA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
[Earlier reference selection and source credits](drive_stations.md#reproduction).

## Next check on fresh data

Use the same six stations and thresholds on the January 1–31, 2027
UTC daily keys. Keep all 186 expected station dates in the inventory.
Count missing downloads, holds, empty files, ambiguous times and
insufficient follow-up separately. Retain receipt and report times.
Close the follow-up at February 8 at 00 UTC. Wait until the
[winter evaluation](protocol.md) lock lifts on March 1 at 00 UTC
before analyzing those outcomes. Operational status checks continue.

Report the same six-hour coverage categories, including the partial
gaps that pass the advisory. Count consecutive delayed daily files
at one station as a single episode, splitting at a missing date or
a timely file. Compare timing with the existing status on the same
checks. Separate episodes already in progress at the beginning and
unresolved at the end. Keep this follow-up separate from wind
forecast scoring and preserve the older results.
