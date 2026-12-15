# Would the wind advantage last long enough to matter?

**Autumn development study · December 15, 2026 UTC.** Using six readings per hour instead of one kept the same station ahead in all 14 complete three-day comparisons. It changed whether the lead reached three hours in **three of the 14**. Two leads shrank below the threshold and one grew past it. An accurate ranking alone gives a camper little information about how much time the drive could buy.

### What counts as an hour?

The [atlas](operations.md#stable-relocation-plans) requires at least three extra comfortable hours on a three-day plan, along with other conditions. At its default settings, wind above 9 mph alone pushes the hourly score below 80. We can test that part using sustained speed. A gust can still disqualify an hour. These results exclude gusts, travel time, setup, night conditions and personal comfort.

Imagine readings of 8, 8, 10, 12, 9 and 8 mph. The first reading passes. Four of the six pass, worth two thirds of one **equivalent hour**. We don't know how long each reading represents. We cannot say someone experienced 40 calm minutes.

Of 720 distinct station hours in the paired comparison, 708 had all six reports. Of 504 passing at minute zero, **109** had a later reading above 9 mph. Of 204 starting above 9 mph, **81** later passed. That leaves 190 mixed hours in 708. Counting each station hour once avoids giving a station extra weight when it appears in two pairs. [Within-hour counts](summary/sampling_within.csv)

### How sensitive was the choice?

| Reports required at both stations | Windows retained | Leads ≥3 h with one reading | With six | Crossings | Mean change in gap |
|---|---:|---:|---:|---:|---:|
| All eight hours each day | 14 / 24 | 13 | 12 | 3 | 1.63 h |
| At least six hours each day | 22 / 24 | 21 | 18 | 5 | 1.50 h |
| Both clock conventions complete | 11 / 24 | 11 | 9 | 2 | 1.38 h |

The gap is the first station's qualifying hours minus the second's. The final column averages the **absolute** change in that gap. No pair reversed its ranking or tied under either counting rule. In the main comparison, the two lost leads were in the south and the new one was in the north. Only eight of 18 southern comparisons were complete, against all six in the north. Comparing models on the complete windows increases the north's share.

The main six-reading count uses minutes 00 through 50. For the last row, we also tried the preceding 50 minutes through minute zero on the same 11 windows. Switching between these two six-reading intervals changed the gap by 0.79 hours on average. It changed no three-hour verdict. The station records alone cannot settle the intended averaging period. [All clock comparisons](summary/sampling_changes.csv)

### Which predicted leads held up?

![Outcomes for six forecasts on the same 14 three-day windows](summary/sampling.svg)

A **call** means the forecast favored one station by at least three qualifying hours. Green means the observed lead reached three in that direction. Yellow means the station led by less. Red means the other station did better. Gray means the forecast gap was too small to favor either. These are hypothetical station comparisons. The atlas made no relocation recommendations from them.

| Forecast | Right / wrong / tied rank | Mean gap error | Confirmed / called | Missed of 12 observed leads |
|---|---:|---:|---:|---:|
| Unadjusted ECMWF IFS | 6 / 7 / 1 | 10.25 h | 5 / 10 | 7 |
| Direction model | 7 / 6 / 1 | 9.80 h | 6 / 10 | 6 |
| Direction with geography | 8 / 6 / 0 | 9.35 h | 7 / 11 | 5 |
| Local speed offset | 10 / 4 / 0 | 6.73 h | 10 / 14 | 2 |
| Local mean speed by hour | 10 / 4 / 0 | 8.08 h | 8 / 14 | 4 |
| Local frequency by hour | 12 / 2 / 0 | 7.55 h | 3 / 4 | 9 |

The table uses the complete windows and six readings starting at minute zero. Gap error averages the absolute difference between forecast and observed signed gaps. Predicting a four-hour advantage at A when B led by six makes a ten-hour error. A call for the opposite station also counts as missing a real lead. Hence the final column and the number of wrong calls can overlap.

**Local history helped with ranking.** Past frequency sums the historical chance of passing at each hour. It picked the better station 12 times, yet missed nine qualifying leads. The simple offset called a lead every time, including four in the wrong direction. Both require measurements that may be unavailable at a new beach. With the less strict coverage rule, frequency had a lower gap error than the offset (6.29 versus 6.85 hours). The ordering by error depends on coverage.

**The geography result was fragile.** Across the same six complete northern comparisons, the combination of terrain and direction ranked three correctly and three incorrectly. Removing Cabo Pulmo from the southern training stations produced five forecast ties and one wrong choice in the north. [The earlier mean-speed study](exposure.md) found sensitivity to this station too. With three weeks of shared weather, these comparisons provide little evidence for generalizing to new camps or winter.

**Decision.** Keep the current atlas scores and relocation rules. Preserve the individual reports for future work and separate the question of which location wins from the question of whether its lead covers a trip. A useful follow-up needs more weather episodes, known instrument timing, comparable gust measurements and observations relevant to the camps. Keep the [winter study](protocol.md) unchanged.

### How to reproduce the comparison

The [design](sampling_design.md) fixed the comparisons before these within-hour counts were calculated. The autumn pilot had already been studied. The file hash detects changes and has no independent registration timestamp.

- The [analysis](sampling.py) verifies the private pilot receipts, station holds, coordinates, model cells, units and clocks. It matches all 1,008 nominal test slots, including missing readings, to the previous study. It reuses the frozen predictions, including refits without Cabo Pulmo. The only new predictor uses training-period frequencies by station and UTC hour.
- Six stations contributed to the models and five to the four pairs within 200 km. Each November 9, 16 and 23 issue at 00 UTC contributes days 1–3 and 4–6 at 16 through 23 UTC. These times are common across stations and can differ from the app's local daytime. Downloads came after the dates studied. Observations may differ in exposure, height or averaging. Independence from model inputs remains unverified.
- Predictions use all 24 targets regardless of later observation gaps. For the relaxed check only, average the simultaneous complete hours within each day and multiply by eight. The same reports support both references. No missing reading counts as calm.
- [Method results](summary/sampling_methods.csv) use `six` for all original stations and `omit_cabo_pulmo` for the sensitivity study. Select `all`, `complete` and `forward` for the table above. The other clocks are `nominal` and `backward`. The `both` model includes upwind hills and over-water exposure. Rows overlap across regions, clocks and coverage rules.

From the root of a public checkout, run the tests and regenerate the [figure](sampling_chart.py) using the standard library.

```powershell
python -S -m unittest discover -s research -p test_sampling.py
python -S research/sampling_chart.py
```

With the original private pilot, station archive and saved transfer report, run `python -S research/sampling.py --verify` to compare all three public tables. Use `--save` for a separate content-addressed local record or `--csv methods` to print the forecast table. The script makes no downloads. The [Python exercise](learning.md#34-did-the-three-hour-lead-hold) uses only public counts.

Modified ECMWF IFS via Open-Meteo and station data from SMN CONAGUA SIVEA. The models use Copernicus GLO-90 and GSHHG. See [data credits, licenses and spatial conventions](exposure.md#data-credits-and-spatial-conventions). Only aggregate study results are published.
