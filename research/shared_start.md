# How often did two forecasts miss the same wind?

**Two runs of the same forecast model can agree and still miss local wind.** In the two main weeks, both runs offered a three-hour start on 44 of 60 station-days. At the earliest shared time, 26 outings met the sustained wind limit, 13 exceeded it and five had insufficient readings. The station evidence gives a reason to treat **Both** in the atlas as a scheduling aid. It does not establish the odds of calm at a campsite.

[Design](shared_start_design.md) · [Counts by week and station](summary/shared_start.csv) · [Python exercise](learning.md#168-what-does-agreement-buy-us)

## What did agreement change?

We compared four ways to choose one three-hour outing on the same six stations and ten dates. **Fixed** always starts at the first allowed hour, regardless of forecast. **Monday** and **Day-of** use the earliest qualifying time in one forecast. **Both** uses the earliest time the two forecasts share. When there is no qualifying time, the rule offers no outing.

| Earliest start | Choice | Offered | Met limit | Exceeded | Unknown | No outing |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 9 AM | Fixed | 60 | 29 | 26 | 5 | 0 |
| 9 AM | Monday | 47 | 26 | 16 | 5 | 13 |
| 9 AM | Day-of | 46 | 27 | 14 | 5 | 14 |
| 9 AM | Both | 44 | 26 | 13 | 5 | 16 |
| Noon | Fixed | 60 | 20 | 40 | 0 | 0 |
| Noon | Monday | 42 | 19 | 23 | 0 | 18 |
| Noon | Day-of | 34 | 15 | 19 | 0 | 26 |
| Noon | Both | 32 | 15 | 17 | 0 | 28 |

With starts from **9 AM**, agreement kept the day-of choice on 58 of 60 dates, including dates when neither rule offered an outing. It removed two choices. One would have worked and the other exceeded the limit. All five unknowns concerned the same selections for both rules, so they cancel in the difference. Always going out at 9 AM gave two more confirmed successes than the day-of rule and 12 more failures.

From **noon**, agreement withdrew two choices that failed and shifted one time without changing its outcome. In six of the 17 failed outings, another start supported by both forecasts would have met the limit. We can identify those six only in hindsight. Nine AM and noon reuse the same dates.

## Did the finding repeat?

Each Monday issue covers Tuesday through Saturday at six stations. The last column compares successful outings under **Both** with **Day-of** on the same 30 station-days, including days with no outing. These rows use starts from 9 AM.

| Monday issue in 2026 | Period | Offered by both | Met limit | Exceeded | Unknown | Change in successes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Nov 30 | Main | 21 | 11 | 7 | 3 | −1 |
| Dec 7 | Main | 23 | 15 | 6 | 2 | 0 |
| Nov 9 | Earlier | 27 | 17 | 10 | 0 | +1 |
| Nov 16 | Earlier | 20 | 10 | 10 | 0 | −2 |
| Nov 23 | Earlier | 20 | 11 | 9 | 0 | −2 to 0 |

Across the three earlier weeks, agreement cost between one and three successes from 9 AM and five from noon. The range allows each changed choice with incomplete evidence to succeed or fail. It describes missing reports only. These few weeks share weather across sites and cannot settle how much trust to put in agreement elsewhere.

The main morning failures occurred at five stations. Todos Santos accounted for five of the 13. All five unresolved morning choices were at La Paz. From noon, eight of the 17 failures were at Todos Santos. A gap in reporting and a station with repeated windy periods can each affect the pooled totals. Station exposure, observation averaging, timestamp conventions and possible use of station data by the forecasting system limit interpretation.

## What counts as an outing?

We used the [historical station inputs](start_update.md#reproduce-the-comparison) from the earlier two-hour comparison. This time we matched three-hour starts to the earliest choice in each set, without favoring the longest stretch. Every hourly forecast speed had to be at most 9 mph. Starts were on the hour through 2 PM, finishing by 5 PM local time. Both IFS issues began at 00 UTC, one on Monday and one on the outing date. These are retrospective downloads. The study assumes access to each issue.

Each outing needs 18 scheduled ten-minute wind reports. One valid speed above 9 mph establishes a failure. Otherwise any missing or ambiguous reading leaves it unresolved. We counted sustained wind only. Reports may miss brief changes. The [atlas comparison](outing_update.md) also scores gusts, uses campsite forecast points and follows a different update schedule. The two studies have different samples and answer different questions.

## Reproduction

The [script](shared_start.py) checks the historical inputs and the local clocks against the atlas. It verifies a digest of all selections for 150 station-days at two setup times before linking scheduled reports. A separate recount from the raw time series matched all 1,200 rule choices and their outcomes, including alternative times. No new data were fetched and the winter evaluation stayed closed.

Run `python -S -m unittest discover -s research -p test_shared_start.py` for the public examples and aggregate checks. With the original local forecast and station files and Node installed, run `python -S research/shared_start.py --verify`. Add `--save` to retain the detailed report privately.

In the public CSV, filter on `issue=all` and `station=all` for totals. The main period is `extension`, the earlier period is `development` and the day-of rule is `latest`. The other rows split the totals by week or by station. Never add those margins together. `incomplete_failure` is a subset of failures. `other_success` and `other_shared_success` count failed starts with another successful time, across all allowed hours and the shared offers respectively. `low` and `high` bound the change in successful outings relative to the day-of rule. For unresolved cases, a rule offering no outing contributes zero.

Modified ECMWF IFS via Open-Meteo Single Runs, CC BY 4.0. We aligned hours, converted units and compared choices. Station reports from SMN, CONAGUA SIVEA. [Data credits and original source links](start_update.md#reproduce-the-comparison).
