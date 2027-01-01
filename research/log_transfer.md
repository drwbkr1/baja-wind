# Moving a wind log to another device

**Stage 152 · January 1, 2027 UTC · Compatibility test**

[Restore check-ins](operations.md#restore-wind-check-ins) reads private wind logs on the device. We tested eight earlier versions of the log with synthetic entries. **Every version preserved the original fields, including absent measurements and forecasts.** The public [results](summary/log_transfer.csv) contain aggregate counts for each version.

## Why keep two reports from the same hour?

Suppose you check in at 11:30, then record a ten-minute average ending at 11:45 and save again at 11:47. The first entry represents your initial impression. The second has the meter reading. Collapsing by camp and hour during restore would lose one of them.

In the Stage 151 scenario, there were 56 distinct entries in the full file. An overlapping export added 28 more copies. Fourteen entries were already saved. The preview identified **42 missing entries**. Restoring them left 56 unique reports in either file order. Repeating the transfer added zero.

For each version supporting a meter, keeping only the first impression would have lost all 28 measurements in this example. The [Python summary](checkins.py) separately selects first impressions by save hour and first meter readings by observation hour. It retained all 28 of each. Twelve of the 28 averages had a matching forecast and fit within the check-in hour. These counts reflect the schedule we constructed. They cannot predict how frequently a real traveler will have a forecast or a meter.

## Checks across versions

| Public revision | Capability at that revision | Distinct reports | Already saved | Added | Meter readings |
|---|---|---:|---:|---:|---:|
| `f3aae95` | Listed camps | 28 | 7 | 21 | 0 |
| `073973f` | Superseded atlas handling | 28 | 7 | 21 | 0 |
| `04df79e` | Private camp pins | 56 | 14 | 42 | 0 |
| `349757d` | Meter readings | 56 | 14 | 42 | 28 |
| `5c99e39` | Reading times | 56 | 14 | 42 | 28 |
| `4ee7f4e` | Network timing | 56 | 14 | 42 | 28 |
| `25b1d74` | Check-in reason | 56 | 14 | 42 | 28 |
| `c70e85d` | Meter exposure and retry | 56 | 14 | 42 | 28 |

Each row is a separate test with its own fresh store. The [design](log_transfer_design.md) checks the repeated 1 AM hour in the north, two active forecasts, an adjacent earlier run, missing weather, a failed update, a late receipt and a conflict. Identical copies were grouped by ID and content. We tested conflicting versions separately, including a conflict inside the selected files and one with a stored entry. Neither was written.

In a separate offline browser test, we moved reports between fresh profiles with different device time zones. We included an export of a private pin reading saved only in the first tab. A simulated storage failure stopped the transfer after one entry. Repeating it added the two remaining entries. We checked the saved trip and map state and confirmed that the destination had no new pin. The old pin name and position identifier remain part of the historical report.

A further browser check used the 62 locations in the installed atlas. We restored and re-exported 186 simulated entries, including 62 time-matched meter averages and 62 reports without wind. We compared every record with its source and verified the totals independently in Python. The local forecasts and reports remain private.

## Reproduce

- Run `node --test research/test_wind_log.js` to check validation, repeated fields, matching copies, interrupted writes, duplicate IDs and concurrent changes. The tests need no personal data.
- In a Git checkout containing all eight revisions, run `python -S research/log_transfer.py --verify`. The [driver](log_transfer.py) reads only the pinned public wind and log modules from Git into temporary folders. The [Node replay](log_transfer.js) uses those versions to create the earlier entries, then restores them with the current implementation. Python rechecks clocks, forecast fields, exposure coverage, scores, duplicate handling and report selection against the saved counts. No network access, checkout change or user log is needed.
- With a current private atlas, Playwright Core and Chromium, run `node research/check_log_restore.js` for the browser transfer. It uses disposable profiles at 320, 390, 768 and 1366 pixels. The tests cannot establish retention after a device clears browser storage. Keep the original files.

Validation checks the structure and consistency of the exports. It cannot verify who made a record or whether a reading really occurred. Wind log restoration has no effect on campsite or water verification, pin photos, saved decisions, comfort thresholds or the winter evaluation.
