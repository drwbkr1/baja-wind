# What does a later setup cost on departure day?

In one October example, the forecast gave a camper **seven comfortable hours by staying** through Sunday. Moving and setting up by noon on Friday offered ten. By 3 PM the two choices tied. By 5 PM staying offered two more hours.

| First hour free at the destination | Tuesday forecast, move | Friday forecast, move | Friday gain over staying |
|---|---:|---:|---:|
| Noon | 13 h | 10 h | +3 h |
| 3 PM | 10 h | 7 h | 0 h |
| 5 PM or later | 8 h | 5 h | −2 h |

Both forecasts refer to the same hours still ahead on Friday morning. The original estimate for staying was also seven hours. With a minimum of three extra hours, the last qualifying setup time shifted from 3 PM to noon. The [atlas](operations.md#check-before-leaving) lets you try another hour without changing your saved decision.

## Tuesday plans for Friday through Sunday

Out of 184 starts, the planner proposed 134 stays, 40 watches and ten moves. Those ten involved six distinct pairs of camps in five weeks. A destination wind warning sent one move to review. We kept it out of the remaining comparisons.

* **Same setup, different forecasts.** For all nine remaining moves, both forecasts gave at least three extra hours with noon setup. The example shows how a shorter window can hide behind that unchanged count.
* **Same forecast, different setup.** Two of the nine lost that gain by 3 PM. The other seven still had enough hours even if setup took all Friday afternoon.
* **Different tests.** At the last check before Friday, four passed the full comparison for every setup time, one depended on timing and four fell short. A noon trial passed for five. On Friday the hours count alone cleared the minimum for all nine. It could no longer test the full dates or weigh the distance against the Daytime score. The four additional cases do not establish that the drive became worthwhile.

## Other opening days

Each opening uses two full dates at the starting camp followed by three dates at the proposed destination. Each row includes 184 starts. The last five columns count only moves without a warning. The prior check includes the wind and travel requirements with noon setup. The remaining columns use only comfortable hours still ahead.

| Opened | Moves | Review | Checked | Prior full test at noon | Saved hours at noon | Updated hours at noon | Updated at 3 PM | Updated at 5 PM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Monday | 11 | 2 | 9 | 4 | 7 | 6 | 6 | 6 |
| Tuesday | 10 | 1 | 9 | 5 | 9 | 9 | 7 | 7 |
| Wednesday | 7 | 1 | 6 | 1 | 6 | 6 | 6 | 6 |
| All | 28 | 4 | 24 | 10 | 22 | 21 | 19 | 19 |

Of the 24 checked moves, one lost the noon hours advantage on a forecast update and none gained it. All four warnings concerned destinations. The 28 moves involved just 11 directed pairs, all in Baja California Sur. Weather, dates and camps repeat. These counts cannot establish forecast accuracy, actual travel time, access or how comfortable anyone felt. They offer little evidence about the north.

## How to check the counts

We recorded the [design](departure_design.md) after seeing the [earlier date comparison](window_study.md). This exploratory replay reused 96 archived IFS issues and 23 starting camps across eight October and November 2026 weeks. Each opening used the 00 UTC issue, default comfort settings, either direction and free options within 100 km straight line. No road or setup estimates were entered at the start. A Thursday opening would need a Sunday 00 UTC issue outside this archive.

The [planner replay](departure_study.js) simulated availability ten hours after each initialization. It checked the saved camp for every planned date at each intervening issue, retaining the first material warning. The last full check used the previous day's 12 UTC issue. The departure check at 17:30 UTC used the 00 UTC issue. We counted whole hours starting at or after that check from 9 AM to 5 PM local time, with an hourly score of at least 80. Setup excludes earlier hours at the destination. Staying keeps the whole remaining period at the starting camp.

The [Python audit](departure_study.py) matched the 552 starts against the previous ranking replay. It independently reconstructed warnings, the last full check and all remaining setup choices from the raw wind and gust values. The winter evaluation and personal plans were excluded.

The [weekly CSV](summary/departure_hours.csv) reports distinct pairs and weeks among moves. Read the pooled rows for those counts. The three prior outcomes partition checked moves. The columns from `prior_and_noon` through `neither` cross the prior full test at noon with the updated hours test at noon. Both loss columns for delayed setup use noon as their reference. [Try the Python exercise](learning.md#54-what-changed-between-noon-and-3-pm).

The first command works from a public checkout. The last two require Node, the private roster and the original archived issues. Saving creates a separate local record.

```sh
python -S -m unittest discover -s research -p test_departure_study.py
python -S research/departure_study.py --verify
python -S research/departure_study.py --save
```

Counts derive from modified ECMWF IFS forecasts via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
