# Do wind forecast errors cancel between stations?

**Autumn development study · December 15, 2026 UTC.** Sometimes they do. In six complete three-day comparisons of Cabo Pulmo with Todos Santos, both speed errors always pointed the same way. The error in the predicted difference averaged **1.72 mph**, well below the **3.06 mph** average error at the individual stations. For San Quintín and San Felipe the errors pointed opposite ways in five of six comparisons. The error in their difference reached **3.47 mph** on average, almost double the individual figure of **1.77 mph**.

![Mean absolute errors in mph at individual stations and in the difference between them. Cabo Pulmo and Todos Santos dropped from 3.06 to 1.72. The other three pairs had larger errors in the difference. Two pairs had only two complete windows each.](summary/paired_errors.svg)

Imagine that both stations get 3 mph more wind than forecast. Their difference is still right. If one gets 3 mph more and the other 3 mph less, the error in the difference is 6 mph. Across all 16 complete comparisons, errors partly or fully canceled seven times and added up nine times. **The forecast difference missed by more than 2 mph in 12 comparisons.** A single shift at one camp is a useful question to ask, with no evidence here that it gives a reliable margin for a trip.

## Which station would we choose?

We used October history to make predictions for later dates at the **same instruments**. We chose the station with the lower predicted three-day mean speed. The last column shows the average extra wind at that choice relative to the calmer station in the observations. Correct choices cost zero. This calculation leaves out comfortable hours and driving cost.

| Method | Correct out of 16 | Mean absolute error in difference, mph | Extra wind at choice, mph |
|---|---:|---:|---:|
| Raw IFS | 9 | 3.095 | 0.939 |
| IFS with a station offset | 11 | **2.240** | 0.376 |
| Usual wind by station and hour | **15** | 2.547 | **0.044** |
| October differences at this pair and lead | **15** | 2.312 | **0.044** |
| IFS plus the mean October correction for this pair and lead | 11 | 2.277 | 0.376 |

The simple offset was closest on the size of the difference, yet the two methods that ignored the coming weather chose the calmer station more often. A usual pattern helps when it repeats. Three November forecast weeks offer little evidence about changes in that pattern. We had already studied these dates and stations in the [terrain experiment](exposure.md).

## Does keeping the errors together help?

We predicted a **range of possible differences** for each later window. Each method below uses exactly the same October windows for the same pair and forecast lead. Each possible value carries equal weight, including repeated values.

- **Paired** uses the two stations' errors from the same three dates. For each October window, add the correction at A and subtract the correction at B from the new A minus B forecast. Corrections are observation minus forecast.
- **Crossed** uses every combination of dates for A and B, including the original matches. Each station keeps its own set of errors with the same relative frequencies. Any dependence on sharing a particular week is lost.
- **History** reuses the observed October differences themselves and ignores the new forecast.

The paired and crossed distributions have **the same mean**. Rearranging B leaves its average unchanged. Both make the same 11 correct choices as their common point forecast, by construction. The question here is whether keeping simultaneous errors together gives a better account of uncertainty around that choice.

| Method | CRPS in mph ↓ | Brier score ↓ |
|---|---:|---:|
| Paired | 1.693 | 0.209 |
| Crossed | **1.625** | 0.211 |
| History | 1.944 | **0.060** |
| Shared mean alone | 2.277 | 0.313 |

