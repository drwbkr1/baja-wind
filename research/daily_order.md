# When two forecasts agree, do they pick the calmer station?

**Stage 149 · January 1, 2027 UTC · Retrospective development study**

When Monday and Tuesday picked the same station, that station was calmer in **51 of 79** comparisons. When they picked different stations, Tuesday was right in **7 of 17**. Even with agreement, the chosen station averaged at least 2 mph more wind in 15 of the 79 comparisons. Treat agreement as context when weighing a move. Both runs can miss local conditions.

![The same pick was correct 51 times, windier by less than 2 mph 13 times and windier by at least 2 mph 15 times. A switched pick was correct seven times with two small misses and eight larger misses.](summary/daily_order.svg)

[Design](daily_order_design.md) · [Follow-up](daily_order_followup.md) · [Atlas comparison](operations.md#did-the-previous-forecast-agree) · [Try it in Python](learning.md#149-when-is-the-newer-forecast-right)

## What counts as agreement?

Take a pair of weather stations. Use Monday's forecast to pick the station with the lower mean speed from 9 AM to 5 PM on a particular day. Repeat with Tuesday's forecast for the same day. Compare the choices against simultaneous reports at both stations. Each date counts once for that pair, regardless of travel direction or whether the atlas would suggest a drive.

The region, size of the lead and observation coverage matter. Of 100 possible comparisons, four had too few matching reports. On the remaining 96 there were no ties.

| Tuesday forecast | Both picked the same station | Tuesday switched stations |
|---|---:|---:|
| All eligible comparisons | 51/79 | 7/17 |
| Predicted gap below 2 mph | 16/27 | 6/15 |
| Predicted gap at least 2 mph | 35/52 | 1/2 |
| Northern pair | 15/22 | 0/3 |
| Three southern pairs | 36/57 | 7/14 |
| Tuesday through Thursday | 33/51 | 1/7 |
| Friday and Saturday | 18/28 | 6/10 |

Each cell is the number of correct Tuesday picks divided by the eligible comparisons in that group. Rows overlap. Only two of four switches with a large forecast gap had sufficient reports. We use 2 mph as a descriptive split from the [pilot](feasibility.md), separate from the error magnitudes in the [paired study](paired_errors.md).

A smaller forecast lead does not necessarily reverse a choice. Where both runs agreed, Tuesday was right 24 of 40 times when the lead shrank and 27 of 39 times when it grew. Even when agreement picked the calmer station correctly, the measured advantage was smaller than Tuesday predicted in 24 of 51 cases.

**The mix of comparisons matters.** The pooled difference in correct picks was 23.4 percentage points. Weighting the four pairs equally gave 23.9 points. Comparing only within the same pair and Tuesday gap band gave 15.6 points. Only six of eight groups contained both agreements and switches, covering 50 agreements and 17 switches. Removing the first week alone left 45/66 versus 6/10. The small denominators and shared weather limit inference.

[Coverage and sensitivity counts](summary/daily_order.csv) · [Matched comparisons](summary/daily_balance.csv)

## Was the update better than a simpler choice?

A weather model can get the size of the wind difference closer and still pick the wrong side. Tuesday lowered average error slightly compared with Monday. It corrected seven decisions and spoiled ten. Repeating Sunday's observed preference did about as well as either forecast.

| Method | Correct out of 96 | Mean absolute error in the wind gap | Mean extra wind at the chosen station |
|---|---:|---:|---:|
| Tuesday IFS | 58 | 4.10 mph | 1.46 mph |
| Monday IFS | 61 | 4.15 mph | 1.30 mph |
| Repeat Sunday | 59 | 4.00 mph | 1.38 mph |
| Fixed October preference | 65 | 3.46 mph | 1.24 mph |
| Tuesday IFS with station corrections | 72 | 3.24 mph | 0.66 mph |

Extra wind is zero for a correct choice. Otherwise it equals the measured difference between the windier and calmer stations. It measures the cost of choosing the windier station in mph. Travel effort, gusts, shelter at a van and subjective comfort are outside this test.

Sunday is the most recent full local daytime window completed in both regions before Tuesday's 00 UTC initialization. Its observed difference was available in the historical file for all comparisons. We cannot establish real-time availability, and Sunday can include information after Monday's initialization. The fixed preference uses average speed for each clock hour in four October training weeks. The station correction adds each instrument's October mean observed-minus-forecast speed to every Tuesday forecast hour and floors at zero before averaging. The October forecasts had longer leads. Both local methods require measurements at the **same instruments**.

[All methods by agreement](summary/daily_methods.csv)

## What did the local correction learn?

After seeing the pooled results, we checked whether the correction added anything beyond a station's typical wind. We kept the October estimates fixed. This [follow-up](daily_order_followup.md) is exploratory.

| Station pair | Tuesday | Fixed October | Corrected Tuesday |
|---|---:|---:|---:|
| Cabo Pulmo and La Paz | 11/23 | 22/23 | 19/23 |
| Cabo Pulmo and Todos Santos | 19/25 | 7/25 | 17/25 |
| La Paz and Todos Santos | 13/23 | 16/23 | 18/23 |
| San Quintín and San Felipe | 15/25 | 20/25 | 18/25 |

The correction repaired 19 raw mistakes and introduced five. It beat raw Tuesday on three pairs. Against fixed October it gained seven correct choices overall. **Omitting Cabo Pulmo and Todos Santos reversed that advantage**, leaving 55/71 for corrected Tuesday and 58/71 for fixed October. Leaving out La Paz, correction still gained one correct choice over raw Tuesday, yet mean extra wind rose from 0.52 to 0.61 mph.

To isolate the weather week, we reassigned entire forecast weeks together across all stations. We kept the day within the week and the evaluation dates fixed. There are 44 assignments in which every week is misplaced. Their average corrected score was 61.25 correct, compared with 72 on the right dates. Average extra wind rose from 0.66 to 1.31 mph on the misplaced weeks. The northern pair contributed 6.5 of the 10.75 additional correct choices from matching dates. The fixed preference stayed at 65 under every assignment. Correct dating helped the pooled corrected forecast after each single week was removed. Some assignments use future weather. They serve only as a diagnostic.

[Paired changes and omissions](summary/daily_correction.csv) · [Whole-week comparison](summary/daily_shifts.csv)

## Evidence and limits

We checked 4,800 scheduled pairs of ten-minute readings at four pairs of stations within 200 km. We matched 4,608 at the same UTC minute. Of 800 forecast hours, 766 had at least four paired readings. The main comparison requires at least six such hours per day, weighting the hourly differences equally. All eight forecast hours remain in the prediction. With all 48 report pairs required, agreement picked correctly 43/62 times versus 6/14 switches. With only the top of each hour and six required hours, the figures were 50/77 and 7/17.

The five Monday starts ran from November 9 to December 7, 2026. Each supplied Tuesday through Saturday local dates. The archived Tuesday runs were initialized 24 hours after Monday. The atlas compares consecutive 12-hour runs. We excluded the late December 14 week. Dates do not overlap between weeks, but the four pairs share dates and three southern pairs share stations. The forecast panel has six distinct model cells and five instruments contribute to these pairs. The sixth has no eligible neighbor. Reading times, averaging, exposure, height and possible assimilation into IFS limit interpretation.

We have used these weeks before. The co-located correction is worth testing on fresh data, particularly at pairs where the usual winner changes. We cannot transfer the measured improvement to a new beach. The live atlas clarifies the [wind-based drive limit](operations.md#did-the-previous-forecast-agree). The scores, alert rules, saved plans and [winter protocol](protocol.md) remain unchanged.

## Reproduce

With the public checkout, run `python -S -m unittest discover -s research -p test_daily_order.py` and `python -S research/daily_order_chart.py --verify`. The figure uses only public aggregates. Pair numbers follow the order above. Station omissions follow Cabo Pulmo, La Paz, San Quintín, San Felipe and Todos Santos. Weeks run chronologically. The `smaller` column counts correct choices where the measured lead was smaller than predicted. The `trend` rows compare the two *predicted* leads. `fixed` and `lost` compare raw Tuesday with the named reference. In the correction table, `fixes` and `losses` compare corrected Tuesday with each reference. Wind magnitudes are suppressed for groups below three observations.

With the original private [historical replay inputs](gain_evidence.md), NumPy and Node, run `python research/daily_order.py --verify`. Use `--save` to retain a private replay. The script verifies the earlier forecast and station sources, the 100 frozen predictions, the calendar and the previous report before joining the target measurements. An independent calculation from the raw files checked the clock conversions, predictions, observations, common method scores and mean results of reassigning weeks. No personal check-ins or winter test outcomes enter the analysis.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted wind speeds to mph and calculated daily differences. SMN wind reports via CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
