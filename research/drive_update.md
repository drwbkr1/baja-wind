# Should we change a five-day drive on Tuesday morning?

**The raw forecast changed two of 40 decisions. Both changes cost time in calmer wind.** The forecast with a correction from each station’s own history gave a different answer. Four decisions changed and the net gain was positive. A camper at a new beach rarely has that local history.

This replay compares two forecasts of the same stay against station reports. It isolates one part of the [atlas decision](operations.md#did-the-previous-forecast-agree), the hours gained after travel. The two forecasts here are 24 hours apart. The atlas checks consecutive 12-hour issues and also considers gusts, sustained comfort, road distance and access.

[Design and receipt check](drive_update_design.md) · [Weekly results](summary/drive_update.csv) · [Pairs](summary/drive_update_pairs.csv) · [Python exercise](learning.md#97-can-two-forecasts-suggest-the-same-number-of-moves-and-disagree)

## The two changes

Consider Tuesday through Saturday, 9 AM to 5 PM local each day. Staying keeps 40 hours. Driving costs Tuesday morning, leaving 37 hours with setup by noon. Each forecast must offer at least five extra hours at or below 9 mph to favor moving. For verification, six passing ten-minute reports count as one equivalent hour. A missing reading can pass or fail.

| Tuesday departure in 2026 | Monday estimate | Tuesday estimate | What the station reports imply for moving |
|---|---:|---:|---:|
| Nov 10 · La Paz to Cabo Pulmo | +4 h | +6 h | −21.17 h |
| Nov 17 · Cabo Pulmo to Todos Santos | +5 h | +4 h | +4.67 to +6.00 h |

On November 10 the update added a drive. La Paz had 239 passing readings out of 240, compared with 112 of 222 at Cabo Pulmo after setup. All readings were present. This one change accounts for **78% to 82%** of the loss from replanning.

On November 17 the update canceled a drive. The destination had 28 more passing readings than the origin, with another eight readings missing. The trip would have gained time. Whether it cleared the five-hour hurdle remains uncertain.

The ten northern starts stayed the same. All 24 starts in the last three weeks stayed the same. Both changed decisions involved Cabo Pulmo, a station that has also affected [earlier transfer results](local_hours.md). These five weeks provide little evidence about how often to expect this outcome elsewhere.

## What did agreement buy?

| Rule | Moves | Met five hours | Fell short | Unresolved | Definite gains missed | Mean hours vs staying, per start |
|---|---:|---:|---:|---:|---:|---:|
| Keep Monday’s plan | 14 | 5 | 8 | 1 | 7 | +0.57 to +1.15 |
| Confirm only if both agree | 13 | 5 | 8 | 0 | 7 | +0.45 to +1.00 |
| Replan from Tuesday | 14 | 5 | 9 | 0 | 7 | −0.08 to +0.47 |

Eight of the 13 drives that both forecasts supported fell short. Confirming instead of keeping the plan cost 0.12 to 0.15 hours per start. Adding the new drive cost another 0.53. Across all 40 starts, **replanning cost 0.65 to 0.68 equivalent hours per start**.

The intervals in the table overlap because both rules rely on many of the same incomplete reports. To compare them, subtract their decisions first. A missing reading at a station counts once with its combined weight across all drives. Where both rules do the same thing, it drops out. These ranges describe missing data. They do not measure uncertainty about future weeks.

We also tried valuing the effort of each move at five equivalent hours beyond the lost setup time. Replanning and keeping both sent us on 14 drives, so this cost cancels. Confirming saved one drive. Its change relative to keeping then ranges from −0.025 to +0.008 hours per start.

## Better hourly predictions can still lose a good drive

![Nine predictors compared on the same starts. The speed model reduced hourly error but lost time after updating. The station correction gained time.](summary/drive_update.svg)

We held the [October fits](local_hours_design.md) fixed and replaced forecast speed, direction and the terrain and ocean features calculated from that direction. Day number tracks position in the planned stay. Tuesday’s forecasts have shorter leads than the data used for training. In the chart each plus sign adds predictors to the preceding model. Reversing the bearings tests the opposite terrain and ocean direction.

- **Speed model.** Its mean squared error per binary reading fell from 0.1759 to 0.1720. Yet the December 8 forecast for San Felipe to San Quintín dropped the predicted gain from 5.77 to 4.96 hours. Canceling meant giving up a measured advantage of 143 passing reports, or 23.83 equivalent hours. This single decision outweighs the small changes elsewhere.
- **Terrain and ocean.** Two drives were added. One gained 7.17 equivalent hours and one lost eight. Leaving Cabo Pulmo out of the southern training data removed the northern change. Even the reversed bearings reduced hourly error with the newer forecast. This offers little support for a geographic correction.
- **Station correction.** Adding each station’s October average of observed minus forecast speed improved the result of replanning by 0.38 to 0.61 hours per start. All four changes occurred in the south. The largest benefit came from dropping a La Paz to Cabo Pulmo drive in the week of November 23. In the following week the update dropped a drive worth ten hours. The correction requires observations from the target station. The two fixed hourly rates made identical choices on both days.

## Was the new forecast available?

The Monday issues of November 9, 16, 23, 30 and December 7 and their Tuesday counterparts were retrieved retrospectively. This comparison assumes a camper could have received both. It gives **no evidence of delivery** on those mornings.

We also checked the December 14 and 15 operational station receipts. At 8 AM the cutoffs were 15 UTC in the south and 16 UTC in the north. The downloads arrived at 22:28:59 UTC on Monday and 16:47:25 UTC on Tuesday. Both missed both cutoffs. We checked the model points and times but left those eight starts out. Of the one operational week checked, **zero qualified**. The [station archive](start_update.md) and the campsite atlas have separate delivery records.

## How to read and reproduce the results

Four station pairs in both directions give eight hypothetical starts each week. They share weather and some share stations. Hourly error covers all six stations, including one without a drive, with 1,180 complete hours out of 1,200. The travel bounds retain all starts despite 96 missing readings out of 7,200. Station wind can differ from conditions at the van. This check omits gusts, shelter, actual road times and possible use of observations by the forecast model. These development weeks have been studied before. The [winter study](protocol.md) remains separate.

In the [weekly table](summary/drive_update.csv) start with `issue=all`, `sector=all`, `donors=all` and `method=raw`. Dated rows use Monday dates. The [pair table](summary/drive_update_pairs.csv) combines both origins. Each policy’s low and high values compare with staying. The `cancel` columns compare Confirm with Keep, `add` compares Replan with Confirm and `change` compares Replan with Keep. Columns with `cost` include the extra five-hour charge. All hour differences use the full number of starts in the row.

Run these public checks from the repository root.

```text
python -S -m unittest discover -s research -p test_drive_update.py
python -S research/drive_update_chart.py --verify
```

With the original [Monday inputs](week_match.md), [Tuesday inputs](start_update.md), private station archive, NumPy and Node, run `python research/drive_update.py --verify --save`. The [analysis](drive_update.py) checks receipt hashes, units, grid points, calendar alignment and the frozen decisions before joining reports. It reproduces the earlier Monday values and saves the detailed comparison privately. An independent recount from the original files matched both forecasts, the scheduled readings, all raw decisions and all pooled changes with and without the cost.

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Baja Wind converted units, applied fitted models and compared forecast dates. Reports from SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). [Terrain and coastline credits](exposure.md#data-credits-and-spatial-conventions).
