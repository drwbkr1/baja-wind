# Can a strong five-day average hide a windy day?

**Yes. In 57 of 186 simulated free beach searches where the first pick displayed 80 or higher, a whole daytime stayed below 80.** Even without rounding, 51 of those picks averaged at least 80. A traveler who wants five days outdoors can now see which days deserve a closer look before choosing a camp.

One camp in the December 31 forecast illustrated the problem. The five-day Daytime score was 79. The daily scores were **3, 93, 100, 100 and 98**. The first day had no hours at 80 and the other four each had eight. The new [gust shortcut](operations.md#days-below-80) opened the first day's peak at 1 PM local time. This example prompted the study and falls outside its forecast archive.

## What the first card showed

We ran each search at the time its forecast arrived. We took the first Daytime pick within 100 km straight-line distance of each of 32 eligible camps, including the center if it qualified. The five dates began the next local day. We used the usual rankings, ties and default preferences. Each flagged date had **all eight hourly scores below 80**, starting at 9 AM through 4 PM local time. A single unrounded score of 80 clears the date.

| Search | Empty | First picks | With a flagged date | With two or more | First flag after day one | Flagged among picks displaying 80+ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Free beach camps | 108 | 468 | 311 | 142 | 252 | 57 / 186 |
| All eligible camps | 0 | 576 | 343 | 144 | 274 | 75 / 281 |

The 311 flagged free beach picks came from just eight forecast points across 18 issues. Nearby searches can return the same camp, and several camps can share one forecast. The two rows also overlap. These are [search counts](summary/low_days.csv), so 57 / 186 describes this set of searches. It cannot estimate the odds for a future trip.

## Did the next forecast agree?

We froze the original choices, then counted each combination of original forecast issue, returned point and target daytime once per search type. Duplicate keys had to agree on wind speed, gust and direction for all eight hours. This reduced 530 flagged free beach dates to **168 distinct comparisons**. We kept the original place and hours even if the leading camp later changed.

Only the next scheduled 12-hour issue could qualify. It had to use the same point and arrive after the original receipt but before 9 AM at the camp on the date in question. For later dates that can be after the stay begins. Of the 168 flagged dates, seven fell beyond the last available issue, 16 lacked the next forecast, and six updates came too late. We never substituted a later issue.

| Best hour in the original forecast | Free beach dates flagged on update | All camp dates flagged on update |
| --- | ---: | ---: |
| Below 80 | 125 / 139 | 146 / 168 |
| ↳ Below 75 | 117 / 125 | 136 / 149 |
| ↳ 75 to just below 80 | 8 / 14 | 10 / 19 |
| At least 80 | 15 / 394 | 23 / 577 |

Each denominator counts dates with a timely match. The indented rows divide the first row. The last row counts **new** flags. [Full follow-up table](summary/low_days_follow.csv) includes missing updates and the number of original issues and points contributing timely matches.

Near the cutoff, six of 14 flags disappeared. Even the 139 matched free beach flags cover only eight points and 15 original issues. Weather systems and dates repeat across runs. This measures agreement between forecasts. It gives no direct evidence of actual wind, comfort or the value of moving. The atlas leaves rankings, saved decisions and relocation thresholds alone.

## Reproduce the comparison

The [design](low_days_design.md) uses the [stay replay](stay_design.md) with 62 camps and 27 scheduled IFS issues from December 17 at 12 UTC through December 30 at 12 UTC, 2026. Eighteen issues were available and nine were missing. We have used this archive in earlier development studies. We used no station observations, reserved outcomes or personal trip records.

- With public files, run `python -S -m unittest discover -s research -p test_low_days.py` and `node --test research/test_wind.js`. The [Python exercise](learning.md#111-can-a-strong-average-hide-a-windy-day) uses the published counts.
- With the original private inputs and Node available, run `python -S research/low_days.py --verify`. The [Python replay](low_days.py) checks the input fingerprints, reconstructs the rankings and compares each pick, displayed score, flagged date and peak gust hour against the [atlas functions](check_low_days.js). It verifies the original choices before checking follow-up forecasts. Add `--save` to retain the private comparison under `data/experiments/low-days-v1`.
- With the local atlas built and Playwright configured, run `node research/check_low_days.js` for the offline browser checks.

Modified ECMWF IFS forecasts via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
