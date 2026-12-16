# What happens after a saved wind warning?

**December 16, 2026 UTC · Exploratory replay of historical forecasts**

A forecast can ease for the hours that first prompted a review and worsen for a different part of the same stay. Open **Review plan** to see the [first additional period](operations.md#reading-a-wind-warning) that meets the existing tests. The atlas keeps the original warning, destination and dates. It makes no new recommendation.

![For the same Thursday, the first update put 2–4 AM below the comfort threshold. A later forecast moved the qualifying pair to 4–6 AM.](summary/warning.svg)

[Study design](warning_design.md) · [Plans](summary/warning_plans.csv) · [Follow-up checks](summary/warning_checks.csv) · [Worked example](summary/warning_example.csv) · [Python exercise](learning.md#49-what-can-a-two-hour-average-hide)

## A warning that shifted two hours

In one simulated three-day stay, the first update shifted the 2–4 AM average on Thursday, October 29, from 71.4 to 34.9. Both hours dropped by at least 30 points and ended below 40. Neither hour from 4 to 6 AM met that test.

At the check 60 hours after saving, neither original hour still qualified. Both hours from 4 to 6 AM now did. Their average fell from 97.3 in the saved forecast to 31.0. Comparing only the original pair would miss this change.

This example was selected after replaying the three-day plans. It is the only case in that replay with a separate qualifying window when the original test was no longer met and both original hours were still ahead. We saw it in one update. It tells us nothing about what wind the campers would have experienced.

## How often did another period matter?

The unit is one starting camp in one week with one fixed stay length. We compare the same planned camp and dates at each opening. The main count requires another qualifying window at a check where the original one either **no longer meets its test** or **has entirely passed**.

| Plan count | Three days | Five days |
|---|---:|---:|
| All simulated plans | 184 | 184 |
| At least one warning | 9 | 64 |
| Warning and a later check | 9 | 63 |
| Original warning below threshold or elapsed on at least one later check | 9 | 58 |
| Additional hours on such a check | **1** | **24** |
| Distinct planned forecast points by week for those cases | 1 | 21 |
| Found on the very next check alone | 0 | 9 |

For **24 of the 63** five-day plans with follow-up, the first window alone would have missed additional hours at some point after it eased or passed. A single check just after the first alert would have identified nine. The 24 plans spanned seven weeks, with ten concentrated in the week of October 12.

We looked further after seeing the larger count for five days. The [five-day context table](summary/warning_context.csv) gives three cautions about this result.

- In 13 of the 24 plans, at least one displayed interval was completely separate from the original hours. In the other 11, the additional coverage always overlapped the first window on these checks. Seven of the 13 showed a qualifying interval after the original one had passed completely.
- Fourteen were stays and ten were watches without a qualifying alternative to compare. Only eight of the 184 five-day plans initially favored moving. Two of those had a warning and neither produced this result. We cannot infer an effect on trips taken.
- Of 64 first warnings on five-day plans, **54** concerned hours entirely outside the three-day review period. The other ten fell within it. The paired plans chose the same model point in 175 of 184 scenarios. Much of the higher warning count concerns hours the shorter plan never monitored. A forecast change for a later date does not establish that a longer stay is worse.

A plan without a later check cannot tell us whether its first warning continued. A plan with a later check may never have had the original window expire or drop below threshold. The opportunity count separates these cases. A single plan with many matches still counts once. Point counts combine scenarios at the same planned forecast point in a week. Weather also correlates across nearby points and consecutive updates.

## What the check does

- Preserve the first warning. For its original hours, test whether the original change still qualifies. Classify a partly or fully elapsed window separately. Include the hour in progress until it ends.
- Scan every remaining monitored hour at the original planned location using the saved preferences. Apply the two-hour rule to adjacent UTC hours at the same camp. Also test each local day with at least three remaining daytime hours for a mean decline of at least 20 points to below 60. A poor score in the original forecast alone cannot trigger either test.
- Show the first qualifying interval that includes at least one hour outside the first warning. Pairs are checked before the daytime mean for each date. An extra interval can extend the first one. Overlap counts as additional coverage, with no assumption of a separate weather event. The table of checks distinguishes overlap from disjoint intervals. A contained pair adds no hours.
- Keep the first warning visible even if the current comparison fails. Missing or conflicting forecast data, changed positions, or an expired comparison cannot provide a fresh verdict. No score changes, competing destinations or trial travel inputs are written into a flagged decision.

The check applies to stays, watches and moves. On a delayed move, the first day uses the starting camp. The travel date follows the saved setup rule. We tested these paths synthetically. The replay used the default departure and unknown setup time. It makes no inference about whether anyone actually departed.

## Replay and limitations

The [reviewed autumn catalog](drive_study.md) supplies 23 eligible origins and the original 64 Monday–Thursday runs. We added 32 Friday and Saturday runs for the same rounded points. We checked [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api) requests, timestamps, UTC leads 0–215, units, shared weather series and stable model points. Forecasts cover eight weeks starting on Mondays from October 5 through November 23, 2026. All forecasts were retrieved retrospectively. The actual receipt times and digests remain in the private report.

For each origin, we simulated saving a plan ten hours after Monday's 00 UTC initialization. We used a 100 km straight-line radius, free camps, either direction and the original default comfort preferences. On each following issue the camper opens the forecast after the same ten-hour delay. The three-day plan covers Tuesday through Thursday with seven updates. The five-day plan covers Tuesday through Saturday with eleven. The schedules end before the final 5 PM review. The longer stay has more updates and its original decision can differ. Never pool the two samples or interpret their difference as a causal effect of stay length.

The JavaScript replay uses the actual planner. A separate Python calculation uses the planned location, raw km/h speeds and gusts, and the local date boundaries to reconstruct both types of warning at every check. It verifies first detection, window membership, scores, repeat status and overlap. The independent calculation checks wind monitoring conditional on the planner's choice. It does not independently select a destination. A separate control retained the older 24-site panel and reproduced the [original first-window counts](summary/alerts.csv). None of the reserved observations or winter evaluation data entered this study.

This compares two ways to display historical **forecast revisions**. A quiet check is no guarantee of calm wind. A warning is no evidence that leaving improves a stay. Only independent observations and real decisions could answer those questions.

## Reproduction

Public checks use only Python's standard library, Node and aggregate tables.

```sh
python -S -m unittest discover -s research -p test_warning_study.py
node --test research/test_review.js
python -S research/warning_chart.py
```

Full replay requires the private [stability inputs](stability.md), reviewed catalog and 32 additional receipts under `data/experiments/warning-v1`. Use `--fetch` only for missing additional receipts with the same opted-in points. It sends rounded forecast requests only after checking current permission and eligibility. A changed historical response can prevent exact replication. The separate [driver](warning_study.py) checks the [browser logic](warning_study.js) without accessing any user's saved decisions.

```sh
python -S research/warning_study.py --verify
python -S research/warning_study.py --save
```

For each stay length the `all` row pools the weekly counts. In the plans table `later` counts plans with a warning and another check. `last` counts warnings first seen on the last opening. `next` uses the first follow-up only. `all` in a column name includes every follow-up. Columns ending in `_cells` count distinct planned forecast points within weeks. In the checks table `below` denotes a complete original window that no longer meets its test. The same plan can contribute several checks. In the follow-up context table, each plan contributes at most once per column. The three-day cutoff is exclusive. The disjoint count uses the first additional interval displayed at each qualifying check. Counts reflect modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
