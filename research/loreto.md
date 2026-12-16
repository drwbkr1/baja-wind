# Does the La Paz adjustment work in Loreto?

**December 16, 2026 UTC · Exploratory comparison of station reports**

On the same **104 hours**, an adjustment learned in La Paz reduced the error in predicting the airport's wind difference from **Loreto** by **0.83 mph**. Substituting **Bahía de Loreto** increased the error by **0.72 mph**. The airport reports, forecast, hours and predictions stayed fixed. Only the comparison station changed.

The atlas keeps nearby observations separate from scores and drive advice. This comparison cannot tell us which beach is calmer. It shows why picking a station by distance alone can change what looks like a successful forecast adjustment.

![Against Loreto, the La Paz adjustment lowered mean absolute error in all three weeks. Against Bahía it raised error in each week. The first week has only nine matches.](summary/loreto.svg)

[Design](loreto_design.md) · [Coverage](summary/loreto_coverage.csv) · [Reported gaps](summary/loreto_gaps.csv) · [Prediction errors](summary/loreto_errors.csv) · [Station check](summary/loreto_check.csv) · [Try it in Python](learning.md#48-can-the-station-change-the-answer)

## What changed when we switched stations?

We estimated **airport minus station speed**. A positive gap means the airport reported more wind. All three Loreto locations received the same hourly IFS wind series on each of the three test runs, so the unadjusted forecast always predicted a gap of zero. The table shows mean absolute error in the gap, in mph. Lower is better.

| Station paired with MMLT | Hours | Mean reported gap | Predict a tie | La Paz mean | La Paz mean by hour |
|---|---:|---:|---:|---:|---:|
| Loreto, all matches | 105 | +4.74 | 5.98 | 5.41 | 5.15 |
| Loreto, both stations present | 104 | +4.79 | 6.03 | 5.45 | 5.20 |
| Bahía, both stations present | 104 | −2.92 | 3.89 | 4.56 | 4.62 |

The first row was the planned primary comparison. Loreto and the original La Paz station both carry the ESMA designation. On 105 matches, the hourly estimate ordered the reports correctly 84 times, reversed them 20 times and encountered one observed tie. It still underestimated the average gap by **3.63 mph**.

With both stations present, Bahía reported higher wind than Loreto in **104 of 104** hours, by **7.71 mph** on average. The airport fell strictly between them 62 times. In 71 hours only Bahía exceeded 9 mph. That threshold is relevant to [daytime comfort](operations.md), but it takes a gust forecast as well to assess an hour. No airport gust was reported. No gust was filled in as zero.

The hourly estimate had lower error against Loreto and higher error against Bahía in all three weeks. The same reversal appeared in the 33 same-minute matches, the 86 matches excluding halfway times and the 103 excluding delayed airport reports. These are overlapping checks on the same small sample.

Under the [airport reporting convention](reporting.md), the possible change in error on 104 hours ranged from −0.86 to −0.81 mph against Loreto and +0.65 to +0.80 mph against Bahía. We allowed 0–1 knot for calm and half a knot either way for positive speeds, with a one-knot floor. Each comparison uses the same possible airport reading for both predictions and holds the SMN report fixed. These ranges cover only that reporting assumption. They say nothing about instrument accuracy or future performance.

## Could airport matching explain the size of the difference?

After seeing the 104 comparisons, we removed the airport requirement and the daytime filter. We checked **all shared reporting minutes** across November 9–29 UTC in the same archive snapshot. Of 3,024 possible ten-minute marks, Bahía had 3,012 usable speeds and Loreto just 697. They overlapped at 691 marks. The station timestamps differed by three or four seconds. Their averaging windows are unknown.

- Bahía reported a higher speed **687 times**, lower four times and never tied. The median difference was 7.41 mph. Even the *gust* at Loreto was below the reported wind speed at Bahía in 523 of 691 comparisons.
- The additional matches include the original 104. This check removes one selection rule but still depends on when Loreto reported. Missingness and repeated weather limit interpretation.
- At the scheduled airport matches all 105 Loreto speeds were multiples of 0.36 km/h, compared with 10 of 154 at Bahía. Neither had gusts below its own speed. Of 99 triples with both directions and gusts available, none repeated all three SMN fields across stations. Different reporting increments alone cannot establish independent instrumentation.

The archived [SMN SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php) catalog and headers give −25 m for Bahía (EMA) and 11 m for Loreto (ESMA). Their catalog positions are about 0.51 km apart. The [IMT inventory, entry 12](https://imt.mx/archivos/Publicaciones/PublicacionTecnica/pt498.pdf#page=250) lists 1 m for Bahía. The [CENAPRED inventory](https://www1.cenapred.unam.mx/SUBCUENTA/15a%20SESI%C3%93N%20ORDINARIA/Vulnerabilidad%20de%20estructuras%20puentes/00%20ACTIVIDAD%201/Actividad%201.%20Recopilacion1.pdf#page=55) lists 25.184 m at nearly the same coordinates and gives a 2012 installation date. Those elevations do not establish sensor height or the 2026 installation.

Keep the original coverage exclusion for Loreto and the altitude exclusion for Bahía. We need dated instrument identifiers, calibration, height, exposure, units and averaging records before interpreting these observations geographically. We applied no unit correction beyond converting the stated speeds. The data cannot establish whether the contrast comes from exposure, installation, instrument response or processing.

## How much weather did we actually compare?

The [La Paz comparison](shared_cell.md) supplied the two fixed adjustments. They use 205 paired reports from four weeks beginning October 5, 12, 19 and 26. One adjustment is +1.02 mph throughout. The other uses a separate mean for each nominal UTC hour. We left the November 2 week out and copied the predictions unchanged across cities about 238 km apart by airport position. No Loreto data were used for fitting. The [pilot results](summary/stations.csv) had already shown errors with opposite signs for the two SMN entries. The design was recorded locally before matching the three sources. This was an informed diagnostic, with one comparison group per city.

The November 9, 16 and 23 runs started at 00 UTC. Each included 168 hourly forecasts. We checked the request order, returned model points, receipt hashes, units and all three wind fields, allowing the missing initial gust. We evaluated 16–23 UTC on each date, giving 168 targets across the three weeks. The historical forecast receipts came later than their target dates.

1. We checked all 263 routine MMLT records against [IEM airport text](https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?help). All matched, including 51 calm reports and two corrections. Seven carried the [RTD delay marker](https://www.weather.gov/media/zse/metar_decode_key.pdf#page=2). The exclusion of delayed reports was an additional check.
2. Following the [time rule](airport_matching.md), 155 targets had a unique closest report within 20 minutes. We chose the nearest ten-minute mark to that report, earlier if halfway. A missing speed removed the match. No substitute time was selected. Loreto contributed 9, 49 and 47 matches by week. The first week had only 9 of 56 possible matches.
3. On the 92 nominal targets with an airport and an ESMA match in both cities, the airport reported more wind 77 times in Loreto and 74 times in La Paz. Mean absolute gaps were 6.36 and 2.44 mph. Matching target hours does not align the exact reading times across cities.
4. We also compared Monday–Wednesday and Thursday–Saturday windows. A day needed at least six paired readings. Each day got equal weight for observed differences and the forecasts retained all 24 targets. Loreto qualified in three of six windows, both stations together in two. No window met the same-minute rule. That leaves too little evidence to support a three-day relocation rule.

## Reproduce the results

From the public checkout, use Python with the standard library to test the matching and regenerate the chart.

```sh
python -S -m unittest discover -s research -p test_loreto.py
python -S research/loreto_chart.py
```

The [full replay](loreto.py) requires the [private La Paz inputs](shared_cell.md#reproduction-and-credits), original station snapshot before December 15 at 01 UTC, and the additional IEM receipt from December 15 at 23:53:46 UTC. Its SHA-256 is `37104a1f3963f5ca0b95e50fddb2a99ed375d1050a12fc42a38170b4bbfa1658`. The optional `--fetch` only requests a missing receipt and rejects changed content. The driver reads the archive in a read-only transaction. A separate calculation from the original airport codes, SMN columns and frozen La Paz predictions reproduced all 210 error rows.

```sh
python -S research/loreto.py --verify
python -S research/loreto.py --save
```

- In the tables, `syn` or `esma` denotes Loreto, `bay` or `ema` denotes Bahía. The two `triple` rows hold all three sources fixed. The `common` rows restrict the airport and ESMA pairs to the same nominal hours across cities.
- The `exact` clock matches reporting minutes, even if that minute differs from the forecast hour. The other sensitivity checks remove halfway or delayed reports separately. Rows with 24 targets describe three-day comparisons. Blank error cells indicate no qualifying sample.
- Bias is prediction minus reported gap. Error differences are relative to predicting a tie. A negative difference means lower mean absolute error. For pooled hourly results, each matched hour gets one vote.

The analysis uses modified ECMWF IFS predictions via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [geographic data credits](exposure.md#data-credits-and-spatial-conventions). The full observations, private replay and atlas stay local. The [winter protocol](protocol.md) and reserved locations are unchanged.
