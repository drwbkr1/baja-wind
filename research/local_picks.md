# Does a new beach favorite stay ahead?

**In 20 of 56 searches, Monday’s favorite lost first place and was back on top by Thursday.** It stayed first throughout in 23 searches. A different forecast point finished first in the remaining 13. A changing rank tells us little on its own about whether a drive would pay off.

This is an exploratory comparison of successive forecasts for the same Friday through Sunday. We have no measured wind or camper outcomes at these beaches. The [atlas search](operations.md#searching-near-a-camp) leaves saved plans and review rules alone.

## What mattered for a weekend

For each search we picked a free beach on Monday using the three-day Daytime score. Then we checked the forecast 12 hours later and again on Thursday. At each check we compared the original pick with that update’s highest-ranked camp, scoring both with the updated forecast. For a simpler baseline, we also chose a camp on Monday using Friday alone.

| Early pick → check | Still top or tied | Mean score gap | Net hours across 56 searches | Gained 3+ hours | Fewer hours |
|---|---:|---:|---:|---:|---:|
| Whole weekend → next issue | 50 | 0.34 | +8 | 1 | 0 |
| Whole weekend → Thursday | 43 | 0.73 | +24 | 7 | 3 |
| Friday alone → Thursday | 46 | 1.41 | +48 | 7 | 0 |

A positive hour difference favors Thursday’s pick (or the next issue’s pick in the first row). We count up to 24 daytime hours scoring at least 80, before travel and setup. Three hours illustrates the scale of a possible gain. The [planner](operations.md#stable-relocation-plans) checks other conditions too.

**The baseline gives a mixed result.** Friday alone picked a Thursday leader more often, yet missed by more points on average. The whole-weekend choice cut the total score gap from 79 to 41 points. Both methods left three or more hours on the table in seven searches. In three cases the updated weekend leader offered *fewer* qualifying hours than Monday’s weekend pick. A higher average and more hours above a cutoff answer different questions.

**The original camp can also get worse.** In 10 of 56 searches, Thursday’s forecast for Monday’s weekend pick lost at least four qualifying hours relative to its own Monday forecast. That comparison follows a single point. The table compares two choices within the same update. A decline at the original camp alone says nothing about the benefit of moving.

## Where the comparison works

The fixed historical roster had 23 possible starting camps and 12 free beach leads. Within 100 km, four starting camps had no qualifying beach and four had just one forecast point. Three of those four showed multiple pins on the same point. The remaining 15 starting camps gave seven distinct sets of forecast points. Every search with a choice was in Baja California Sur, even at 200 km. We cannot infer how well the search would work in the north.

| Radius and weighting | Searches | Back on top | Different first point Thursday | Mean score gap | Gained 3+ hours | Original lost 4+ hours |
|---|---:|---:|---:|---:|---:|---:|
| 100 km, distinct sets | 56 | 20 | 13 | 0.73 | 7 | 10 |
| 100 km, all qualifying centers | 120 | 49 | 23 | 0.70 | 13 | 24 |
| 200 km, distinct sets | 32 | 12 | 14 | 1.63 | 9 | 8 |
| 200 km, all qualifying centers | 120 | 43 | 47 | 1.28 | 31 | 31 |

At 200 km the 15 qualifying centers saw only four distinct sets. Larger circles contained many of the same beaches. The samples change with the radius, so these figures cannot establish that a larger radius causes more switching. Straight-line distances say nothing about the route.

## How to check the result

The [design](local_picks_design.md) fixed the comparison before calculating these weekend ranks. The autumn sample had already been explored for other questions. We used the [drive study’s](drive_study.md) fixed access review and 64 archived land forecasts. Each of eight weeks began on a Monday from October 5 through November 23, 2026. The eight issues per week ran every 12 hours from Monday 00 UTC to Thursday 12 UTC. We simulated viewing each ten hours after initialization, preserving actual acquisition timestamps separately. All eight forecasts covered the same three complete local dates.

We used default [comfort scores](operations.md#wind-comfort), equal daily weights, full precision until display, and the atlas tie order. Each point set gets one vote per weekend in the primary result, using the first center by stable identifier. Searches still overlap and share weather. Eight weekends give little evidence about other seasons. No calibration, winter outcomes or travel decisions entered this comparison.

In the [weekly CSV](summary/local_picks.csv), select one radius and one weighting scheme before summing rows. The [Python exercise](learning.md#37-how-often-did-the-first-pick-come-back) starts there.

- `no_point`, `one_point` and `multiple` divide the centers by available forecast points. `shared_only` is a subset of `one_point`. `north_multiple` counts qualifying centers in Baja California state. `sets` counts distinct qualifying point sets. `n` is the denominator under the chosen weighting.
- `changed` counts changes of first point across all adjacent `transitions`. In the primary comparison, five of 116 changes in 392 transitions left the previous leader tied on displayed score (`still_tied`). `returned` counts searches in which the first point lost and regained the lead by the final issue.
- `next`, `last` and `friday` correspond to the three rows in the first table. `different` counts a new first point and `in_top` includes ties. Divide `gap_sum` by total `n` for the mean displayed score gap. `hours_sum` is signed. `gain_three` and `fewer` compare qualifying hours. `lost_four` compares the early choice against its own earlier forecast.

With the original private inputs and Node installed, run `python -S research/local_picks.py --verify` from the repository root. This checks the design digest, archived inputs, forecast coverage, fixed dates, shared points, distances and all 32 published rows. Use `--save` for a local replay with input and code hashes. The public repository contains aggregate results and synthetic tests. Full replay requires the private snapshot.

Derived from modified [ECMWF IFS forecasts via Open-Meteo](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
