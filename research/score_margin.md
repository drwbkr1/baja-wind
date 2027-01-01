# How much does 80 matter to a drive?

**Stage 157 · January 1, 2027 UTC · Exploratory forecast replay**

On a two-day preview with setup at 3 PM, moving gained two forecast hours at the atlas cutoff of 80. Counting only hours scoring 85 or more left one. In a three-day preview with setup at 5 PM, **lowering** the cutoff to 75 cut the gain from five hours to two. The current camp picked up more qualifying hours than the destination.

Expand the forecast hours in [Stay or move?](operations.md#what-is-left-after-the-drive) to compare three cutoffs on your own drive. The forecast, dates, two camps, preferences and setup stay fixed. Only the definition of a qualifying hour changes. These are three ways to count the forecast. They give no probability of actual comfort, and the middle cutoff need not produce the middle gain. Decisions still use 80.

## How often did a different cutoff matter?

We reproduced the [December comparison](drive_retention.md) on the original 20 available forecast issues, including every higher nearby five-day Daytime card that offered at least five extra hours with noon setup. There were 168 such cards across 22 directed routes. For each cutoff we counted the destination's qualifying hours after setup and subtracted all qualifying hours at home. The 40 possible hours at home include three hours lost to moving.

- **36 of 168** fell below five extra hours at a nearby cutoff. There were 27 shortfalls at 75 and 13 at 85. Four appeared in both counts. Two of the 36 lost their entire advantage at one or both cutoffs.
- All 36 already failed a separate move test. None of the 38 passing every original test at straight-line distance fell below five hours at either cutoff. This finding applies to the five-day sample with noon setup. It cannot tell us how robust a different setup or duration will be.
- Taking the earliest card for each ordered pair of forecast points and travel date within each original wind-test group left 28 sensitive comparisons out of 116. The five-day windows still overlap.

## Is the cutoff a useful warning?

The next scheduled forecast had to arrive before or at 9 AM at both camps on the first day. We kept the original dates, setup and forecast points, and tested the revised gain at **80**. We had 129 usable updates. Nineteen lacked a receipt, twelve arrived too late and eight were at the end of the archive.

| Opening group | Cards | Timely updates | Then below five hours | Still gained at least five |
| --- | ---: | ---: | ---: | ---: |
| Sensitive to the cutoff | 36 | 33 | 11 | 22 |
| Met the minimum at all three | 132 | 96 | 12 | 84 |
| Smallest starting gains | 36 | 33 | 13 | 20 |

The first two rows partition the sample. The last row tests a simple alternative. For each forecast, select as many cards as the cutoff check identified, starting with the smallest gains at 80. The [design](score_margin_design.md) fixes ties and selection before checking updates. The two methods shared 26 cards, including all three without timely follow-up.

![In the next forecast 10 of 23 shared selections fell below five hours. Of the ten unique to each method, one cutoff selection and three small-gain selections fell short.](summary/score_margin.svg)

The sensitive cards lost the minimum about a third of the time. The others lost it one eighth of the time. Removing one start date at a time gave 29–37% and 10–14% respectively. Keeping the earliest card per group, forecast point pair and date gave 10/25 and 11/68. Yet the comparison changes when we account for the initial size of the gain.

| Hours gained originally | Sensitive, shortfalls / updates | Others, shortfalls / updates |
| --- | ---: | ---: |
| 5–7 | 10 / 26 | 7 / 14 |
| 8–11 | 1 / 7 | 3 / 33 |
| 12 or more | No sensitive cards | 2 / 49 |

Only eleven combinations of forecast issue and exact starting gain had measurable cards in both groups. Weighting each combination by its smaller group count gave a total weight of eleven and shortfall rates of **31.8% and 30.3%**. Too few independent comparisons support an extra warning. The atlas uses the check to explain the hour calculation and leaves alerts and move rules alone.

## What we verified

The [implementation](score_margin.js) uses unrounded scores, matching forecast times and local dates. The [Python recount](score_margin.py) uses original UTC-indexed wind and gust values. Both agreed at all nine whole-hour setups for each card, giving 1,512 setups and 4,536 net gains across the three cutoffs. The chart uses public counts. No private plans, personal pins or winter outcomes entered the replay.

This checks changes in forecasts. The [station experiment](gain_size.md) asks a different question using measured sustained wind. Neither can establish weather at a particular beach.

[Counts](summary/score_margin.csv) · [Matched rates](summary/score_support.csv) · [Python exercise](learning.md#157-which-check-caught-more-shortfalls)

Use these commands from a public checkout.

```sh
node --test research/test_score_margin.js
python -S -m unittest discover -s research -p test_score_margin.py
python -S research/score_margin_chart.py --verify
```

With the original local archive and atlas, repeat the forecast comparison and run the browser checks with the project's Playwright environment.

```sh
python -S research/score_margin.py --verify
node research/check_score_margin.js
```

Forecast input modified from ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
