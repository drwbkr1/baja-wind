# What was in the missing morning forecasts?

**One late update carried a wind warning.** The computer received it at 9:40 AM local time on December 29. For January 2 at the planned destination, Daytime comfort fell from 82 to 53. The warning would still have mattered after the morning check closed.

We replayed that case in a browser using the original forecasts and the actual receipt time. The atlas showed the warning on the update screen and kept the saved destination. The warning was still there when we reopened the file. In a second replay an update at 8:31 AM on December 30 left a projected gain of 13 comfortable hours after noon setup. We interrupted the download, resumed it and got the same forecast as in the original archive. These are simulated trips.

[Update a paused plan](operations.md#updating-a-paused-plan) · [Grouped data](summary/reconnect.csv) · [Python exercise](learning.md#107-when-was-the-forecast-actually-available)

## What could a camper have known by nine?

The [earlier study](daybreak.md) opened five-day plans at 8 AM at the starting camp. Within 100 km, ten of 29 moves had a usable update, four mornings lay beyond the archive and **15 had an expired file**. This study examines those 15. The equivalent count for the 200 km search was 23. We kept the original results intact.

| Morning at 100 km | Expired plans | What the computer received | Both checks passed in the later data |
|---|---:|---|---:|
| December 22 | 7 | Update after 9 AM | 5 |
| December 23 | 6 | Research copy recovered a week later | 6 |
| December 30 | 2 | Update before 9 AM | 2 |

Only the last two plans had a complete new file by 9 AM at both camps. They shared one forecast comparison. Even then, a traveler would have needed to receive and open the update in time. We have no observation of that step. A direct request from a phone might have succeeded earlier, failed or taken longer. No request was made at 8 AM in this test.

## What did the later forecasts say?

We read the wind and gusts in the latest full run eligible at 8 AM. We asked what its values imply about the original dates, while preserving when the data actually arrived. We checked for major deterioration at the saved destination first. If there was no warning we compared the expected gain after noon setup with the five-hour minimum and repeated the [Daytime checks](operations.md#morning-daytime-check) on complete daytime windows. We could examine the whole window retrospectively even if an hour had already passed when the file arrived.

| Evidence from the later files | 100 km | 200 km |
|---|---:|---:|
| Expired at 8 AM | 15 | 23 |
| Original archive, received later that day | 9 | 15 |
| Recovered separately after expiry | 6 | 8 |
| Distinct ordered routes | 7 | 11 |
| Distinct forecast runs | 3 | 5 |
| Distinct pairs of forecast points, clocks, dates and runs | 11 | 15 |
| Received by 9 AM at both camps | 2 | 3 |
| Major wind warning | 0 | 1 |
| Remaining comparisons | 15 | 22 |
| Still gained at least five hours | 15 | 22 |
| Passed hours and Daytime | 13 | 17 |
| Lost more than ten points on one date | 2 | 5 |
| Distinct weather comparisons behind those losses | 1 | 2 |

At 100 km two plans went from a projected 26 extra hours to 20. Both shared the same weather comparison. On the first date the destination scored **14.8 points worse** than staying. The other requirements still passed. A bad date relative to the starting camp is different from a major deterioration relative to the destination’s own saved forecast.

The searches overlap. Never sum them or treat these counts as independent estimates of failure rates. Every case had matching points and complete inputs. None sat exactly on the first 9 AM boundary at 8 AM at the origin. These results establish neither delivery reliability nor actual comfort. They give us a reason to keep an easy recovery path and preserve the warning check after 9 AM.

## Reproduce

- The [design](reconnect_design.md) fixed the expired subset and tests before counting the missing updates. The number of distinct weather comparisons behind ordinary shortfalls and timely receipts was added after inspecting the counts.
- In the [table](summary/reconnect.csv), `original` means an original receipt after 8 AM and `recovered` means the separate [historical archive](cache.md). `missing` as a column counts unavailable issues. `received_windows` groups the cases counted in `received_by_nine`. `at_cutoff` counts those that would lose a whole hour one minute later. `shortfall_windows` groups ordinary failures after warnings are removed. `daytime` is the number missing the distance-adjusted gain. Reasons can overlap.
- Run `python -S -m unittest discover -s research -p test_reconnect.py` from the project root. With local inputs use `python -S research/reconnect.py --verify` and add `--save` for a private report. The [Python analysis](reconnect.py) checks the prior cases and receipts against fixed digests. [Node](check_reconnect.js) independently finds local hours, verifies the latest eligible run and recomputes the scores, warnings, hours and failed checks. Historical grids never enter the operational forecast loader.
- With the local atlas, original December files, Chromium and Playwright Core run `node research/check_reconnect.js`. Requests are fulfilled offline from original responses. Browser receipt times are simulated at the completed file time. The two examples were chosen after the replay to exercise both outcomes.

Modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