Lower scores are better. **CRPS** measures agreement of the entire distribution with the observed difference. We use the [empirical continuous ranked probability score](https://scoringrules.readthedocs.io/en/latest/crps_estimators.html#energy-form-nrg). Take the mean absolute distance to the observation and subtract half the mean distance between all ordered pairs of predicted values, including self-pairs. A single estimate gives absolute error. Each finite distribution is the prediction being evaluated.

The [Brier score](https://confluence.ecmwf.int/spaces/FUG/pages/673551875/Section%2B12.B%2BStatistical%2BConcepts%2B-%2BProbabilistic%2BData) averages the squared error of the predicted chance that A will be calmer. For instance, a 50% guess every time scores 0.25. We use the fraction of predicted differences below zero, giving half credit to zero. These fractions come from very few examples. We cannot assign reliable odds to campsites.

**Primary comparison.** The crossed distribution had slightly lower CRPS overall. Pairing helped in the north (1.525 versus 1.625) and hurt in the south (1.793 versus 1.624). Both pairs within 100 km involve Todos Santos. Within 100 km, the paired score was 1.596 versus 1.480 crossed. Removing comparisons involving Cabo Pulmo, whose [elevation needs checking](exposure.md), reversed the pooled result to 1.484 versus 1.538. The available pairs provide little basis for choosing one method across Baja.

**Follow-up after seeing the scores.** With three or four training windows, crossing produces nine or 16 combinations. Could the number of values matter? We also scored every way of reordering B's errors while keeping A fixed, including the actual order. Each rearrangement uses three or four values. We averaged scores over six or 24 permutations within each comparison, then across comparisons. Averaging losses this way differs from first pooling the distributions. The [equal-size check](summary/paired_rearrangements.csv) gave a mean CRPS of 1.725 versus 1.693 paired. The direction again differed between north and south. No significance test is implied.

## Exactly what was compared?

1. Reuse the [frozen autumn inputs](exposure_study.py) for six pilot stations and seven IFS issues at 00 UTC on Mondays. Check their 14 receipts, source requests, response hashes, station and grid positions, identity holds, timestamps and units. Earlier pilot work selected the stations. Retrieval happened in December after the targets. No new station or winter observations enter this analysis.
2. Use four station pairs within 200 km in a straight line, all with separate forecast cells. Only one pair is in the north. Other stations can lack a partner. Keep days 1–3 and 4–6 separate. Use 16 through 23 UTC, three days of eight observations from the first minute of each hour. Exclude duplicate hours and speeds outside 0–150 km/h. Divide km/h by 1.609344. This common clock differs from the atlas's local daytime. Sensor siting, height, averaging periods and assimilation history remain uncertain.
3. Fit on October 5, 12, 19 and 26 issues. Omit the November 2 issue. Of 32 possible three-day training windows, 27 had all 24 simultaneous observations and forecasts. Each pair and lead needs at least two such windows. Five groups had three, three had four. Predict a signed difference directly without clipping it. The two separate [point baselines](benchmark.py) use the seven-day station training series, requiring 20 matches per UTC hour. Offset adds the station's average correction and clips at zero. Station hour uses each site's average observation at that hour.
4. Freeze predictions for November 9, 16 and 23 before matching their observations. Require all 24 forecast hours. The primary comparison uses **16 of 24** complete windows. Missing La Paz readings affected both of its pairs in four windows. The November 9 issue supplies eight comparisons and the later two supply four each. These windows share stations, times and weather. The three weeks are the relevant time blocks, and six distinct date windows underlie the 16 comparisons.
5. The sensitivity check admits **22 of 24** comparisons requiring six simultaneous measurements each day. Average the common observations within day and weight days equally. Keep forecasts and training fixed. Raw IFS chose correctly 11 times, the paired correction 16 times and history 20 times. Paired CRPS was 2.011 versus 1.918 crossed. The two exclusions both had fewer than six common hours on at least one day.
6. A gap below 0.000000001 mph in absolute value counts as a tie. Ties remain in the denominator for correct choices and are shown separately. Charge half the observed gap magnitude for a predicted tie and zero for an observed tie. Exclude observed ties from Brier scores. No ties occurred in the main comparison. **Missed mph** measures the penalty for picking the windier station, averaged over all eligible choices.

## Reproduce and inspect

Try the [Python exercise](learning.md#11-when-do-two-forecast-errors-cancel) or regenerate the figure from the public [error counts](summary/paired_errors.csv) with `python research/paired_chart.py`. The chart weights each lead by its count of complete comparisons. A station's figure can differ between partners because only simultaneous observations count. In the table, `paired_sd_mph` and `crossed_sd_mph` describe the population spread of the possible corrections in each training group. They are blank for the later dates.

The [score table](summary/paired_scores.csv) gives both observation rules, regions, weeks, lead windows, pairs and sensitivity checks. Each row reports the first exclusion among missing forecast, too little paired history, missing point baseline or insufficient observations. Groups overlap. Use `all` for overall counts. The separate [permutation table](summary/paired_rearrangements.csv) reports group means with each comparison weighted once.

The full [replay](paired_errors.py) needs Python 3.12, the original private pilot snapshot and read-only access to the station hold list. It makes no network requests and requires no terrain packages.

```sh
python research/paired_errors.py --save
python research/paired_errors.py --errors
python research/paired_errors.py --scores
python research/paired_errors.py --followup
```

The first command saves a private report with source receipts, code hashes, Python version, training vectors, forecasts, outcomes and permutation scores under `data/experiments/pair-errors-v1`. The others print the three aggregate tables. Repeated runs preserve previous reports by naming each from its content. The original local design had SHA-256 `2a75da8c8a7f06503ddb261045a2fb866708cad6690860151f9c34003d4ef312`. The additional check had SHA-256 `4929a150f90b6b3585f1135e4b1444824cabdc87ac6d8d5a01757203cd6dccae`. These are development notes with no independent registration timestamp.

Modified ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Station catalog and wind reports via [SMN, CONAGUA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). The summaries cover sustained wind speed alone. They cannot verify gusts, individual beach shelter, comfortable hours, road costs or the benefit of a move. The [atlas scenarios](operations.md#what-if-the-wind-is-off-by-2-mph) remain illustrative.
