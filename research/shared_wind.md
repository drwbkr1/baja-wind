# What could a second tab miss?

**Four destinations changed across 288 five-day comparisons.** In 73 other cases a camper saving the old forecast would have had reason to review the wind even though the new forecast pointed to the same camp.

We found the problem by replaying two December 29 downloads with the atlas open twice. A failed update paused the first tab. The second still offered three picks and a Save button. It continued to show the older forecast after the retry succeeded, even after we brought that tab to the front.

[Open tabs now recheck shared weather](operations.md#using-more-than-one-tab). If you already saved a trip, the atlas checks its original hours and settings. A warning invites you to review it. The destination stays put.

[Study design](shared_wind_design.md) · [All 24 pairs](summary/shared_wind.csv) · [Python exercise](learning.md#82-would-the-other-tab-suggest-the-same-camp)

## Which forecasts could have overlapped?

The [December archive](cache.md) covers 25 expected campsite forecasts from December 17 at 12 UTC through December 29 at 12 UTC, 2026. We could compare nine pairs. Eleven pairs lacked at least one original file. Four newer files arrived after the earlier one expired.

For the nine pairs, we set both tab clocks to the actual time the newer file finished downloading. One tab still had the previous run. We compared five full days starting tomorrow from each of 32 possible origins. Both tabs used the same local dates, free alternatives within 100 km straight-line distance, either direction, either coast and default wind settings. We supplied no road distance or setup hour.

| Older preview | New watch | New stay | New move |
|---|---:|---:|---:|
| Watch | 72 | 0 | 0 |
| Stay | 0 | 202 | 2 |
| Move | 0 | 2 | 10 |

Each forecast suggested 12 moves. Only ten were shared, all to the same destination. A watch means there was no comparable alternative. For the original choice, 34 comparisons lost at least five forecast hours scoring 80 or higher during the day. Another 17 gained at least five. Those counts include all five dates at the original destination even when the newer preview picked a different camp.

## What if someone saved the older choice?

We separately simulated saving the older preview at that same moment and checking it with the new forecast. All 288 decisions kept their original plan. In 67 checks, the first warning came from two consecutive hours whose comfort scores each fell at least 30 points to below 40. In six, the first warning came from a drop in daily Daytime comfort of at least 20 points to below 60. The two-hour check also covers nights until review at 5 PM on the final date. A single warning can cover a small part of a five-day stay.

Some searches monitor the same forecast point. As a follow-up, we counted each combination of update, original destination grid point, local clock and five dates once. We found 69 warnings across 253 distinct windows. Those windows still share dates and weather.

These are simulated previews using the original computer receipt times. They tell us what could differ between forecasts. We did not observe browser use, actual travel, weather at the camps or whether a warning would have helped. The comparison leaves the alert thresholds and the winter evaluation unchanged.

## Opening a replacement file

Opening a newer offline file exposed a second way to save an outdated preview. The new file had fresh wind embedded in the page, so there was no browser download to alert an older tab. We reproduced the late save in two offline Chromium tabs pointing to the same local filename.

For an exploratory check we selected the December 30, 2026 files after observing the problem. We set both clocks to 19:03:58 UTC, when the 12 UTC run finished downloading. The midnight run was still usable. With the same five-day search rules, the older run suggested three moves across 32 starts. The new run withdrew two moves and pointed the third to a different destination. Four **other** searches kept the same destination but triggered a wind warning. The 32 searches covered 27 distinct original forecast windows. [December 30 counts](summary/file_update.csv) are separate from the 288 comparisons above.

For each of the nine original pairs and this additional pair, we also simulated opening both files at the newer receipt time. The older tab paused all 320 attempts to issue a plan and left existing decisions intact. These are software checks. They do not measure how often someone has two files open, when a traveler first saw an update or which forecast proved more accurate.

## Reproduce

From the project root, run the public checks with Python and Node.

```sh
python -S -m unittest discover -s research -p test_shared_wind.py
node --test research/test_browser_weather.js
```

With the private original files, run `python research/shared_wind.py --verify --save`. The [replay](shared_wind.js) simulates a missing wind value and a successful retry for each pair. It tests two clients sharing storage against the full forecast, both batch timestamps and all hourly series. It checks agreement on each issued plan. [Python](shared_wind.py) independently reconstructs calendar dates, alternatives, drive choices, comfortable hours and warnings. The detailed record stays private. The public table counts each pair under the newer initialization. Use the first row for totals or sum the overlapping pairs once.

With a matching atlas and Playwright Core, `node research/check_browser_weather.js` also opens isolated offline tabs of the local file. It tests delayed notification at Save, a failed download, successful recovery, a saved plan with a warning and direct updates. All requests receive local test responses.

Run `python research/shared_wind.py --transfer --verify` for the separate December 30 example. Add `--save` to preserve the detailed rows and input digests privately. Run `node research/check_file_update.js` to replace a temporary local HTML file using two archived runs and test a delayed Save, a saved plan, reopening an older file, the map view and recovery through a simulated download. This checks Chromium with shared file storage at four viewport widths. Other file viewers and the travel device still need direct checks.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted units, calculated comfort scores and compared simulated travel decisions.
