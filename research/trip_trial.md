# Did the drive change, or did the wind forecast change?

**Exploratory replay · December 15, 2026 UTC.** Of 17 proposed moves, **two fell short only when both changes applied**. In each case, the longer drive and noon setup looked worthwhile on the original forecast. The updated forecast still favored moving under the original travel assumptions. This is why the [saved plan](operations.md#testing-a-saved-drive) shows the two checks separately alongside the combined result.

## Same trip, four comparisons

We simulated starting from each of 23 camps on eight Mondays in autumn 2026. Search for free alternatives within 100 km in either direction, allowing either coast. Use the next three full local dates. Under the [planner defaults](operations.md#stable-relocation-plans), 127 of the 184 openings favored staying, 40 lacked a comparable destination and **17 favored moving**. Those moves occurred in seven of the eight weeks.

For each move, keep the original two camps, dates and comfort settings. Round the straight-line distance up to a whole kilometre and add 50 km for the hypothetical road trip. Assume setup by noon at the destination. Check the same trip again with the forecast initialized 12 hours later, even if the travel test had already failed.

| Travel assumptions | Opening forecast | Next forecast |
|---|---:|---:|
| Direct distance, early setup possible | 17 pass | 12 pass |
| Assumed road distance and noon setup | 11 pass | 9 pass |

With unknown setup, a drive counts as passing if some setup time would work. Two of the 12 in the upper right required early setup. With a fixed setup time, only the hours available after setup count for the move. Staying retains the full day.

## What happened to the eight that fell short?

| Which changes were enough to reject the drive? | Moves | Weekly column |
|---|---:|---|
| Travel alone failed, update alone passed | 1 | `travel_only` |
| Update alone failed, travel alone passed | 1 | `weather_only` |
| Either change could rule it out on its own | 4 | `either` |
| Only the combination ruled it out | 2 | `joint_only` |

All eight missed the Daytime gain required for the assumed distance. Two also fell short of three extra comfortable hours. Seven of the original 17 crossed coasts and three of those seven fell short. No move in this group triggered a material wind warning.

The nine passing drives include **eight** that passed the travel test on both forecasts and **one** that failed it at first. The [earlier study](drive_study.md) counted the eight repeat passes. Including all original moves here lets us see that one recovery too.

## How much do the assumptions matter?

Rows reuse forecasts and camps. Read each as a separate scenario. The last column counts moves with a wind warning. In the atlas a warning takes priority and blocks the trial. The research calculation still evaluates the fixed trip.

| Opening days | Radius | Added km | Setup | Pass after both changes / moves | Fail only together | Warnings |
|---|---:|---:|---|---:|---:|---:|
| Monday | 100 km | 0 | Noon | 12 / 17 | 0 | 0 |
| Monday | 100 km | 50 | Noon | 9 / 17 | 2 | 0 |
| Monday | 100 km | 100 | Noon | 5 / 17 | 2 | 0 |
| Monday | 100 km | 50 | 3 PM | 8 / 17 | 2 | 0 |
| Monday | 200 km | 50 | Noon | 22 / 34 | 6 | 0 |
| Tuesday–Thursday | 100 km | 50 | Noon | 23 / 39 | 3 | 4 |
| Tuesday–Thursday | 200 km | 50 | Noon | 43 / 65 | 2 | 6 |

A 50 km detour is a test input. Actual roads, travel times, site access, local wind and the value of a move remain unmeasured. Some origins share model points and nearby openings overlap in time. These counts cannot estimate a traveler's odds of a worthwhile move or establish a better relocation rule.

## Reproduction

The [design](trial_design.md) records the questions fixed before tabulating the joint failures. Earlier travel results were already known. The design digest is a local consistency check. We reused the [drive study inputs](drive_study.md#scope-and-reproduction) with the same roster, access screen and 64 retrospective IFS issues. Every issue includes 216 UTC hours. The simulated viewing time was ten hours after initialization. Actual retrieval times in December remain in the private manifest. No winter validation outcomes, private decisions or observations were used.

The [JavaScript replay](trip_trial.js) exercises the atlas decision functions. A separate [Python calculation](trip_trial.py) converts hourly km/h to mph, reconstructs local dates including the repeated hour on November 1, recalculates scores, selects the initial camp and repeats the tests. All 1,472 opening comparisons matched. The 155 proposed moves at the two radii gave 620 travel tests across four settings. All 620 original tests and 580 available combined tests agreed. Warnings suppressed the other 40 combined tests in the app. Each warning is counted again for each travel setting.

From the project root, use Python 3.12 and Node.js. The first two commands require the private archive. The last checks the public tables and example decisions offline.

```sh
python research/trip_trial.py --save
python research/trip_trial.py --verify
python -S -m unittest discover -s research -p test_trip_trial.py
```

The [128 weekly rows](summary/trip_trial.csv) retain weeks with no moves. Select one setting before adding counts. [Python exercise 39](learning.md#39-what-changed-the-drive) walks through the main comparison.

- `week_utc` is the Monday date of the issue week. `starts`, `radius_km`, `extra_km` and `setup` identify the opening days, search radius, added distance and local setup hour.
- `origins` counts starting camp and issue combinations. `move` counts original moves. `pairs` counts distinct ordered pairs of starting and destination forecast points within the row. `across` counts opposite-coast moves. `warning` counts moves flagged for review.
- `weather_pass`, `travel_pass` and `both_pass` count passes after the forecast update alone, travel changes alone and both together. `conditional` counts passes in `weather_pass` that depended on setup. `repeat` and `restored` split `both_pass` according to whether the first travel test passed or failed.
- The four failure columns above plus `both_pass` account for every original move. `across_short`, `distance_short` and `hours_short` are overlapping counts of combined failures crossing coasts, missing the Daytime gain or missing the required hours.

Derived from modified [ECMWF IFS runs via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
