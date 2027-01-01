# When is a better wind pick worth the drive?

**Stage 154 · January 1, 2027 UTC · Retrospective planner audit**

In 464 of 640 five-day searches, the first nearby wind pick scored higher than the starting camp. In 312 of those 464 searches the planner still recommended staying. It proposed a move in 33 and had no distinct eligible comparison in 119. A proposed move could be to another camp entirely.

Tap a camp and open [Compare with staying](operations.md#comparing-an-outing-with-staying). The atlas now explains the move test for that camp. In one three-day example, being ready by 1 PM gained an hour. The drive needed at least three extra hours, so the cutoff was 11 AM. The two-hour outing selector lets you ask a separate question about fitting an activity into the day.

## What happens to higher picks?

We replayed 20 received forecasts from [the December sample](pick_fit_design.md). Each had 32 starting camps. Nine scheduled issues were missing. For every search we kept up to three nearby picks from different forecast points within 100 km direct. We compared their displayed scores with the starting camp. A tie did not count as higher. The map showed all fees and the planner used its default free search. The same trip can appear on several dates.

| Daytime ranking | 5 days | 2 days | 7 days |
| --- | ---: | ---: | ---: |
| Cards above the starting score | 913 | 913 | 915 |
| Outside the free preview | 559 | 529 | 560 |
| Comparable higher cards | 354 | 384 | 355 |
| Gain any time by setting up at noon | 257 | 194 | 290 |
| Meet the required extra hours at noon | 168 | 155 | 187 |
| Pass all move tests at noon using direct distance | 38 | 52 | 43 |

Read the last four rows as successively smaller sets. The primary five-day result includes 89 cards gaining between one and four hours at noon and 130 gaining at least five but failing another test. The 38 passing cards include 33 leading drives and five alternatives. Actual road distance or access can still rule them out.

With early setup, the first failed test for the other 316 comparable five-day cards was usually too little Daytime improvement for the distance (136), a starting camp already at 80 or better (94), or a destination below 60 (65). The remaining cases had a loss of over ten Daytime points on a date (12), too few better days (7) or too few extra hours (2). First failures follow the planner’s evaluation order. A single drive can fail multiple tests.

On two-day stays, 17 of the 58 wind-qualified higher cards had an earlier cutoff for moving than for gaining one hour. The same was true of three of 44 seven-day cards and none of the 38 five-day cards. The deadline only constrains the first travel date. When the later dates alone supply enough hours, setup time cannot veto that move.

## Limits and checks

The 913 higher five-day cards spanned 77 directed pairs and 12 local start dates. Overlapping stays, recurring weather and repeated locations rule out treating each card as an independent observation. No shared point produced a strictly higher pick in this replay. We checked that case separately on the map. Repeating the search with General ranking gave 39 passing cards out of 358 comparable higher cards at noon. Both rankings use the same move policy.

The [design](map_drive_design.md) fixed the sample and primary comparison after we had seen earlier studies. [Python](map_drive.py) rebuilt the displayed scores, exclusions, wind tests and extra hours from the original forecasts. [JavaScript](check_map_drive.js) checked each comparable card at nine whole setup hours from 9 AM through 5 PM. For each wind-qualified card we compared the selected drive, dates, setup, hours and recommendation with both the full preview and a temporary saved plan. The comparisons agreed. This tests the interface and decision arithmetic. Actual comfort, access and forecast accuracy require independent evidence.

- [Counts by ranking and duration](summary/map_drive.csv) · [Python exercise](learning.md#154-which-higher-picks-would-you-drive-to)
- Public synthetic tests use `node --test research/test_map_drive.js` and `python -S -m unittest discover -s research -p test_map_drive.py`.
- With the local archive run `python -S research/map_drive.py --verify`. The offline browser check uses `node research/check_map_drive.js` with the private atlas and Playwright Core.

Forecast input modified from ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
