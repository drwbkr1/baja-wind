# What a retry preserves

**Stage 151 · January 1, 2027 UTC · Offline storage replay**

Suppose you read the meter at 11:45 AM, tap Save at 11:47 and see a storage warning. You free up space and come back at 12:02. **Retry save** keeps the 11:45 measurement, your 11:47 impression and the forecast available before 11 AM, if one qualified. Entering a new impression at 12:02 would compare it with the noon forecast. Reloading before recovery loses the tab copy.

[Recovery steps](operations.md#recover-an-unsaved-check-in) · [Python exercise](learning.md#151-what-changes-when-you-save-again) · [Design](log_recovery_design.md) · [Counts](summary/log_recovery.csv)

## An interrupted save

The browser keeps the serialized report in the tab if a write cannot be confirmed. It can export those entries separately, even when the browser still refuses writes. A retry uses the same ID and bytes and checks the stored text before clearing each temporary copy. It leaves different data under the same key untouched. The first report and first meter reading per location and hour still count separately. A retry cannot add a second reading, refresh an old forecast or fill in missing weather.

The check-in also records two different situations. You might sit in the lee of the van while the meter samples open ground. **Shelter where you are** describes the impression. **Shelter at the meter** describes the measurement. It is optional and starts blank. A skipped answer or older entry leaves the meter exposure unknown even when personal shelter is known. Exposure is a field description. It does not calibrate the sensor, verify a campsite or establish comparability with 10 m model wind.

## What changed in the replay?

All **11,264 simulated writes** recovered the exact original record, including those without a qualifying forecast. The test covered 32 eligible camps, 88 daytime hours per camp, two measurement minutes and two retry delays. It used the [same fixed December archive](checkin_coverage.md) as the earlier timing study. We assumed the atlas opened each complete file immediately. The reports, reasons for checking in, shelter, meter values, storage failures and delays were simulated.

For comparison, we also calculated which forecast a **new** impression would receive if entered at recovery. It has its own time and no meter. At a 90-minute delay, both meter schedules gave the same counts. Here is one schedule, ending at 40 minutes past the hour.

| Availability across 88 hours per state | Northern state | Southern state |
|---|---:|---:|
| Forecast both times | 50 | 50 |
| Only at the original save | 4 | 4 |
| Only at recovery | 3 | 4 |
| Neither | 31 | 30 |
| Of the 50 paired hours, different model run | 10 | 10 |
| Of the 50 paired hours, replacement downloaded after measurement | 6 | 6 |

Every one of those 50 pairs used a different **target hour**, even when the forecast came from the same run. Each hour covered 15 northern and 17 southern camps. A new entry crossed the 80-point score cutoff in **107 of 750** paired northern camp-hours and **146 of 850** southern ones. The cutoff describes an hourly forecast band. A crossing does not demonstrate that the wind changed by that amount at camp.

At a 15-minute delay, an average ending at 40 minutes past the hour and saved two minutes later stayed in the same hour on re-entry. None of the paired scores changed bands. An average ending at 45 minutes past led to re-entry two minutes into the next hour. The band then changed in **65 of 780** northern and **87 of 884** southern comparisons. Use the meter guide to align the measurement with the network you intend to study. Once saved, a retry preserves the evidence at either minute.

## Scope and reproduction

- The [browser replay](log_recovery.js) forces the first write to fail, reads the backup, advances the clock and verifies byte equality after recovery and a fresh read. The [Python verifier](log_recovery.py) rejects mismatched exports, checks the scheduled measurement window and compares each matched forecast with the original series, including clock, grid, wind, direction, gust and score. A second calculation from the compressed response batches reproduced every aggregate.
- The [table](summary/log_recovery.csv) counts shared hours once per state for each minute and delay. The four availability columns partition 88 hours. The next three count subsets of hours with forecasts both times. Only the recovered records, paired comparisons and score changes repeat by camp. Camps can share forecast grid cells and weather. The same hours recur across schedules and states. These totals measure the consequences of replacing a record, with no estimate of actual data loss or forecast skill.
- In a public checkout run `node --test research/test_wind_log.js`, `python -S -m unittest discover -s research -p test_checkins.py` and `python -S -m unittest discover -s research -p test_log_recovery.py`. With the original December snapshots and frozen roster, run `python -S research/log_recovery.py --verify`. Use `--save` to create the aggregate file if it is absent. The simulated records stay in memory.
- With the private atlas and Playwright Core, run `node research/check_wind_log.js` and `node research/check_meter.js`. These use temporary offline Chromium profiles. Tests include blocked writes, partial recovery, pins without wind, a later failed forecast, export, reload and a saved plan. They cannot guarantee retention across devices, browser shutdown or data clearing.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We matched archived issues by receipt and valid time and calculated wind score bands. Only aggregate results are public.
