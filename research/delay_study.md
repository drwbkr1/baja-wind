# What could one missed forecast check change?

**December 16, 2026 UTC · Exploratory historical replay**

A later forecast can still call for review while pointing to different hours. In 63 five-day plans with a warning and another scheduled check, we skipped the first warning. A later warning still arrived before the original windy period on **39 plans**. Only **nine** got an early warning for exactly the same hours under the same test. **Twenty** got no further warning before review.

This is a deliberately difficult scenario. We used hindsight to miss the check that mattered. The counts cannot tell us the odds of losing a warning on a trip or whether the predicted wind occurred.

[Design recorded before the replay](delay_design.md) · [Weekly counts](summary/missed_check.csv) · [Regular schedule](warning_study.md) · [Python exercise](learning.md#50-how-much-notice-survives-a-missed-check)

## Two clocks

The atlas uses an update window and a separate time to review the trip. For example, a Tuesday 12 UTC forecast in winter becomes eligible for replacement 18 hours later. In Baja California Sur the update window opens at 11 PM Tuesday and comparisons pause at 5 AM Wednesday if the file has not changed. A stay through Saturday still has its regular review at 5 PM Saturday. [Update help](operations.md#checking-a-saved-forecast) explains how to reopen the file.

For this experiment, suppose a camper normally opens each new file ten hours after its forecast starts. At the skipped opening the previous forecast is already 22 hours old. Two hours later comparisons pause. The next simulated file arrives ten hours after that pause. A recorded download failure pauses comparisons immediately. We simulated a missed opening without a download attempt.

## Which warning comes next?

We used the [same 23 starting camps, eight autumn weeks and 96 archived forecasts](warning_design.md). Each initial decision starts on Monday for a stay beginning Tuesday. We held the dates, destination and scoring fixed. The regular schedule has seven follow-up checks for three days and eleven for five days. We removed one opening for each plan with a warning, then recorded only the first warning shown after that gap.

| Simulated plans | Three days | Five days |
|---|---:|---:|
| All starting camp and week combinations | 184 | 184 |
| Warning on regular schedule | 9 | 64 |
| Original warning strictly before the first affected hour | 9 | 62 |
| First warning on final check, no follow-up possible | 0 | 1 |
| **Warning with follow-up available** | **9** | **63** |
| Any warning at the very next check after the gap | 1 | 23 |
| **First later warning before original onset** | **2** | **39** |
| First later warning at or after original onset | 2 | 4 |
| No later warning before review | 5 | 20 |

The last three rows divide the plans with follow-up. The next-check row overlaps those rows. The clock comparison uses the start of the **original** interval, including for daytime tests. A check exactly at onset gives no advance notice. The longer stay monitored more dates, so comparing the warning counts alone would be misleading.

| Hours in the first later warning arriving before original onset | Three days | Five days |
|---|---:|---:|
| Same hours and test | 1 | 9 |
| Overlap with the original hours | 0 | 20 |
| Entirely different hours | 1 | 10 |

For example, in the [October 29 case](warning_study.md#a-warning-that-shifted-two-hours), the first alert covered 2–4 AM. After skipping that check, the next alert covered 4–6 AM. It came before 2 AM, yet concerned a different part of the morning. This example was already known from the earlier study.

The 39 five-day cases represent 34 distinct planned forecast points counted within weeks. The 63 eligible plans represent 53 such combinations. The two early three-day cases represent two points counted within weeks, out of seven. Weather is shared across dates, points and stay lengths. We keep the results descriptive. We have no evidence here that the interface changed decisions, prevented an unnecessary move or improved forecast accuracy.

## Reproduce the comparison

The [JavaScript replay](delay_study.js) uses the atlas planner. It confirms that reopening the retained issue cannot advance the saved check, that comparisons pause at age 24 hours unless the trip is already due for review, and that skipping earlier quiet checks leaves the first warning unchanged. The [Python driver](delay_study.py) checks all regular counts against the previous study and scans the raw hourly forecasts independently for the first subsequent trigger. The same forecast receipts and review rules apply throughout. No new requests or station observations enter this test.

Run the public checks from the project root.

```sh
python -S -m unittest discover -s research -p test_delay_study.py
node --test research/test_wind.js
```

With the [private replay inputs](warning_study.md) in place, use Python and Node to regenerate the counts or save a separate local record.

```sh
python -S research/delay_study.py --verify
python -S research/delay_study.py --csv
python -S research/delay_study.py --save
```

In the weekly file, `early` includes the three hour-overlap categories. `original_early` uses all originally warned plans. `next_check` counts warnings on the first available check regardless of notice. `censored` counts plans without a later check. Columns ending in `_cells` count unique planned forecast points within weeks. The `all` row sums the eight weeks. Counts come from modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
