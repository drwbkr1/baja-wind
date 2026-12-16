# Would two days of wind readings help us decide whether to leave?

**Sometimes, but the starting location mattered.** When a new forecast arrived on Thursday, adding the last two days of local forecast error identified six of nine trips that would have gained at least three equivalent hours. The forecast alone found two. The adjustment also suggested moving 14 times instead of eight. Six of those 14 moves would have lost time compared with staying.

For a van trip, I'd record local readings alongside the forecast and keep them out of automatic recommendations for now. This experiment used weather stations as stand-ins for camps. It did not test a portable instrument or measure wind at the van.

![Hits and hours by origin. The correction found five new gains from Cabo Pulmo, removed three losing calls from La Paz and missed a gain from San Felipe.](summary/sensor.svg)

## The difference between finding gains and avoiding losses

Take one hypothetical Thursday departure. Setup at noon leaves 21 daytime hours to enjoy at the other station through Saturday. Staying keeps all 24. We count the share of six scheduled readings each hour at or below 9 mph. A move needs at least 18 more passing reports than staying to reach three equivalent hours. This speed threshold covers only one part of the atlas comfort score.

On November 26 the local adjustment predicted **18 extra hours from Cabo Pulmo to Todos Santos**. In the reverse direction it also predicted a gain, this time five hours. In each scenario we had observations only where we started. The estimated advantage could point in both directions because the evidence changed with the origin. The readings favored the first move by 6.83 equivalent hours and the reverse move lost 10.50 hours.

Across five Thursdays the correction added ten calls and withdrew four. Five added calls cleared the threshold, all starting at Cabo Pulmo. There the adjustment called for moving every time. At La Paz it prevented three losing calls. At San Felipe it dropped one successful call. The other five added calls fell short.

## Results for noon setup

Each of four station pairs contributes both directions on each Thursday. A hit clears three extra hours. A shortfall can still give a small gain. The last column includes all 40 starts. Staying earns zero. Missing reports produce lower and upper limits on the observed gain.

| Information available | Calls | Hits | Short | Missed gains | Mean hours over staying |
|---|---:|---:|---:|---:|---:|
| Always stay | 0 | 0 | 0 | 9 | 0 |
| Always switch | 40 | 9 | 31 | 0 | −2.74 to −1.79 |
| Monday forecast | 9 | 2 | 7 | 7 | −0.88 to −0.58 |
| Thursday forecast | 8 | 2 | 6 | 7 | −0.55 to −0.13 |
| Monday plus recent error here | 17 | 7 | 10 | 2 | +0.31 to +0.54 |
| **Thursday plus recent error here** | **14** | **6** | **8** | **3** | **+0.18 to +0.36** |
| Thursday plus scaled error here | 13 | 6 | 7 | 3 | +0.44 to +0.62 |
| Thursday plus recent error at both ends | 15 | 7 | 8 | 2 | +0.78 to +1.00 |
| Thursday plus October history at both ends | 10 | 5 | 5 | 4 | +0.24 to +0.32 |

All 40 starts could be classified for the three-hour threshold at noon, despite some missing reports. Among the eight shortfalls for the main correction, six lost hours and two gained less than three. The last two methods need information at the destination.

**How much did the correction change the result?** Compared with Thursday alone, the recent adjustment added 0.35–0.85 equivalent hours per start. We calculated that difference on the same decisions. If both methods suggest the same action, missing readings cancel. Subtracting the endpoints of two separate ranges can exaggerate uncertainty.

- In the north it cost 0.78 hours per start. In the south it added 0.73–1.40 hours. Three southern pairs contribute three times as many starts as the one northern pair.
- The change was positive on November 19, November 26 and December 3. It was negative on November 12 and December 10. With setup delayed until 3 PM the adjusted method averaged −0.05 to +0.10 hours over simply staying.
- In [follow-up checks](sensor_sensitivity.md) chosen after seeing the results, leaving out November 26 put the change versus Thursday alone at −0.11 to +0.10 hours. Excluding starts at Cabo Pulmo gave −0.17 to +0.33. Removing La Paz at either end left a loss of 0.94 hours per start. These ranges cover missing readings only. The small sample of repeated weather and locations adds uncertainty beyond those limits.

## Could we learn how much error to carry forward?

Each Tuesday and Wednesday we averaged the observed speed minus Monday's forecast over complete hours within each day. Then we averaged the two days. If the station read 2 mph windier, the main method added 2 mph to the starting camp's Thursday forecast for each of the next three days. The destination retained its forecast. Every paired starting station met the minimum of six complete hours on each measurement date.

As a separate experiment, we estimated how much of that error persisted after an update. A linear regression through zero used only October weeks from the other region. The southern fit supplied a multiplier of 0.688 for the north from nine station weeks. The northern fit supplied 0.604 for the south from twelve. Three southern training weeks at individual stations lacked enough complete hours. No evaluation week went into either fit.

On 584 complete hours out of 600 at the five stations in pairs, Thursday's speed error averaged 2.73 mph in absolute value. The full adjustment scored 2.69 mph and the fitted scale 2.41 mph. Both adjustments still missed the same northern opportunity at noon. We cannot infer that either method travels well to an unmeasured coast. The sixth station, Playas de Rosarito, contributed to fitting but had no eligible pair.

## Reproduce and inspect

The [original design](sensor_design.md) preceded the nine new Thursday forecast downloads. The Monday forecasts and station reports were already familiar from the [five-day replay](local_hours.md). The [analysis](sensor.py) used October 5–26 for fitting, skipped the week of November 2 and evaluated the five weeks beginning November 9 through December 7, 2026. All forecasts were obtained retrospectively. The Thursday 10 UTC opening and local availability of earlier readings are simulated.

We matched each hour by UTC valid time and checked the local calendar against the atlas, including the northern November clock change. A separate calculation from the original files checked all 2,160 station hours, the two fitted slopes and all 120 predictions for Thursday alone, the recent adjustment and the scaled adjustment. That count covers 40 starts at three setup times. It does not represent 120 independent weather events.

- [Speed results](summary/sensor_skill.csv) count each station hour once. Positive bias means predicted speed exceeded observed speed.
- [Travel results](summary/sensor_travel.csv) use 9 AM, noon and 3 PM setup. Choose one sector, issue and setup before comparing. The `all` rows pool smaller groups. The `add_` and `drop_` columns compare calls to Thursday alone. The `delta_` columns give the paired change in hours per start.
- [Sensitivity results](summary/sensor_sensitivity.csv) split noon starts by origin, then omit origins, stations and weeks in turn without refitting. The `loss` column counts definite losses among calls falling short. [Try the Python exercise](learning.md#56-would-a-sensor-help-us-stay-put).

The first two commands work in a public checkout. The others require Node, the original private research archive and the captured Thursday responses and receipts. They run offline.

```sh
python -S -m unittest discover -s research -p test_sensor.py
python -S research/sensor_chart.py
python -S research/sensor.py --verify
python -S research/sensor.py --save
```

This exploratory study leaves [winter enrollment](protocol.md) separate. The station reports cannot establish continuous calm, the cause of a local error or independence from forecast assimilation. The test omits gusts, night winds, travel beyond setup, road access and local shelter. The next useful check is a new period at additional starting stations with documented measurement conditions.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Speeds were converted to mph and adjusted for comparison. Station reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). No raw station files or private camping records are included.
