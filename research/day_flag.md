# Can a wind forecast tell us when a whole day will be windy?

**A missing flag gives little assurance at some stations.** At Cabo Pulmo, 13 of 30 days had a reading above 9 mph in every daytime hour. The raw forecast flagged two of those days. At La Paz it flagged ten days, but seven had at least one hour with all six readings at or below 9 mph. One flag there remains unresolved.

For a camper, the [multi-day note](operations.md#days-below-80) is a reason to open the hourly chart. A day without a note could still have just one promising forecast hour. Check its timing against arrival and setup before planning around it.

![Raw IFS missed 11 station events at Cabo Pulmo and three at San Felipe. La Paz accounted for seven false flags.](summary/day_flag.svg)

[Station counts](summary/day_flag_sampling.csv) · [Model results](summary/day_flag_methods.csv) · [Python exercise](learning.md#112-where-did-the-improvement-come-from)

## What the instruments could test

With the default preferences, a sustained speed over 9 mph puts the hourly score below 80 even if the gust penalty is zero. The app also counts gusts. A [gust timing check](gust_timing.md) found that their measurement interval is uncertain, so we tested **speed alone** at six stations. We have no corresponding measurements at the camps.

- **Forecast flag.** All eight forecast speeds from 9 AM through 4 PM local time exceeded 9 mph.
- **Station event.** Every one of those hours had at least one speed above 9 mph among the six scheduled reports, at minutes 00 through 50.
- **Clear counterexample.** One hour with all six reports at or below 9 mph rules out an event. A missing reading stays unknown when either answer remains possible.

We matched 8,364 of 8,640 scheduled readings on 180 station-days. Of 25 raw flags, **13 matched, 11 were false and one was unresolved**. Among 155 unflagged days there were 17 misses, 133 correct absences and five unresolved days.

One brief rise in each hour can meet that event definition. We repeated the check on the same 161 fully reported days. Requiring one, four or six high readings in every hour gave 29, 23 and 16 events respectively. The same 21 raw flags caught 12, 10 and nine. At Cabo Pulmo the forecast still missed five days when **all 48 readings** exceeded 9 mph. The instruments sample wind at intervals. They cannot establish continuous conditions between readings.

Grouping by [five-day stay](summary/day_flag_stays.csv) makes a different impression. Ten of 15 flagged stays had at least one match on the same date, four had no event and one was unresolved. Of the 21 stays with no forecast flag, six had an event. A stay can have a hit and still miss another date.

## Did learning from another region help?

The models predict the probability of a station event. We scored each probability against the observed zero or one on the 174 resolved dates. The Brier score is the mean squared error, so smaller is better. A probability of at least 0.5 triggers a flag. Raw and corrected speed rules give either zero or one.

| Rule or predictors | Brier score | Flags | Hits | False | Misses | Unresolved flags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Never flag | 0.1724 | 0 | 0 | 0 | 30 | 0 |
| Raw IFS minimum speed | 0.1609 | 25 | 13 | 11 | 17 | 1 |
| Other region's October event rate | 0.1532 | 0 | 0 | 0 | 30 | 0 |
| Logistic model with minimum speed | **0.1132** | 6 | 6 | 0 | 24 | 0 |
| Also add wind direction components | 0.1138 | 6 | 3 | 2 | 27 | 1 |
| Also add upwind terrain and open water | 0.1664 | 2 | 1 | 1 | 29 | 0 |
| Use the opposite geographic bearings | 0.1196 | 12 | 8 | 4 | 22 | 0 |
| Target station's October event rate | 0.1346 | 0 | 0 | 0 | 30 | 0 |
| Target station's October speed offset | 0.1379 | 33 | 19 | 13 | 11 | 1 |

The best probability score came from minimum speed alone. At the fixed threshold it caught only six of 30 events. Adding direction changed eight decisions while leaving the total number of flags at six.

Adding upwind geography increased error in both regions and in five of the six weeks. Compared with direction alone it added two flags and removed six. Over **all 180 dates**, assigning the same missing outcome to each model in all 64 possible combinations gave an error increase of 0.0484 to 0.0603. The [paired differences](summary/day_flag_changes.csv) bound missing outcomes only. They do not measure uncertainty about future weather.

The southern training stations supplied just six events in 54 complete October days. Removing Cabo Pulmo left one in 34. Northern minimum-speed model flags fell from five to zero, and its Brier score rose from 0.0714 to 0.1494. The northern training stations supplied only three events in 58 days for the southern predictions. These results give little support for applying the models at an unmeasured beach.

## Does local history change the decision?

The last two rows need history at the target. The speed offset adds the station's October mean error to the forecast. It corrected six misses and added two false flags. The two rules agreed on all six unresolved dates.

After seeing the concentration of errors we [specified a follow-up](day_flag_followup.md). Counting each false flag and miss equally, **three of the four net errors avoided came from Cabo Pulmo**. The offset prevented two errors at San Felipe, added one at Playas de Rosarito and left the remaining stations unchanged. Removing one station at a time left between one and five fewer errors overall. [Station comparisons](summary/day_flag_local.csv) keep all predictions fixed.

A portable instrument would let us test whether a local correction learned at the van holds up on later visits. We would need repeat measurements, known exposure and averaging intervals, plus observations from dates without a flag. The atlas keeps its original forecast scores and relocation rules.

## Study record

The [design](day_flag_design.md) uses previously studied [station forecasts](week_match.md) on six Mondays from November 9 through December 14, 2026 at 00 UTC. We scored the following Tuesday through Saturday in local time. The first five runs were retrieved retrospectively. The last arrived before its target hours and used station receipts before December 21 UTC under the earlier revision rules. Actual receipt times remain separate from model initialization.

The [October fits](local_hours_design.md) use four Monday issues beginning October 5 and skip November 2 before evaluation. We trained daily logistic models on complete dates in the **opposite** region. Daily features include the minimum speed and means of the east and north wind components and [speed-weighted horizon and ocean anomalies](exposure.md). Training-only standardization, a fixed ridge penalty of 0.01 and a reversed-bearing check follow the earlier study. Local offsets use complete October hours. We froze all 180 predictions before joining evaluation readings.

These development weeks and sites were already familiar. Stations share weather, measurements may differ in exposure and averaging, and independence from model inputs is unverified. Neither travel value nor the full gust-sensitive flag is an outcome here. The [prospective winter benchmark](protocol.md) remains separate.

### Reproduction

Run the public checks with the standard library.

```text
python -S -m unittest discover -s research -p test_day_flag.py
python -S research/day_flag_chart.py --verify
```

With the original private files, NumPy and Node, run `python research/day_flag.py --verify`. Add `--save` for the detailed local record under `data/experiments/day-flag-v1`. The [script](day_flag.py) checks the clocks, receipt fingerprints, training data, frozen predictions and initial tables before the follow-up. We also reconstructed the inputs from original files, checked all 12 fitted models against their gradients and enumerated the 64 possible missing outcomes.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Observations from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). [Terrain and coastline credits](exposure.md#data-credits-and-spatial-conventions).
