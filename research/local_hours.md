# Do better hourly forecasts identify better drives?

**Retrospective station experiment · December 16, 2026 UTC**

The model using wind speed and time had the lowest average hourly error in two additional weeks. It flagged **none of four clear five-hour gains** after noon setup. A simple threshold on the original forecast found three and also flagged three that fell short. A correction using measurements at each station found all four, with one shortfall and one uncertain result. We lack that history at most camps.

![Speed and time scored 0.168 on hourly error but found zero of four gains. Raw IFS scored 0.211 and found three. Local offset scored 0.227 and found all four.](summary/local_hours.svg)

[Compare hourly errors](summary/local_hours_skill.csv) · [Compare travel results](summary/local_hours_travel.csv) · [Try the Python exercise](learning.md#52-which-model-would-you-drive-on)

## What happened on the northern pair?

In a follow-up inspection, the preferred direction between the two northern stations reversed. With the November 30 forecast, reports favored moving in one direction by 6.83 equivalent hours. With the December 7 forecast, they favored the opposite direction by 23.83. Both comparisons had complete reports. Raw IFS predicted 15 and 21 hours respectively. The speed and time model predicted 2.97 and 4.67. It got the sign right twice and missed the five-hour test twice.

A model can reduce hourly errors by replacing hard yes or no answers with intermediate probabilities. If those probabilities become too similar at the two ends of a trip, the predicted difference can shrink below the threshold. A count of missed opportunities alone also leaves out the cost of unnecessary moves.

## How we checked it

We recorded the [design](local_hours_design.md) before retrieving the two extra forecasts or fitting the models. The historical observation files already existed. The dates are retrospective, and the six stations have featured in earlier work. We kept the [winter evaluation](protocol.md) and reserved location separate.

- **Training.** Use the four October Monday 00 UTC forecasts, next Tuesday through Saturday, 9 AM to 5 PM local time excluding 5 PM. There were 928 complete station hours out of 960. For northern predictions fit on 451 southern hours, and for southern predictions fit on 477 northern hours. Omit November 2. Keep November 9, 16 and 23 as a familiar development comparison. Freeze predictions before matching evaluation outcomes.
- **Observations.** Count the six scheduled ten-minute reports in each hour. A pass is a reported speed at or below 9 mph. The two extra issues have 470 complete hours out of 480 and 48 missing reports. For hourly error, average the squared difference between each probability and each individual zero or one on the complete hours. A half probability facing three passes and three misses scores 0.25. Squaring the error against their mean would give zero.
- **Forecasts.** Compare the raw IFS threshold, hourly rates and logistic models. Use forecast speed, then add local hour and day, then east and north wind components, then the [upwind horizon and ocean features](exposure.md). Reverse the exposure bearings as a diagnostic. Use training-only standardization and the same slope penalty in each fit. Separately try two methods that need observations at the target station, an hourly rate and a mean speed correction followed by the threshold. A hard decision enters the hourly test as probability zero or one.
- **Travel.** For each of four pairs within 200 km, consider both directions in each week. Staying has 40 slots. Moving with noon setup has 37. Sum forecast probabilities in those slots and subtract the staying total. Flag a move at five extra equivalent hours. Six passing reports count as one equivalent hour. They cannot establish a continuous hour outdoors.
- **Uncertainty.** Give every missing report both possibilities. For a lower gain use the fewest passes possible at the destination and the most at the origin. Reverse that for the upper gain. Of the 16 starts, eight had missing reports affecting the gain. Only one straddled the 30-report threshold. Four definitely met it and eleven fell short. The ranges below describe missing data. They do not measure sampling uncertainty.

## Which inputs helped?

The planned comparison tested adding upwind exposure to the model with direction. Lower Brier error is better.

| Evaluation | Complete hours | Direction | With exposure |
|---|---:|---:|---:|
| November 30 issue | 236 | 0.1917 | 0.2044 |
| December 7 issue | 234 | 0.1625 | 0.1946 |
| Both weeks | 470 | 0.1772 | 0.1996 |
| North only | 240 | 0.1492 | 0.2021 |
| South only | 230 | 0.2063 | 0.1968 |

The southern improvement did not carry over to the north. Even reversing the bearings gave a lower pooled error (0.1738) than the intended exposure (0.1996). This small panel offers little support for applying the terrain adjustment at an unmeasured beach.

Two other checks show how fragile the ordering is.

- Dropping Cabo Pulmo from the southern training set left 291 hours. On exactly the same 240 northern hours, speed-only error rose from 0.1263 to 0.1702, crossing above raw IFS at 0.1306. Southern predictions were identical.
- The northern clock change shifts the last hour to 00 UTC the next day. For speed and time, error was 0.1366 in the 210 hours shared with the [earlier UTC window](sampling.md) and 0.1013 in the 30 added hours. Speed alone scored 0.1279 and 0.1154 respectively. The smaller slice is only one hour a day.

## How much did the calls buy?

These are average equivalent hours over staying across **all 16 starts** with noon setup. Uncalled trips contribute zero. Gains on trips falling short of five hours still count at their actual value.

| Method | Calls | Met five | Short | Uncertain | Average extra hours |
|---|---:|---:|---:|---:|---:|
| Stay everywhere | 0 | 0 | 0 | 0 | 0 |
| Switch everywhere | 16 | 4 | 11 | 1 | −2.46 to −0.58 |
| Raw IFS | 6 | 3 | 3 | 0 | 1.85 to 2.35 |
| Speed alone | 1 | 1 | 0 | 0 | 1.49 |
| Speed and time | 0 | 0 | 0 | 0 | 0 |
| Add direction | 2 | 1 | 1 | 0 | 0.02 to 0.32 |
| Add exposure | 2 | 0 | 2 | 0 | −0.18 to 0.13 |
| Local hourly rate | 4 | 1 | 2 | 1 | 0.76 to 1.64 |
| Local speed offset | 6 | 4 | 1 | 1 | 3.73 to 4.17 |

Changing setup matters. With 9 AM setup there were six definite opportunities and the speed and time model found two in four calls. With 3 PM setup it found none of four. The earlier three development weeks also give a different picture. At noon, the local hourly rate and the local offset each found four of eight opportunities. Their respective average gains were 1.89–2.50 and 1.38–1.88 hours over 24 starts.

Both directions reuse stations and weather. The two new issues provide only two weather windows. The test excludes gusts, road feasibility, travel expenses, nights, personal comfort and conditions at camp. Station siting, sampling intervals and independence from forecast assimilation remain uncertain. **No changes to scores or relocation rules follow.** Test whether a simple local correction can retain the right magnitude on additional independent weather episodes with comparable instruments at both ends before trying more predictors.

## Reproduction

From the repository root, use Python with NumPy to fit a toy model. The chart and public table checks also work with standard Python alone.

```sh
python research/local_hours.py --demo
python -S research/local_hours_chart.py
python -m unittest discover -s research -p test_local_hours.py
```

The full [analysis](local_hours.py) requires the frozen private pilot files, station hold registry, [exposure profiles](exposure.md), both extension receipts and responses, NumPy and Node. The original run used Python 3.12.10, NumPy 2.5.1 and Node 24.15.0 with time zone data 2026a. The acquisition option records missing historical files at public stations. A fresh download cannot reproduce the original retrieval timestamps. Verification requires the archived receipts. It checks the local clock against the atlas and compares all 504 error rows and 924 travel rows with the published files.

```sh
python research/local_hours.py --verify
python research/local_hours.py --save
```

Select one period, issue, sector and donor set before comparing methods. The `all` rows pool the dated rows. The `omit_cabo_pulmo` rows hold northern cases fixed. The hourly table splits northern days into `overlap` and `added`. In the travel table, `bounded` counts starts whose gain has a range. The `unresolved` column counts only **called** moves crossing the threshold. The `switch` row includes every start.

Modified ECMWF IFS via the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted units, fit probability models and compared station pairs. Reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). See [geographic data credits and terms](exposure.md#data-credits-and-spatial-conventions) for Copernicus WorldDEM-90 and GSHHG. No source reports, geographic profiles, camp locations or personal trips are included.
