# Does forecast agreement identify hours worth moving for?

**Stage 128 · 31 December 2026 · Retrospective development study**

When both forecasts favored moving for a particular hour, the destination
was calm in **71.9%** of matched readings. Staying would also have been
calm in many of those cases. Only **45.0%** showed a calm destination
and a windy starting point. That share was 14.9% when only Monday's
forecast favored moving and 20.0% when only Tuesday's did.

![Of 1,070 matched pairs in hours favored by both forecasts, 45.0% showed only the destination calm, 26.9% both calm, 13.6% only the starting point calm and 14.6% both windy.](summary/gain_evidence.svg)

For a particular drive, check both camps. In the atlas, select an hour
in [Time outside → Gains](operations.md#which-extra-hours-survived)
to see the wind, gust and score on each side. The table can distinguish
a calm hour you would gain from one you could enjoy where you are.
The planner continues to use its existing thresholds and review rules.

[Study design](gain_evidence_design.md) · [Python exercise](learning.md#128-is-calm-the-same-as-a-gain) ·
[Group counts](summary/evidence_groups.csv) · [Sensitivity checks](summary/evidence_checks.csv) ·
[Model errors](summary/evidence_models.csv)

## What the two stations reported

We took the 14 moves favored by Monday's raw forecast in the
[earlier drive study](drive_update.md). Monday's forecast had to offer
at least five net extra hours in five days, counting three hours lost
to Tuesday morning travel. For this study, compare the 37 daytime hours
from Tuesday noon onward when either camp was an option. Keep the same
origin, destination and dates even if Tuesday's update would cancel the
drive.

An issue favors moving **for an hour** when it predicts speed at or below
9 mph at the destination and above 9 mph at the origin. We used the same
threshold for observations. We paired readings on each scheduled UTC
minute at :00, :10, :20, :30, :40 and :50. One hour can contribute up
to six pairs. Different drives can reuse the same reading.

| Forecasts favoring the hour | Hours | Matched / scheduled | Destination only calm | Starting point only calm | Both calm | Both windy | Destination calm overall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Both | 181 | 1,070 / 1,086 | 481 | 145 | 288 | 156 | 71.9% |
| Monday only | 37 | 208 / 222 | 31 | 51 | 126 | 0 | 75.5% |
| Tuesday only | 34 | 200 / 204 | 40 | 41 | 102 | 17 | 71.0% |
| Neither | 266 | 1,496 / 1,596 | 257 | 276 | 827 | 136 | 72.5% |

**The advantage came from the contrast between places.** When both
forecasts favored an hour, gains exceeded losses by 336 readings out
of 1,070. When only Monday favored it, losses exceeded gains by 20 out
of 208. In the latter group, 126 readings showed both stations calm.
A check at the destination alone would miss that distinction.

Across the 518 hours, 134 of 3,108 scheduled pairs lacked one or both
valid readings. We can sometimes rule out a gain with one report. For
example, a calm origin leaves no opportunity to gain a calm interval.
Counting all remaining unknowns first as failures and then as gains gives
a range of **44.3–45.1%** for both, **14.0–17.1%** for Monday only
and **19.6%** for Tuesday only. These are missing-data bounds. They do
not describe uncertainty about a future trip.

## Does the result depend on which drives we count?

The comparison with Monday only asks what happened to hours the update
withdrew. The comparison with Tuesday only asks how much the earlier
forecast distinguishes among hours favored by the update.

| How readings were counted | Both minus Monday only | Both minus Tuesday only |
|---|---:|---:|
| Pooled matched readings | +30.0 percentage points | +25.0 points |
| Equal weight per drive with both groups present | +38.0 points, 9 drives | +8.5 points, 10 drives |
| Omit one involved station at a time | +19.8 to +45.0 points | +12.8 to +41.6 points |
| Omit one week at a time | +21.6 to +36.4 points | +22.5 to +29.5 points |

The Tuesday comparison shrank considerably when we changed both the
eligible drives and their weights. We have too few independent trips
to assign a probability to an outlined hour in the atlas.

- In the broader set of **40 starts**, including both directions and
  drives Monday did not recommend, the gain shares were 41.4% for
  both, 19.3% for Monday only and 17.8% for Tuesday only.
- When either Monday speed was within 1 mph of 9, the shares on
  selected moves were 40.6%, 22.4% and 26.9%. Outside that band they
  were 46.3%, 5.4% and 12.0%. That split leaves differences in the
  strength of the forecasts and in the sites being compared.
- Dropping matched readings within 1 mph of 9 at either station left
  366 gains out of 630 for both, 15 of 123 for Monday only and 17 of
  108 for Tuesday only. This selects observations after the fact and
  cannot be used as a forecasting rule.

## Did terrain or wind direction improve the comparison?

The observed advantage is +1 for a gain, −1 for a loss and zero for
a tie. A model's expected advantage is its estimated probability of
calm at the destination minus that at the origin. That difference
includes the possibility of a loss. It cannot tell us the probability
of a gain alone.

We applied the [unchanged October fits](local_hours.md) to both issues.
The table gives mean squared error of that signed advantage across all
8,520 matched pairs for 40 starts. Lower is better. The two directions
share readings and the errors are dependent.

| Predictor | Monday | Tuesday |
|---|---:|---:|
| Raw IFS threshold | 0.6685 | 0.6911 |
| Common hourly rate, zero difference | 0.4394 | 0.4394 |
| Speed model | 0.4243 | 0.4175 |
| Speed and time | 0.4243 | 0.4188 |
| Add direction | 0.4295 | 0.4244 |
| Add upwind terrain and ocean | 0.4460 | 0.4396 |
| Reverse the terrain and ocean bearings | 0.4123 | 0.3967 |
| Site's own hourly rate | 0.4070 | 0.4070 |
| IFS with site offset | 0.6237 | 0.5678 |

The upwind model had higher error than the speed model on both days.
The reversed bearings did better than the intended bearings. Removing
Cabo Pulmo as a training donor raised Tuesday's speed model error to
0.4373 and the upwind model's to 0.4603. The reversed comparison still
scored 0.4170. A reversed bearing can capture site differences for
unrelated reasons. This result weakens the case for a physical shelter
correction. It gives no reason to deploy reversed bearings. The
[full table](summary/evidence_models.csv) also shows the 14 selected moves.

## Limits and reproduction

These five Monday issues from November 9 through December 7, 2026,
and their Tuesday replacements were retrieved retrospectively. They are
24 hours apart. The December 14 pair missed the original receipt deadlines
and remains excluded. The [campsite comparison](gain_hours.md) used
12-hour updates, actual file receipt times and a comfort score including
gusts. Neither comparison establishes conditions at a van. We know the
earlier outcomes and reused the same development weeks. Station heights,
averaging windows, exposure and possible use in IFS limit interpretation.
No personal check-ins or reserved winter outcomes were used.

Run `python -S -m unittest discover -s research -p test_gain_evidence.py`
and `python -S research/gain_evidence_chart.py --verify` from the public
checkout. In the groups table, `near` and `far` refer to Monday's forecast.
For `clear_reports`, the slots count includes only matched readings
outside the observation band. In the checks table `used` counts comparison
groups averaged, one for a pooled estimate or one per qualifying drive
for equal weighting.

With the original private inputs and frozen drive report, run
`python research/gain_evidence.py --verify`. Use `--save` to retain the
private replay. The driver checks forecast receipts, clocks, grid points,
units, model fits and decisions, fixes the hour groups before joining
observations, and reproduces the previous hourly counts. A separate
parser and per-minute calculation checked all 8,880 scheduled comparisons,
the missing bounds, sensitivity checks and 72 model scores.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Wind speeds
converted to mph and used in hourly forecasts and comparisons. SMN reports
from CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
[Terrain and coast credits](exposure.md#data-credits-and-spatial-conventions).
