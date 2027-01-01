# Did a bigger forecast gain deliver more hours of light wind?

**Stage 156 · January 1, 2027 UTC · Exploratory station study**

Seven hypothetical drives promised at least twelve extra hours. The Monday forecast put their average gain at **18 hours**. Station reports put it between **1.7 and 4.1 hours**. Three clearly gained at least five hours. Three definitely lost time. The seventh fell short of five hours, and missing readings leave even the sign of its gain uncertain. The biggest forecasts gave little assurance on their own.

![Mean predicted and measured changes for the seven largest Monday forecasts. The northern trips averaged a gain and the southern trips averaged a loss.](summary/gain_size.svg)

These are historical station comparisons. The [December campsite study](drive_retention.md) checked whether a gain survived a forecast update. Here we checked light wind at both ends of a trip. The locations, weeks and wind test differ, so the two results cannot be combined into a success rate for campsite recommendations.

Open **Menu → Wind research → Station trips** in the [atlas](operations.md#wind-research) or open [the standalone chart](gain_view.html) locally. Try changing the minimum gain from twelve hours to five. The chart averages over drives. **Would moving less often help?** averages over all starts, including the ones where we stay.

## Was the forecast better than staying?

The original forecast counts daytime hours at or below 9 mph. The station measure gives one equivalent hour for six qualifying ten-minute reports, which may be scattered through the stay. A positive number means more time in light wind than staying. We compare 40 hours at home with 37 after noon setup on the first day away.

| Monday IFS gain | Starts | Mean prediction | Mean from station reports | Clearly gained 5 h | Clearly lost time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Below zero | 21 | −13.2 h | −3.5 to −2.2 h | 6 | 9 |
| 0 to below 5 h | 5 | +1.4 h | −10.4 to −9.3 h | 1 | 4 |
| 5 to below 8 h | 2 | +6.0 h | −3.9 to −3.3 h | 0 | 1 |
| 8 to below 12 h | 5 | +10.2 h | +3.7 to +4.7 h | 2 | 2 |
| 12 h or more | 7 | +18.0 h | +1.7 to +4.1 h | 3 | 3 |

Each range covers missing readings. One trip with a prediction between five and eight hours could have cleared five hours. We counted it as unresolved. A trip that falls short can still gain some time.

Across the seven largest predictions, the average measured advantage over the seven other qualifying trips was between −0.74 and +2.60 hours. This comparison mixes different routes. All four northern proposals reached twelve predicted hours. The remaining ten proposals came from the south. Within the south alone, the three largest averaged **7.75 to 14.29 fewer hours** than the other seven. With one northern and three southern pairs we cannot generalize to either coast or recommend different regional rules.

## Could it identify the better week for the same route?

For each of eight directed routes we compared every pair of the five weeks. Which week promised a larger gain over staying? Was it also larger in the reports? This keeps the route fixed even when a station tends to be calmer than its neighbor.

- In the north, Monday IFS got 16 comparisons right and reversed four.
- In the south it got 22 right, reversed 24 and tied on six. Missing reports left eight unresolved.
- Across both regions the forecast was right on 38, reversed on 28 and tied on six, with eight unresolved. The Tuesday update got 37 right and reversed 30. It tied on two, leaving eleven unresolved.
- Requiring both Monday gains to reach five hours left just 18 comparisons across four directed routes. Nine were right, four reversed, two forecast ties and three unresolved.

A comparison that reuses a week or reverses the route shares weather and instruments. These 80 comparisons come from only five weather weeks. Leaving one station pair out at a time gave 22 to 36 correct orders and 12 to 28 reversals. In two of the four checks, reversals outnumbered correct orders. Removing the first week left 18 right and 18 reversed.

## Would a stricter rule have helped?

Staying every time gives zero change. Suppose we move whenever the forecast gain reaches the minimum. The outcome of interest is still a measured gain of five hours. Missed means the rule declined a clear five-hour opportunity. The final column charges an additional five hours per move for effort, a hypothetical cost beyond the setup time already deducted.

| Minimum | Drives out of 40 | Met 5 h | Missed | Hours per start vs staying | With extra cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 h | 14 | 5 | 7 | +0.57 to +1.15 | −1.18 to −0.60 |
| 8 h | 12 | 5 | 7 | +0.76 to +1.31 | −0.74 to −0.19 |
| 12 h | 7 | 3 | 9 | +0.30 to +0.72 | −0.58 to −0.15 |

Moving from five to eight predicted hours gained 0.16 to 0.20 equivalent hours per start. Omitting the first week reversed that result. Requiring twelve instead of five lost 0.27 to 0.43 hours per start. Omitting the third week reversed that result too. With the extra cost, all three rules lost to staying on the original Monday forecast. **Keep the atlas thresholds unchanged.** The atlas also evaluates gusts, overnight conditions, distance and consistency across days.

## Did the fitted models help?

The [October models](local_hours_design.md) had the same 40 starts. Fitted models trained in the opposite region can use wind, time and the terrain and ocean along the predicted wind direction. Two local benchmarks require prior observations at the target. We counted every comparison including a forecast tie when the method gives no preference.

| Monday method | Better week correct / reversed | Forecast ties / uncertain | Moves at 5 h | Met 5 h | Hours per start |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original IFS | 38 / 28 | 6 / 8 | 14 | 5 | +0.57 to +1.15 |
| Other region's hourly rate | 0 / 0 | 80 / 0 | 0 | 0 | 0 |
| Wind speed | 49 / 20 | 0 / 11 | 2 | 1 | +0.50 to +0.65 |
| Speed and time | 49 / 20 | 0 / 11 | 1 | 0 | −0.10 to +0.05 |
| Add direction | 47 / 22 | 0 / 11 | 5 | 2 | +0.25 to +0.52 |
| Add terrain and ocean | 45 / 24 | 0 / 11 | 5 | 1 | +0.48 to +0.79 |
| Reverse exposure bearings | 49 / 20 | 0 / 11 | 6 | 2 | +0.34 to +0.61 |
| Local hourly rate | 0 / 0 | 80 / 0 | 10 | 5 | +1.44 to +2.15 |
| Local speed correction | 49 / 20 | 1 / 10 | 13 | 8 | +2.32 to +2.79 |

The speed and time model ordered more weeks correctly than IFS yet called only one move, which fell short. Adding geography gave fewer correct orders than direction alone or the reversed bearings. A fixed local hourly rate could never distinguish weeks but did well by favoring particular locations. This makes local history an important benchmark wherever it exists. We have no evidence here that fitting a new beach from distant stations improves the drive decision.

## What went into the comparison?

The [design](gain_size_design.md) fixed the analysis before these group counts. Both [daily forecast runs](drive_update.md) cover the same Tuesday through Saturday at 9 AM to 5 PM local. Historical Monday runs span November 9 through December 7, 2026. We assume those runs were available. The later December 14 pair missed the receipt cutoffs. We excluded it without substituting another forecast. The six stations supplied 7,104 of 7,200 scheduled readings, including one station without a trip partner.

For each difference, we combined all uses of the same reading before assigning missing values. A missing report can favor one drive and hurt another. The bounds describe this missing information alone. They do not quantify uncertainty about other weeks. A station may differ from the van site, and the forecast model may have used station reports. Gusts, roads, access and sleep quality remain outside the station comparison. This reuses autumn development cases and leaves the winter evaluation sealed.

## Reproduce the results

- [Gain groups](summary/gain_size.csv) and [differences in mean gain](summary/gain_difference.csv) compare the largest group with drives gaining five to below twelve hours. Empty bounds mean one group was absent.
- [Ordering](summary/gain_order.csv) uses `all` or `both5`. [Travel outcomes](summary/gain_minimum.csv) use all starts. The `change` fields compare with five hours on the same starts. Select `omit=none` for the main sample. Week omissions follow calendar order and pair omissions use fixed unordered station pairs.
- Try the [Python exercise](learning.md#156-how-much-does-a-move-cost). The public files suffice for the following checks.

```sh
python -S research/gain_size_view.py --verify
python -S -m unittest discover -s research -p test_gain_size.py
```

With the original private [station archive](drive_update.md#how-to-read-and-reproduce-the-results), NumPy and Node, run `python research/gain_size.py --verify`. The [script](gain_size.py) rechecks receipts, calendar alignment and frozen predictions before matching reports. Add `--save` to retain a private replay record. A separate recount from scheduled minutes and the original forecast files reproduced the raw forecasts and checked all four tables using signed arrays. Use `node research/check_gain_view.js` with the built atlas and existing Playwright environment.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Baja Wind converted units and compared modeled gains with station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). [Terrain and coastline credits](exposure.md#data-credits-and-spatial-conventions).
