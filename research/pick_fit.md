# Where did the suggested drive appear?

**Stage 143 · January 1, 2027 UTC · Exploratory interface audit**

A wind card answers “Where looks calm?” The preview answers “Would moving from here gain enough to justify the distance?” In a five-day example, the highest score was 108 km away, the second camp qualified on wind but needed a road check, and the third charged a fee. [Read the cards](operations.md#why-can-the-first-wind-pick-differ-from-the-suggested-drive) before treating the score as a reason to pack up.

## Finding the exact destination

The planner suggested checking a drive in **33 of 640** five-day comparisons. It favored staying in 447 and lacked a comparable alternative in 160. Among those 33 possible moves, the same drive could appear at different ranks as the visible area changed.

| Five days, Daytime | Pick 1 | Pick 2 | Pick 3 | Absent | Exact matches |
|---|---:|---:|---:|---:|---:|
| Whole map, all fees | 9 | 13 | 3 | 8 | 25 |
| Within 100 km, all fees | 29 | 3 | 1 | 0 | 33 |
| Within 100 km, free | 32 | 1 | 0 | 0 | 33 |

**Near my camp** at 100 km brought eight destinations into view and lost none. Six gains came from the December 22 00 UTC issue, one from December 29 00 UTC and one from December 29 12 UTC. The 33 comparisons involved just nine distinct directed drives. The free filter brought three more destinations into first place, while leaving 120 of the full 640 searches without any cards. That makes it useful to keep both filters optional.

Across all 640 wide searches, every wind card was beyond the preview radius in 442 cases. One note above the cards covers that common case. A mixed set can show distance, eligibility and the wind comparison on different cards. The app retains the existing ordering.

## What changes with the dates?

| Full dates | Sort cards by | Move previews | Whole map matches | Nearby matches | Nearby free matches |
|---|---|---:|---:|---:|---:|
| 2 | Daytime | 48 | 15 | 47 | 47 |
| 2 | General | 48 | 13 | 46 | 47 |
| 5 | Daytime | 33 | 25 | 33 | 33 |
| 5 | General | 33 | 25 | 33 | 33 |
| 7 | Daytime | 37 | 22 | 37 | 37 |
| 7 | General | 37 | 22 | 37 | 37 |

In one two-day comparison a nearby card named a different camp on the destination's forecast point. The nearby General sort also omitted one destination's point until fees were restricted. Open the named destination in the preview to check its own access and road details. Even with a matching pin, a road distance or late setup could erase the wind advantage.

## How to check the result

The [design](pick_fit_design.md) extends the [first-card comparison](pick_distance.md) to all three ranks. The [archived inputs](gain_hours.md) covered 20 of 29 consecutive twelve-hour starts, December 17–31, 2026. Each received forecast supplied 32 eligible starting camps. We used its original receipt time, tomorrow's local date and full matching calendars. The preview used free camps within 100 km direct, either direction and both coasts. No actual route, setup time, saved decision or personal history entered this comparison.

The [JavaScript replay](check_pick_fit.js) uses the production scorer, planner and card explanations. [Python](pick_fit.py) independently reconstructs the scores, applies the rounded-score tie rules and keeps one representative per forecast point. It checks the dates, ordered camp identities, per-card reasons, grouping, decision and target for all 11,520 views. Visibility changes compare the same preview across adjacent views. Grouping by issue retains the nine missing starts with blank counts. All 16 overlapping issues reproduce the earlier local first-card results.

- [Totals](summary/pick_fit.csv) use one row per length, sort and map view. The `first_` columns partition all searches by the leading card's role. `scope` takes precedence over distance for a paid camp. `short` groups failed wind tests. `alternative` passes those tests but another drive wins.
- [Five-day Daytime counts by issue](summary/pick_fit_issues.csv) separate a different representative of the same forecast point (`peer`) from no representative (`hidden`). `one`, `two` and `three` count the exact destination by rank. `paired` counts moves compared with the preceding view. The wide view has no predecessor.
- [Python exercise](learning.md#143-where-did-the-drive-appear) and synthetic tests work with the public files. Regenerating the counts requires the frozen private roster and original forecast responses. The browser check also needs the built atlas, Playwright Core and Chromium.

```sh
python -S -m unittest discover -s research -p test_pick_fit.py
node --test research/test_pick_fit.js
python -S research/pick_fit.py --verify
node research/check_pick_fit.js
```

Nearby searches use the same radius as the preview here. That alignment helps explain the result. Forecast issues share dates, camps and weather. Repeated views cannot supply independent evidence of forecast skill, actual comfort gained, driver behavior or how well travelers understand these labels. No winter outcomes entered this audit.
