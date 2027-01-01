# Is one entrance check enough?

**Stage 146 · January 1, 2027 UTC · Exploratory field priorities**

A single approximate pin came up in 13 of 21 incomplete two-day drive comparisons. **Only four of those 13 had a missing match at that pin alone.** The other nine also needed a check at the opposite end. In the [atlas](operations.md#check-access-at-either-end), switch between **Start** and **Destination** with the access notes open to inspect both places before deciding.

## Counting the whole drive

The [previous replay](road_ends.md) identified the missing matches under the national road search within 1 km. For a given set of entrances to inspect, count a comparison as **covered** only if the set includes every missing end. This is the scope of the proposed checks. Real access, travel time and overnight permission remain open questions.

| Selection | At least one missing end included | All missing ends included | Distinct routes covered | Covered and both estimates fit at noon |
|---|---:|---:|---:|---:|
| Most frequent single pin | 13 | 4 | 2 | 4 |
| Single pin covering the most comparisons | 5 | 5 | 2 | 0 |
| Pair touching the most comparisons | 18 | 9 | 4 | 4 |
| Pair covering the most comparisons | 15 | 15 | 4 | 14 |

The last pair includes six comparisons with a gap at just one end and nine with gaps at both ends. Fourteen of the 15 also pass the two wider distance estimates with noon setup. Those 14 account for every such two-day case in the earlier replay. This suggests where verifying access could be useful. A noon arrival is an assumption, and the two estimates use the same roads.

## Does the priority change when forecasts repeat?

The 21 comparisons span 12 forecast issues, eight directed drives and seven routes when counting both directions together. The selected pair covers five directed drives. It leads the six candidate pairs on that measure. **Two pairs tie at four routes** when direction no longer matters.

- Omit any single forecast issue and the same pair still leads on complete comparisons in all 12 checks.
- Omit a whole route and it still leads in six of seven checks. Removing the route shared by the selected pair drops nine cases. Among the 12 remaining comparisons, another pair covers nine and the selected pair covers six.
- Applying the original selection to longer stays covers the only incomplete five-day comparison and all five incomplete seven-day comparisons. One and four respectively also pass both wider estimates with noon setup.

The repeated route explains much of the apparent advantage. For fieldwork, consider a second route if broader coverage matters. All durations and omissions reuse overlapping forecasts. A first look at counts by pair informed the [design](entrance_pairs_design.md). There is no independent test here and no change to the wind score, ranking, coordinates or saved decisions.

## Reproduction

[All choices](summary/entrance_choices.csv) · [Same pair by stay](summary/entrance_stays.csv) · [Sensitivity checks](summary/entrance_checks.csv) · [Python exercise](learning.md#146-which-two-entrances-would-you-check)

[Python](entrance_pairs.py) repeats the [earlier replay](road_end_study.py), checks all three original tables, reconstructs the missing ends from their roles and checks them against each pin's distance band. It tries all four single pins and all six unordered pairs. It selects by full two-day coverage alone. A tie stops selection for review. Published rows contain only counts and indicators.

In the choices and stays tables, `any_end` counts a comparison once even if both ends are selected. `full` equals `one` plus `two`, split by the number missing. `issues`, `drives`, `routes` and `noon_both` count only fully covered cases or their distinct groups. In the sensitivity table, `leaders` counts ties for first including the leader, and `selected` indicates whether the chosen pair is among them. Omission columns distinguish sole leader, tied leader and behind. The original cohort includes 20 available forecasts across 29 slots, with 32 starting camps per available issue. [Availability by issue](summary/road_ends_issues.csv).

From the repository root, the first command uses public tables and synthetic examples. The next two require the local archives and Node. The browser test requires a built atlas, Playwright Core and Chromium.

```sh
python -S -m unittest discover -s research -p test_road_ends.py
python -S research/entrance_pairs.py --verify
node research/check_road_ends.js
```
