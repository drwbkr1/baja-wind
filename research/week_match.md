# Does getting the week right help us decide to move?

**It helped most between San Quintín and San Felipe.** In six weeks of station comparisons, the raw forecast suggested moving five times between them, twice in one direction and three times in the other. Four moves cleared the five-hour target in the reports. Matching forecasts to the right week was worth **5.29 to 7.49 equivalent hours per start** compared with assigning the same forecasts to other weeks.

Between La Paz and Todos Santos, the forecast favored moving from La Paz to Todos Santos every week. None of the six moves cleared the target. Switching the forecast dates changed the hourly errors but left every decision intact.

![Hourly threshold error fell for all four pairs. Matching weeks improved travel gains at two pairs, made no difference at one and reduced gains at one.](summary/week_match.svg)

[Original design](week_match_design.md) · [Follow-up by pair](week_match_followup.md) · [Pair results](summary/week_match_pairs.csv) · [Practice in Python](learning.md#94-would-the-wrong-week-change-the-decision)

## How the test works

Suppose one station is usually calmer. A rule that always chooses it can do well without knowing anything about the coming week. To isolate what the dates add, we reassigned **whole forecast weeks**. Each assignment used every forecast exactly once and put every forecast on a different week. The same switch applied to all six stations, keeping the day, local hour, site, forecast lead and neighboring weather together. Each method proposed exactly as many moves as before.

There are 265 ways to make that swap with six weeks. We compared the correct match with their average. Some swaps use forecasts from the future. They serve only as a diagnostic. All 265 reuse the same six weather weeks.

We followed the [five-day station experiment](local_hours.md) for Tuesday through Saturday, 9 AM to 5 PM local time. Both ends of each pair get a turn as the starting point. Staying keeps 40 hourly slots. A move with noon setup keeps 37 at the destination. The speed screen calls for moving if it predicts at least five additional qualifying hours.

A ten-minute report qualifies at a sustained speed of 9 mph or below. Six qualifying reports count as one equivalent hour. They can occur at different times. They cannot establish continuous calm. This comparison excludes gusts, nights, driving distances, expenses, access and subjective comfort. The atlas applies additional checks. **No operational recommendation or scoring rule changed.**

## What the average hides

| Raw IFS | Starts | Proposed moves | Met target | Fell short | Unresolved | Gain over staying per start | Gain from matching dates per start |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Northern pair | 12 | 5 | 4 | 1 | 0 | +4.83 to +7.04 | +5.29 to +7.49 |
| Three southern pairs | 36 | 13 | 3 | 9 | 1 | −1.17 to −0.37 | −0.47 to −0.18 |
| All pairs | 48 | 18 | 7 | 10 | 1 | +0.33 to +1.49 | +0.97 to +1.74 |

Both gain columns use equivalent hours. An unchanged stay contributes zero. The first compares the correctly dated decisions with staying everywhere. The second subtracts the average result of the same decisions on the wrong weeks. Correct dating can help even when staying would have done better.

The pooled raw result exceeded 247 of the 265 reassignments even under the least favorable missing readings. Two did better than the correct match. Sixteen comparisons were unresolved. Each time we removed a week from both sides, the pooled advantage remained positive. The southern result came close to zero when we removed the last week, ranging from −0.27 to +0.01 hours.

We examined the pairs **after seeing the regional split**. The northern region's third station contributes to regional hourly scores but has no qualifying drive. Using only each pair's two endpoints, correct timing reduced hourly threshold errors in all four comparisons. For travel it helped on two pairs, did nothing on one and cost 0.99 to 1.86 hours per start on Cabo Pulmo and La Paz. All three southern pairs share stations. The pairs and the two starting directions are dependent.

## What did learning from wind and terrain add?

The [October fits](local_hours_design.md) stayed fixed. The logistic models learned from the opposite region. The local rate and local offset require past observations at the target station. The local rate repeats its usual pass probability at each hour. The offset adds October's mean observed minus forecast speed to each new forecast before applying the threshold.

| Predictor | Hourly error | Moves meeting target / calls | Hours over staying per start | Hours from matching dates per start |
| --- | ---: | ---: | ---: | ---: |
| Raw IFS | 0.253 | 7 / 18 | +0.33 to +1.49 | +0.97 to +1.74 |
| Speed and clock | 0.183 | 1 / 4 | −0.44 to −0.20 | −0.03 to +0.27 |
| Add direction | 0.190 | 3 / 8 | −0.16 to +0.19 | +0.93 to +1.42 |
| Add upwind terrain and water | 0.204 | 2 / 7 | +0.69 to +1.01 | +0.22 to +0.45 |
| Reverse the exposure bearings | 0.184 | 3 / 8 | +0.57 to +0.86 | +1.01 to +1.49 |
| Local hourly rate | 0.196 | 6 / 12 | +1.85 to +2.45 | 0 |
| Local speed offset | 0.264 | 10 / 16 | +2.44 to +3.45 | +0.94 to +2.06 |

Hourly error is the mean squared probability error against each binary report in the 1,387 complete hours out of 1,440. Lower is better. Across the 48 starts, 15 opportunities definitely met the target. The speed and clock model missed 14. Local history alone earned substantial gains in the south despite making the same calls every week.

Adding geography increased the pooled gain over staying relative to direction alone, yet **less of that performance depended on matching the week**. The geography model never called for a move in the north, including after removing Cabo Pulmo as a donor. Reversing the bearings produced a larger timing effect than the intended features. These results give little support for treating the learned effect as reliable evidence of upwind shelter. A simple offset remains worth testing where past measurements exist. Its average advantage from matching dates in the south alone ranged from −0.51 to +0.24 hours.

## Evidence and gaps

The six Monday 00 UTC issues run from November 9 through December 14, 2026. The first five are retrospective. Their hourly scores and move counts reproduce across all original methods, regions and donor sets used here. The final station forecast arrived December 14 at 22:28:59 UTC, before Tuesday's first target at 16 UTC. All 48 decisions were fixed before joining the evaluation readings. The earlier weeks and some December outcomes had already appeared in other analyses. This is exploratory work, separate from the [winter benchmark](protocol.md).

We used the six original stations, verified distinct land grid points and the atlas's local clocks. The final week uses the [archived December receipts](start_update.md) strictly before December 21 UTC. We retained gaps, duplicate checks, location holds and revision rules. The final week had **180 missing reports out of 1,440**. At San Felipe 144 were missing, covering all three daytime windows December 17–19. The last usable speed in the eligible files was December 17 at 12:20:05 UTC. We cannot infer the cause. Removing December 14 leaves the northern effect at +6.62 hours per start.

The December 14 issue proposed four raw moves in eight starts. Two cleared the target and two fell short. One definite opportunity was missed. The gain over staying ranged from −0.85 to +3.17 hours per start.

Ranges allow each missing report to pass or fail. We first combine how many times the same report enters each difference. If both decisions use it equally, even a missing value cancels. This also handles trips sharing a station. We used all starts for the decision comparison, including those with missing reports. The ranges describe missing observations only. Six weather weeks cannot quantify generalization to new sites, resolve instrument exposure or prove that the reports are independent of model assimilation.

## Reproduce the analysis

[All methods and omissions](summary/week_match_comparison.csv) · [Individual weeks](summary/week_match_weekly.csv) · [Pair follow-up](summary/week_match_pairs.csv) · [Analysis code](week_match.py)

Select `omitted=none`, `donors=all` and one sector in the comparison table. Each dated omission removes that week from predictions and observations, leaving 44 possible reassignments. The pair table also reports call direction. In the weekly table each row covers a single correctly dated issue. The `difference` columns measure matched minus mismatched gains. The `brier_reduction` column uses mismatched minus matched error so positive values favor correct timing in both comparisons.

Run the synthetic checks and verify the figure from the public tables with Python.

```text
python -S -m unittest discover -s research -p test_week_match.py
python -S research/week_match_chart.py --verify
```

With the original private [five-day inputs](local_hours.md#reproduction), December station archive, NumPy and Node, run `python research/week_match.py --verify --save`. It checks the frozen forecast choices and earlier results, then saves a detailed private record. No new downloads are needed.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Baja Wind converted units, fit models and compared weeks. Observations from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). [Terrain and coastline credits](exposure.md#data-credits-and-spatial-conventions).
