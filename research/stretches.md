# Would moving give us another day with two comfortable hours together?

**In 22 of 27 five-day moves, yes.** Four forecasts gave both camps the same number of days with at least two consecutive comfortable hours. One move would have gained 11 comfortable hours while losing a day with a two-hour stretch.

These were simulated departures with noon setup. In the [atlas comparison](operations.md#what-is-left-after-the-drive), open the comfortable hours line to compare the longest stretch at each camp. Choose **Running totals** to see when the drive starts paying off. The two-hour example adds context without changing the recommendation.

[Study design](stretches_design.md) · [Grouped counts](summary/stretches.csv) · [Python exercise](learning.md#77-would-we-gain-a-day-outside)

## An extra 11 hours, one fewer day

One October forecast gave staying at least three comfortable hours together every day. Setting up at noon on the first day left just one comfortable hour there that afternoon. The destination made up for that loss with three full days at the end. Here are the comfortable hours on each date, after travel. In this example all the hours on each date were consecutive.

| Choice | First day | Second | Third | Fourth | Fifth | Hours | Days with 2+ in a row |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stay | 3 | 3 | 4 | 4 | 4 | 18 | 5 |
| Move | 1 | 4 | 8 | 8 | 8 | 29 | 4 |

The cumulative hours favored moving from the third evening. A camper who wants a long afternoon outside each day might still prefer staying. The next model issue no longer supported this particular drive.

## When would we be ready?

The [earlier study](lead_study.md) selected 27 wind picks in 736 five-day comparisons. We kept the original drive and applied the setup time to the destination on the first day only. The last three columns compare the number of qualifying days among moves that still passed all travel tests at that setup time.

| Ready by | Passed | More days | Same count | Fewer days |
|---|---:|---:|---:|---:|
| 9 AM | 27 | 23 | 4 | 0 |
| Noon | 27 | 22 | 4 | 1 |
| 3 PM | 26 | 21 | 4 | 1 |
| 5 PM | 25 | 14 | 8 | 3 |

At 5 PM, six of the eight ties exchanged one available date for another. A tie in days leaves out when those days fall. All 25 passing moves still offered more **hours in stretches of at least two hours**. A day can have two such stretches but only counts once in the table.

At noon, one of the 14 moves that led on total hours from the first evening never gained an extra qualifying day across the full stay. With a three-hour requirement, 23 of 27 moves gained a day. Changing the threshold affects both camps. On a separate three-day stay with noon setup, 40 of 55 passing moves gained a day with two hours together.

## Did the advantage survive the next forecast?

Of the **22** five-day noon moves that added at least one qualifying day, **19** still did so 12 hours later. Only **13** retained both that advantage and a passing travel comparison. Six kept the extra day but fell short on a move requirement. Three lost both. No move in this group kept the travel recommendation while losing the advantage in days. One of the 22 also triggered a review of the saved forecast. A review has its own deterioration tests.

With the direct distance rounded up and another 50 km added, only 15 of the original 27 moves passed at noon. Thirteen added a qualifying day and five of those kept both advantages. The distances are scenarios. Neither case establishes how far we could actually drive or when we could set up.

## Method and limits

We reused the [autumn panel](lead_design.md) of 23 starts across eight weeks, Monday through Thursday, with free camps within 100 km direct and the usual comfort settings. The 27 five-day moves span seven weeks, eight directed camp pairs and seven directed model cell pairs. Travel dates overlap. The sample gives no independent estimate of the chance that an individual move will work. We used no saved trips, observed station winds, winter outcomes or reserved location.

Each slot starts on the hour between 9 AM and 4 PM in the camp's local time. Count an hour when the unrounded comfort score reaches 80. Exclude the hours before setup, split on any gap and stop at each day's end. The display uses the earliest longest stretch. The study counts every hour in qualifying stretches. Consecutive hourly forecasts cannot establish continuous calm between readings.

The [planner replay](lead_study.js) checks that a fixed setup time gives the same hours when previewed and saved. At the next issue we follow the same two camps, dates, cost and setup even if a different location now leads. The live check suppresses the table during a wind warning. The retrospective comparison retains those cases.

The [independent Python calculation](stretches.py) reconstructs both local calendars from the archived wind and gust fields using the [earlier audit](lead_study.py). It checks every available hour and exact earliest longest stretch for 664 setup and distance combinations and 539 follow-ups. These reuse 83 opening moves across the two stay lengths. The original weekly table must match exactly. A separate check scanned eight-bit daily availability patterns for adjacent hours and reproduced the counts of gains and their next-issue outcomes for all 32 pooled settings.

## Reproduction

The first two commands run with a public checkout. The last needs Node and the original private drive replay files. It checks the frozen design, input receipts, old counts and new table and writes a private report named by content hash. The exploratory design has no independent registration timestamp.

```sh
python -S -m unittest discover -s research -p test_stretches.py
node --test research/test_planner.js research/test_review.js research/test_wind.js
python -S research/stretches.py --verify --save
```

Choose one stay length, setup, road assumption and minimum stretch in the [CSV](summary/stretches.csv). Use `week=all` for distinct pair counts. The eight weekly rows can repeat pairs. The columns `more`, `equal` and `fewer` partition `passed`. The `swap` column counts ties with changed dates. The `more_hours` column counts moves that add hours in qualifying stretches. The four next-issue outcomes partition `more`. The separate `next_review` count may overlap any of them.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Forecast speeds and gusts converted to mph and summarized by local date. Only aggregate results are published.
