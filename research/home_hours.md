# Is there still time for the saved drive?

**Stage 176 · January 1, 2027 UTC · Travel-day replay**

**A move can fall below the minimum while the forecast stays the same.** One Thursday in the autumn replay, staying offered ten comfortable hours through Saturday. Being set up at the destination by noon offered thirteen, just enough to clear the three-hour minimum. At 12:01 the noon hour was underway. Staying still offered ten hours. Moving now offered at most twelve.

The [home screen](operations.md#check-before-leaving) now shows what is still possible for a saved drive. Tap the estimate to try another setup time. The atlas keeps the original decision. A warning, changed access or missing weather takes priority.

[Design](home_hours_design.md) · [Aggregate table](summary/home_hours.csv) · [Python exercise](learning.md#176-what-can-change-in-one-minute)

## Reopening the same plan later

We replayed the [earlier autumn study](departure_study.md) with 23 starting camps, eight weeks and three opening days per week. Of 552 starts, 28 led to hypothetical moves across **11 distinct routes**. Four moves had wind warnings, leaving 24 for the hours comparison. Each had two waiting dates followed by three destination dates. We used the same 00 UTC travel-day forecast at every check and assumed it was available ten hours after initialization.

| Destination time | Too few hours at any setup | Depends on setup | Enough even at 5 PM | Lost the minimum since prior check |
| --- | ---: | ---: | ---: | ---: |
| 8 AM | 1 | 7 | 16 | — |
| 10:30 AM | 2 | 3 | 19 | 1 |
| Noon | 2 | 3 | 19 | 0 |
| 12:01 PM | 3 | 2 | 19 | 1 |
| 3 PM | 3 | 2 | 19 | 0 |

**Read each row as the same 24 trips.** Count only whole hours still ahead with a score of at least 80 from 9 AM to 5 PM at each camp. The earliest possible setup gives the largest remaining advantage. A 5 PM setup leaves just the two later dates at the destination. The hours test requires three extra hours over the whole stay. The table isolates that test, even when other information would rule out the drive.

At 8 AM all daytime hours were available, so we could still compare Daytime scores, the drive cost and consistency across dates. **Seven moves failed those checks even though all seven could gain the required hours.** The home screen leads with the Daytime shortfall in that situation. Later, the [9 AM replay](daytime_replay.md) can show that shortfall if the same forecast was available in time. An apparent improvement in the hours estimate cannot establish that the drive now passes the earlier checks. General comfort also requires full dates.

From noon to 12:01, the best possible advantage fell for eight moves. One of the eight crossed below the three-hour minimum. Between 12:01 and 3 PM, the advantage rose for two and fell for eleven. No trip crossed the minimum in either direction in that last interval. Time can remove more comfortable hours at the starting camp than at the destination. That makes the *difference* rise even though neither camp gains hours.

## What the counts can tell us

These are overlapping forecasts and repeated routes. Keeping one issue fixed isolates elapsed time. Real forecasts can also change while you travel. An exact noon setup assumes you are already ready to spend time outside then. A clock check cannot determine road conditions or when you will arrive. The replay supplies no observations at camp and no estimate of forecast skill.

In the [CSV](summary/home_hours.csv), `short`, `conditional` and `enough` partition the non-warning moves. `daytime_short` counts morning failures and `daytime_short_with_hours` counts the subset that could still gain three hours. `lost` and `gained` count crossings of that minimum since the previous row. `rose` and `fell` count any change in the best attainable difference. Empty cells mean the comparison does not apply.

The [replay](home_hours.py) verifies the prior table and forecast sources, regenerates the original decisions and warnings, then calls the planner and home summary. Python independently counts the remaining hours at each endpoint using the archived wind inputs, checks every setup option and repeats the morning Daytime tests. The weekly and winter evaluations remain separate.

With the original private autumn files, run `python -S research/home_hours.py --verify`. With a local atlas and Playwright Core, run `node research/check_departure.js`. A public checkout can run `node --test research/test_setup_range.js` and `python -S -m unittest discover -s research -p test_home_hours.py`. The [exercise](learning.md#176-what-can-change-in-one-minute) needs only the aggregate table.
