# Would a 1 mph change at each camp keep us from making a bad move?

It would have spared two losing moves and cost us one good one in a small station replay with noon setup. **The good move was worth nearly eight extra hours.** Getting there earlier changed the balance again. In the atlas, open [What if the wind forecast is off?](operations.md#what-if-the-wind-is-off-by-2-mph) to try this possibility on the proposed drive. The result never vetoes a move.

[Plan written before the new counts](split_wind_design.md) · [Try the comparison in Python](learning.md#76-what-would-we-give-up-by-staying) · [Station results](summary/split_stations.csv) · [Atlas results](summary/split_atlas.csv)

## At the stations

Imagine deciding on Thursday morning whether to stay through Saturday. Staying keeps all 24 hours from 9 AM to 5 PM across the three days. Noon setup at the destination costs the first three. We count an hour if its forecast speed is at most 9 mph. Moving needs at least three extra qualifying hours after setup.

Take the forecast for one northern pair on December 10. It gave moving exactly three extra hours. Make it 1 mph calmer here and 1 mph windier there and staying leads by two. **The station reports favored moving by 47 qualifying readings**, equivalent to 7 hours 50 minutes. A small forecast margin can hide a large gain.

We compared six scheduled reports per hour at each end. Each passing report earns one sixth of an equivalent hour. A missing reading can pass or fail, so we report bounds. The 47 readings are the difference between two counts. They cannot tell us how long the wind stayed calm continuously.

### Which moves would we keep?

We reused the [station study](sensor.md) with four pairs, both starting directions and five Thursday issues from November 12 through December 10, 2026. Each row starts with the same 40 hypothetical decisions. Nine would have gained at least three equivalent hours. **Losses** are moves that did worse than staying even with favorable assumptions about missing reports. A small positive gain can fall short of three hours.

| Requirement for moving at noon | Moves | Gained 3+ hours | Losses | Missed gains of 3+ hours | Mean hours over staying per start |
|---|---:|---:|---:|---:|---:|
| Thursday forecast alone | 8 | 2 | 5 | 7 | −0.55 to −0.13 |
| Also passes with 2 mph less here | 3 | 1 | 2 | 8 | −0.33 to −0.08 |
| Also passes with 2 mph more there | 3 | 1 | 2 | 8 | +0.03 to +0.14 |
| **Also passes with 1 mph less here and 1 mph more there** | **4** | **1** | **3** | **8** | **−0.23 to −0.07** |
| Both single changes must pass separately | 1 | 1 | 0 | 8 | +0.24 |
| All three changes must pass | 1 | 1 | 0 | 8 | +0.24 |
| Always stay | 0 | 0 | 0 | 9 | 0 |

The simultaneous change would drop four moves. Two would have lost time, one would have gained at most 40 minutes and the fourth was the northern example above. Three losing moves still passed. Requiring all three examples would have kept just one move. That single success provides little evidence for a travel rule.

### Why setup time matters

The last column measures the change from following the Thursday forecast alone. Count only moves the extra test would prevent, reverse their gains and divide by all 40 starts. Unchanged decisions contribute exactly zero, even where observations are missing.

| Setup | Moves before → after | Losses avoided | Gains of 3+ hours given up | Change in hours per start |
|---|---:|---:|---:|---:|
| 9 AM | 15 → 8 | 2 | 4 | −0.56 to −0.40 |
| Noon | 8 → 4 | 2 | 1 | +0.06 to +0.32 |
| 3 PM | 3 → 0 | 3 | 0 | +0.55 to +0.81 |

At noon, the change cost 0.78 equivalent hours per northern start and saved 0.34 to 0.68 per southern start. Just one pair represents the north. The pooled gain depends on the mix of starts. Earlier setup leaves more time to benefit from moving. By 3 PM the extra check gave the same result as always staying, missing five worthwhile opportunities that the initial forecast also missed.

With the [scaled local correction](sensor.md#could-we-learn-how-much-error-to-carry-forward) the noon test kept eight of 13 moves. It avoided three losses and gave up two gains. Its paired effect ranged from −0.05 to +0.10 hours per start. These are the same October fits using the opposite sector, with a recent adjustment only at the origin. We did not fit a new model or choose a preferred filter.

## In the atlas

Here we have forecasts at camps and no matched wind observations. The [autumn replay](stability.md) produced 20 opening moves across 11 distinct directed forecast cell pairs. We applied the simultaneous change to **both speed and gusts**, hour by hour, with the original comfort settings, three dates and driving penalties. All move tests apply. A move that needs early setup still counts as possible.

- Eighteen moves fell short with the simultaneous change. All 18 also fell short in at least one of the two single changes.
- One more fell short only in a single change. One passed every example.
- Of the 18 that fell short with the simultaneous change, only six fell short in the next forecast for that same drive. The other 12 still qualified.

A later run of the same model measures forecast stability. It cannot establish whether the move would have felt better. The station exercise measures sustained speed only and leaves out gusts, nights, roads and local shelter. Neither result gives odds for a particular beach. Both reuse familiar development periods. Weeks, directions and setup times share observations. The [winter evaluation](protocol.md) and reserved location remain separate.

## Reproduction

The [script](split_wind.py) checks the design digest and repeats the [original input checks](sensor_design.md). It verifies the unmodified predictions, binds the new calls before joining evaluation observations and checks all earlier outcomes against the original case digest. The campsite replay must reproduce the earlier [one-sided table](summary/wind_test.csv) exactly. The design is a local record without an independent registration timestamp.

A separate calculation checked 720 station hours against the original Thursday runs and report minutes, reconstructed all 120 observed comparisons and checked 960 forecast gains using equivalent speed cutoffs. An independent Python calculation also reproduced the four atlas rows and the following issue's pass or failure for each opening move from the archived hourly fields.

The first two commands use a public checkout. The last requires the original private station and stability archives, the Thursday captures and Node. It reads existing files offline and preserves the private replay by content hash.

```sh
python -S -m unittest discover -s research -p test_split_wind.py
node --test research/test_planner.js research/test_review.js
python -S research/split_wind.py --verify --save
```

In the station CSV select one issue, sector, setup and method. The `all` issue and sector pool the corresponding subgroups. The `singles` rule requires both separate tests. The `all` rule adds the simultaneous test. In the atlas CSV the four groups count **failures**. For example, `singles_only` counts moves that failed at least one separate change but survived the simultaneous change. Each `next_` column counts subsequent forecast failures within that group. Forecast cell pairs can recur across weeks.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Forecasts converted to mph and shifted for illustration. Station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). Only grouped results are published.
