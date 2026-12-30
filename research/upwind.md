# Do different shorelines explain a missed wind forecast?

**December 30, 2026 UTC · Exploratory development result.** A campsite pin and its forecast point can face very different stretches of ocean. In an autumn test at six public weather stations, adding that difference to the wind model **increased prediction error**. The atlas lets you inspect the shoreline. It makes no wind correction.

## What the atlas shows

At noon, for example, the wind might come from the northeast. Look northeast from the camp pin, then from the point returned by the forecast service. Land could lie between one of those points and the water. The [offline view](operations.md#compare-the-upwind-shoreline) draws two strips for that hour. Each step shows how many of three samples fall on mapped ocean. A strip with 96% ocean could still have land immediately beside the pin.

We used the 12 UTC December 29 forecast from the [fixed campsite archive](repeat.md). There were 62 pins and 51 returned points. Some pins share one forecast. Each row below counts a point once if any of its pins qualifies.

| [Map check](summary/upwind_atlas.csv) | Pins | Distinct forecast points |
|---|---:|---:|
| At least one direction with a strong difference over 10 km | 37 | 34 |
| Two neighboring directions with the same strong difference | 19 | 18 |
| At least one direction over the first 5 km | 44 | 37 |
| Pin plots on water in this shoreline dataset | 9 | 7 |

A strong difference means one ocean share is at least 75% and the other at most 25%. These descriptive cutoffs make a large contrast easy to spot. The counts scan all 16 directions, including ones the wind might rarely come from. The rows overlap. None of these counts estimates how often a forecast misses. We retained approximate and apparently offshore pins. Those locations need verification against actual parking spots.

## Separate test using measured winds

The [plan](upwind_design.md) reuses the same six SIVEA stations and [local daytime hours](local_hours.md) studied previously. We knew the earlier outcomes. No campsite observations enter this experiment. For each station we used the verified IFS land point returned for that station, constant across the historical runs. We trained on four October Monday issues in the opposite region, skipped November 2 and evaluated five Monday issues from November 9 through December 7. We neither trained on nor scored the prospective winter sample.

We asked how often a scheduled ten-minute wind report would be at or below 9 mph. Tuesday through Saturday gave 40 local daytime hours per station per issue. Of 1,200 hours, 1,180 had all six reports. We scored those 7,080 readings. The other 20 hours lacked 96 reports. The Brier score averages squared error between each predicted probability and the binary result for each reading. Lower is better.

The direction model uses forecast speed, day, local hour and two wind components. The new model adds **speed × (station ocean share − model point ocean share)**. The reverse check rotates only the shoreline samples by 180°. All transfer fits keep the same October donors, standardization and ridge penalty as before.

| [Model](summary/upwind_skill.csv) | Brier score | [Noon calls](summary/upwind_travel.csv) | Met five hours | Short | Unresolved | Clear gains missed |
|---|---:|---:|---:|---:|---:|---:|
| Always stay | — | 0 | 0 | 0 | 0 | 12 |
| Always move | — | 40 | 12 | 26 | 2 | 0 |
| Raw IFS threshold | 0.2483 | 14 | 5 | 8 | 1 | 7 |
| Opposite region by hour | 0.2070 | 0 | 0 | 0 | 0 | 12 |
| Speed only | 0.1759 | 2 | 1 | 1 | 0 | 11 |
| Speed and clock | 0.1766 | 1 | 0 | 1 | 0 | 12 |
| Direction | 0.1849 | 5 | 2 | 3 | 0 | 10 |
| Direction plus station terrain and ocean | 0.1964 | 5 | 1 | 3 | 1 | 11 |
| Direction plus upwind difference | 0.2054 | 5 | 2 | 3 | 0 | 10 |
| Direction plus reversed difference | 0.1726 | 5 | 3 | 2 | 0 | 9 |
| Local October rate by hour | 0.1953 | 10 | 5 | 4 | 1 | 7 |
| Local October speed offset | 0.2573 | 13 | 8 | 4 | 1 | 4 |

The upwind feature increased error in four of five weeks. It helped in the south (0.2080 to 0.1972) but hurt in the north (0.1626 to 0.2134). The northern result persisted when Cabo Pulmo was removed from training (0.1949 to 0.2208). The reversed feature scored better overall. An opposite bearing can also encode the shape of a coastline or the identity of a station. This comparison cannot single out a physical mechanism. Selecting the best bearing after seeing these results would require a new test.

## Would the trip have been worthwhile?

Four pairs × two directions × five issues gave 40 starts. Six passing readings count as one equivalent hour. A move had to gain at least five equivalent hours over staying, including the morning lost to travel and setup. We bounded each missing report as failing or passing before comparing totals. Eighteen starts had some missing data. Twelve definitely met the target, 26 fell short and two were unresolved.

Direction and upwind each called five moves. They agreed on just three of those moves (see `also_direction`). Average gain over staying across all starts ranged from 0.25 to 0.52 equivalent hours for direction and 0.55 to 0.82 for upwind. These are bounds from missing reports. With setup at 9 AM the two models found four and six definite gains respectively. At 3 PM each found one, with an extra shortfall for upwind.

The local speed offset found eight of the twelve definite gains despite its poor probability score. It required local history. That advantage is unavailable at an unmeasured beach. Reused stations, overlapping pairs and shared weather limit the evidence. The hours test omits gusts, road access and the rest of the planner. A useful next comparison needs verified overnight positions and simultaneous measurements at differing exposures, including days when the usual wind order reverses.

## Reproduce the checks

The [shoreline code](upwind_layer.py) uses the archived [GSHHG 2.3.7 geometry and attribution](exposure.md#reproduce-the-experiment) from Wessel and Smith, full resolution level one. Each direction uses the nearest 22.5° sector, its center and offsets of ±7.5°, every 250 m through 10 km. We checked every spherical destination against an independent 3D rotation and reproduced all 96 previous station fractions. Islands count as land. This measure does not reveal the provider's land mask, uninterrupted fetch or shelter.

The [study script](upwind_study.py) checks source receipts and the analysis plan, binds predictions before matching test reports and reproduces both original baseline tables. Run with the existing private autumn archive, December roster, issue receipts, Node and [geography environment](exposure.md#reproduce-the-experiment). No network access is required. The private report preserves fits, predictions, outcomes, geometry and input fingerprints. The public [exercise](learning.md#69-do-two-models-recommend-the-same-moves) uses only aggregate tables.

```powershell
$python = "data/experiments/exposure-v1/env/Scripts/python.exe"
& $python research/upwind_study.py --verify --save
& $python research/upwind_study.py --csv skill
```
