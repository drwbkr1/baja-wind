# Would you still drive for three days?

**Stage 158 · January 1, 2027 UTC · Exploratory forecast replay**

On one five-day preview with noon setup the drive gained 13 comfortable hours through day three and 14 through day four. The first three days passed the wind tests. The first four did not. Only two days improved by at least ten Daytime points. That's a majority of three days and a tie over four. The fifth day restored a majority. The map still warned that the five-day drive could be too long.

In [Stay or move?](operations.md#what-is-left-after-the-drive), open **Leaving early?** to compare the same destination through each possible last date. This lets you explore a flexible itinerary without replacing your trip. Changing the main duration can bring a different camp to the top.

## Holding the drive fixed

We took all 38 [nearby five-day choices](drive_retention.md) that passed the original forecast tests at noon setup and straight-line distance. The sample comes from 20 available December forecast issues. It includes alternatives to the top choice. For each trip, we kept the two camps, forecast, travel date, setup and direct distance fixed. We only removed dates at the end. Each row below uses the same 38 trips.

| Days including travel | Gained any hours | Gained at least one hour per day on average | Passed all tests |
| ---: | ---: | ---: | ---: |
| 2 | 27 | 27 | 17 |
| 3 | 35 | 30 | 27 |
| 4 | 38 | 38 | 24 |
| 5 | 38 | 38 | 38 |

A positive running total is a useful first check. At four days **all 38** even cleared the four-hour minimum, yet 14 fell short on another rule. The first failed test was too few better days in nine cases, too little average Daytime improvement for the distance in four and a low destination Daytime score in one. The [counts](summary/short_stay.csv) include the first failed rule for every length.

![Fourteen trips passed at all four lengths. Six passed for three days, failed at four and passed again at five.](summary/short_stay.svg)

**Fourteen trips passed at every length.** Eight worked only for five days. Six passed at three days and failed at four, while three others went from falling short at three days to passing at four. The change in the overall count hides those opposing changes. The [Python exercise](learning.md#158-which-trips-changed-at-four-days) shows how to recover them from the [patterns](summary/short_patterns.csv).

## Was the original camp still the first choice?

Of the 38, **33** were the top planner choice before entering setup. For three days, 22 of those 33 still passed at noon. In four of the 22, another camp ranked first on a fresh search. The equivalent counts were three of 13 at two days and zero of 20 at four. The ranking uses the same search options and no setup time. A lower rank by itself does not disqualify the original drive.

## How much evidence is there?

The 38 proposals span 14 issues, nine start dates, ten directed routes and nine ordered pairs of forecast points. Keeping the first appearance per forecast point pair and start date left **25**. Of those, 11 passed at two days, 18 at three and 15 at four. Nine passed at every length. Four passed at three and failed at four. Omitting one start date at a time from the original 38 gave pass rates of 34–55% at two days, 65–84% at three and 58–68% at four. These are sensitivity checks. The dates and weather still overlap.

We selected on success at five days. The results cannot say which length is best or how often a real trip would work. This comparison uses forecast hours and the current planning rules. It cannot validate measured weather, road access or the value of moving. Road estimates appear in the app separately. No personal trip, future forecast, station observation or prospective winter outcome entered the study.

## Reproduce the comparison

The [design](short_stay_design.md) fixes the sample and checks. The [JavaScript replay](check_short_stay.js) applies the [preview](short_stay.js) and separately runs each trip as a two-camp search. [Python](short_stay.py) rebuilds local dates, scores wind and gusts from the UTC archive, counts hours, tests each pair and ranks the original search pool. It checks all 1,368 combinations of trip, length and setup hour, including setups too late for a five-day preview. Each calculation keeps every 9 AM–5 PM slot at home and removes slots before setup on the first day away. All full-day scores retain the original hours. The fixed-drive check uses no reranking.

From a public checkout, run the portable tests and [figure generator](short_stay_chart.py).

```sh
node --test research/test_short_stay.js
python -S -m unittest discover -s research -p test_short_stay.py
python -S research/short_stay_chart.py --verify
```

With the original local archive, the private atlas and the project's Playwright environment, rerun the forecast comparison and offline browser tests.

```sh
python -S research/short_stay.py --verify
node research/check_short_stay.js
```

Forecast input modified from ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
