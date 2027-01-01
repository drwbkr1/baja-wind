# Is waiting for calmer wind worth it?

**If we could start at 9 AM, waiting for the lowest forecast peak cost two or three successful outings. If we could only start at noon, it gained two.** Those are results from two weeks at six weather stations. Neither timing rule earned a place in the live planner.

Try **Menu → Wind research → Outing times** in the atlas or open [the standalone comparison](margin_view.html) locally. Switch **Ready by** to noon. Then select **Last shared start**. A simpler choice gained more outings that afternoon, at the cost of much more waiting.

[Design](shared_margin_design.md) · [Start choices](summary/shared_margin_choices.csv) · [Repeated misses](summary/shared_margin_events.csv) · [Margin groups](summary/shared_margin_bands.csv) · [Probability errors](summary/shared_margin_risk.csv) · [Python exercise](learning.md#169-why-can-the-net-change-be-a-range)

## Compare the same outings

The Monday and day-of forecasts had to allow the same three-hour start. All six hourly speed estimates had to be at most 9 mph. The **margin** is 9 mph minus the highest of those six speeds. The calmest choice maximizes that margin. We broke ties in favor of the earlier time. For the day-of comparison we ranked those same shared times by the peak in the newer forecast alone.

We checked the same choices as in the [first station analysis](shared_start.md), once per station and date. Each outing required 18 scheduled ten-minute wind reports at or below 9 mph. An exceedance ruled it out. Otherwise missing reports left it unresolved. All choices finished by 5 PM local time.

| Ready by | Choice | Met limit | Exceeded | Unknown | Delays | Hours waited in total | Change in successes vs. first |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 9 AM | First shared start | 26 | 13 | 5 | 0 | 0 | 0 |
| 9 AM | Calmest across both runs | 24 | 16 | 4 | 13 | 46 | −3 to −2 |
| 9 AM | Calmest in day-of run | 25 | 16 | 3 | 15 | 55 | −3 to −1 |
| 9 AM | Last shared start | 24 | 19 | 1 | 40 | 170 | −6 to −2 |
| Noon | First shared start | 15 | 17 | 0 | 0 | 0 | 0 |
| Noon | Calmest across both runs | 17 | 15 | 0 | 10 | 19 | +2 |
| Noon | Calmest in day-of run | 17 | 15 | 0 | 11 | 21 | +2 |
| Noon | Last shared start | 20 | 12 | 0 | 31 | 62 | +5 |

Each setup compares the same 60 station-days from December 1–5 and 8–12, 2026. Sixteen lacked a shared start from 9 AM and 28 lacked one from noon. We kept these abstentions in the public table. The two setup scenarios reuse dates and differ in which days have an offer. The difference between them cannot determine the best time to arrive.

**Why a range?** In the 13 morning changes under the two-run rule, one rescued an outing, four lost one, seven tied and one changed an unresolved outing to a success. That last change either gained one or did nothing. Missing readings for choices that stayed the same cancel exactly. The intervals in this report cover missing data only.

Three of the four confirmed losses were at Todos Santos. The lone confirmed gain was at San Felipe. At noon the last shared start gained six and lost one, with the loss at Todos Santos. Across the earlier three weeks, the two-run rule broke even from 9 AM and gained three from noon. Taking the last option gained seven to eight from noon but cost up to one from 9 AM. Repeated station patterns and time of day deserve more study before changing anyone’s schedule.

## Were the misses local or widespread?

Both patterns appeared together. The counts below use the first shared start in the two main weeks. A repeat means the station had a failed choice in both issue weeks. A same-minute match requires another station to exceed 9 mph in its selected window in the same scheduled UTC minute.

| Ready by | Failures | At repeat stations | Also failed elsewhere that date | Same minute elsewhere | Both repeat and same minute |
| --- | ---: | ---: | ---: | ---: | ---: |
| 9 AM | 13 | 11 | 10 | 9 | 9 |
| Noon | 17 | 16 | 11 | 7 | 6 |

Four dates in each scenario had failures at multiple stations. The nine morning failures with a simultaneous excess all involved repeat stations. These overlapping counts are observations of timing. They cannot tell us whether the stations shared a weather system, a model error or similar exposure. Without a matching report at another station, local causes remain unproven.

## Can the margin predict failure elsewhere?

We tried to predict failure of the **first** shared start. With starts from 9 AM, only five of the 44 offers had less than 1 mph of margin across both forecasts. Three failed, one worked and one was unresolved. The other 39 still had ten failures, 25 successes and four unresolved choices.

We fit simple rates separately for each setup using only November 10–14, 17–21 and 24–28. To predict for northern stations we used earlier southern station outcomes and vice versa. We also tried all five other stations and, for a separate local reference, the target station’s own earlier observations.

| Earlier data used | Predictor | 9 AM error | Noon error |
| --- | --- | ---: | ---: |
| Opposite sector | Failure rate | 0.2961 | 0.3330 |
| Opposite sector | Margin across both runs | 0.2993 | 0.3157 |
| Opposite sector | Day-of margin | 0.2906 | 0.3206 |
| All five other stations | Failure rate | 0.2563 | 0.2903 |
| All five other stations | Margin across both runs | 0.2582 | 0.2768 |
| All five other stations | Day-of margin | 0.2499 | 0.2806 |
| Target station | Its own failure rate | 0.2204 | 0.1737 |

The table shows mean squared probability error (Brier score) on 39 resolved offers from 9 AM and 32 from noon. Lower is better. We added one failure and one success to each baseline. For each margin predictor we split the training offers at 1 mph and shrank the group rate toward its baseline using five equivalent offers. One morning day-of prediction lacked a matching group in the other sector and used the baseline.

Across all 44 morning offers, allowing each unknown outcome to go either way for both predictions together, the two-run margin increased opposite-sector error by 0.0021 to 0.0050. The day-of margin reduced it by 0.0034 to 0.0054. At noon both margin predictors reduced error in each of the two weeks. **Better estimates of failure for a fixed start did not reliably identify a better time to go.**

Local history had the lowest pooled error for both setups. It had access to the station’s own earlier reports. In the morning it did worse than the opposite-sector baseline at Todos Santos. A new campsite seldom has this history. We cannot infer that applying a neighboring station’s rate would reproduce the benefit.

## Scope and reproducibility

This exploratory follow-up used familiar historical IFS runs and station weeks. The forecasts were downloaded retrospectively. Reports describe sustained wind at station locations. Gusts, campsite shelter, driving and campsite comfort were outside the test. Individual dates share weather, and station reports may have informed the forecast system. No winter outcomes were used.

The [analysis](shared_margin.py) verifies the original selections, freezes the new starts before matching, estimates probabilities from earlier reports, then checks those estimates before joining the later outcomes. It reproduces the previous table and all original outcomes. A second calculation from raw timestamps and speeds matched 1,200 choices, 532 probability estimates, recurrence counts and the bounds across all assignments of unknown results.

In the tables, choose `issue=all` and `station=all` for totals. Other rows split the same data by week or by station. `extension` denotes the two main weeks. `development` denotes the three earlier weeks. In the risk table, `low` and `high` refer to the difference from the stated reference averaged over all offers. A negative number favors the candidate. The Brier columns use resolved offers only.

Run `python -S research/margin_view.py` and `python -S -m unittest discover -s research -p test_shared_margin.py` on the public checkout. With the original offline pilot, terrain and station forecasts plus Node, run `python -S research/shared_margin.py --verify`. Add `--save` to retain the private report. With a built atlas and Playwright Core, run `node research/check_margin_view.js` to compare all 114 displayed choices to the public tables.

Modified ECMWF IFS via Open-Meteo Single Runs, CC BY 4.0. We converted speeds and compared three-hour choices. Station reports from SMN, CONAGUA SIVEA. [Source links and data credits](start_update.md#reproduce-the-comparison).
