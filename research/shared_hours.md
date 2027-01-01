# Do the same hours still favor moving?

**Stage 147 · January 1, 2027 UTC · Exploratory forecast comparison**

On the most repeated two-day route, eight proposals had a usable next forecast. **All eight gained enough comfortable time in both forecasts with setup at 9 AM. Six did at noon and three at 3 PM.** The comparison holds both camps and dates fixed. It describes how forecasts changed. We have no measured wind at these van positions or evidence that making these drives would have improved the trip.

[Atlas instructions](operations.md#did-the-previous-forecast-agree) · [Python exercise](learning.md#147-do-the-same-hours-still-favor-moving) · [Design](shared_hours_design.md)

## A repeated route

The [entrance study](entrance_pairs.md) identified nine proposals for the same two camps, including seven in one direction and two in the reverse direction. The nine forecasts covered six departure dates and ten target dates in three stretches of consecutive days. Repeated weather and shared dates limit how far these results generalize. The route was selected for frequent missing road matches. Both locations remain approximate.

One proposal came from the final forecast in the archive. The other eight had an update by 9 AM at both camps on the day of the drive. In five cases the update arrived after local midnight at one or both camps. The daytime hours were still ahead. Part of the night had already passed, leaving **three** comparisons with complete days for all the relocation tests.

| Setup on first day | Comparable updates | Enough extra hours initially | Enough in both | Same favorable hours in those passes | Passed all move tests twice with complete days |
|---|---:|---:|---:|---:|---:|
| 9 AM | 8 | 8 | 8 | 0 of 8 | 3 of 3 |
| Noon | 8 | 7 | 6 | 1 of 6 | 3 of 3 |
| 3 PM | 8 | 6 | 3 | 1 of 3 | 1 of 3 |

The first three numeric columns use the same eight comparisons. At noon, one already fell short on setup time in the initial forecast and one more fell short after the update. At 3 PM, two initially fell short and three more fell short at the update. Travel times are examples. All tests use direct distance. Longer roads, access and overnight permission remain separate checks.

**Do the gains depend on one date?** Among all nine initial proposals, eight passed at noon. Two of the eight had favorable hours on just one day. Seven of the eight would fall short if all the favorable hours on their strongest day disappeared and lost hours remained unchanged. This stress test deliberately removes a whole day's gains. It is not an estimated likelihood.

## Why show the actual hours?

A favorable hour scores at least 80 at the destination and below 80 at the current camp. Compare each camp's own local clock. Drop hours before setup at the destination on the drive date. A comfortable hour available only if staying is a loss. Net gain is favorable hours minus losses. A move needs at least one net hour per day on average, alongside the other [wind and travel requirements](operations.md#stable-relocation-plans).

**Before a decision**, the atlas compares the previous forecast with the current one. Among the eight repeated-route proposals above that passed at noon, six had a comparable previous forecast. Four passed all direct-distance tests in both. Of their 23 current favorable hours, 17 also appeared in the previous forecast. The sets of hours changed in all four. Each listed window in **Comfortable only if you move** is present in both forecasts.

**After a proposal**, we used the next scheduled forecast to see what persisted. At noon the seven original passes with comparable updates had 38 favorable hours. The next forecast kept 29 of them, dropped nine and added three different hours. Five of the six cases that still gained enough time had different favorable hours. In one, even the net total stayed the same. A repeated total can conceal a shift in timing.

## Other drives at noon

| Search | Updates with daytime coverage | Initially enough hours | Enough in both | Changed hours among passes | Full passes among initial passes with full updates |
|---|---:|---:|---:|---:|---:|
| Repeated two-day route | 8 | 7 | 6 | 5 of 6 | 3 of 3 |
| Other two-day proposals | 27 | 24 | 21 | 13 of 21 | 9 of 11 |
| All five-day proposals | 21 | 21 | 21 | 21 of 21 | 9 of 14 |

The five-day counts reproduce the [earlier hour comparison](gain_hours.md). All 21 kept enough time, but five of the 14 full updates fell short on a different requirement. The other seven could only answer the hours question. No new decision rule or automatic alert follows from this comparison.

## Checks and limits

[Coverage](summary/shared_dates.csv) · [At preview](summary/shared_preview.csv) · [At next update](summary/shared_followup.csv) · [Python](shared_hours.py) · [JavaScript](check_shared_hours.js)

Use the original 20 received issues across 29 scheduled starts. Each of 32 eligible origins searches for free camps within 100 km, either direction and both coasts, starting the next local day. Repeat the original selection and entrance counts. Keep the chosen drive even if a different camp later ranks first. Match model points, local dates and hourly slots. Leave gaps intact. Comparisons with the previous issue are separate from forward checks. The atlas never reads a future issue when displaying a preview.

- In the coverage table, `starts` counts distinct first travel dates. `dates` counts the union of target dates. `blocks` counts uninterrupted calendar stretches. `more` and `reverse` give the direction counts for the one-route group. `end` means no scheduled follow-up within this archive. `missing` means the scheduled slot was empty. We exclude late receipts, changed grid points and wind warnings from the hour comparison.
- In the preview table, `passes` counts all original passes at the listed setup. `prior` counts those with a comparable previous forecast. `both` requires all direct-distance tests in both. `current_hours` and `overlap` refer only to these joint passes. `identical` requires exactly the same favorable hours in both forecasts.
- In the follow-up table, `passes` counts only initial passes with usable updates. `retained` counts those still gaining enough hours. `changed` and `same_net_changed` are subsets of retained cases. `full` counts the initial passes with full-day updates. `full_pass` counts those still passing all requirements. Hour totals count repeated proposals separately. Do not pool durations or setup times.

[The display](shared_hours.js) checks the exact local hours against both planner totals. Python recomputes unrounded scores from hourly wind and gusts, then compares sets of date and hour pairs for all nine setup choices with the planner and saved-drive review. The first two checks use public files. The replay needs the private archive and Node. The browser check also needs a built atlas, Playwright Core and Chromium.

```sh
python -S -m unittest discover -s research -p test_shared_hours.py
node --test research/test_shared_hours.js
python -S research/shared_hours.py --verify
node research/check_shared_hours.js
```
