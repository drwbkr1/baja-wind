# Would the nearest forecast point change the trip?

**Autumn development study · 15 December 2026 UTC.** Yes. With the same alternative camps available, **18 of 161** three-day comparisons changed between moving and staying. The choice of grid point matters even when the weather model, issue, travel preferences and camps stay the same. We kept the atlas on its existing land setting. The nearest point improved the raw station ranking in this small sample, and we have no observations of which trip would have worked out better.

![In 22 station comparisons the land point got 11 right and the nearest got 15. October hourly averages got 20. In a separate campsite simulation, both settings favored staying 139 times and moving four times. Land alone favored moving 12 times and nearest alone six times.](summary/grid_choice.svg)

[Station table](summary/grid_stations.csv) · [Camping table](summary/grid_camps.csv) · [Python exercise](learning.md#15-when-do-two-forecasts-agree-on-a-move) · [Design written before paired acquisition](grid_design.md)

## The beach comparison that prompted this test

Two northern beach leads are about 13 km apart. The December 14 12 UTC run gave them very different scores. Using the three full local dates December 15–17, we kept the same starting camp and alternative. Daytime is scored out of 100. Comfortable hours are daytime hours scoring at least 80, before travel.

| IFS selection | Starting Daytime | Alternative Daytime | Extra comfortable hours | Starting here | Starting at the alternative |
|---|---:|---:|---:|---|---|
| Land | 27.8 | 86.1 | 16 | Move | Stay |
| Nearest | 51.1 | 71.1 | 7 | Move | Stay |

The apparent gain shrank from **58.3 to 20.0 Daytime points**. The default rule required about 15.7 for distance alone. Actual road length, access and setup time still matter. Across the separate December example, four of the five land-based move suggestions retained their destination. The fifth became a stay.

[Open-Meteo](https://open-meteo.com/en/docs#api_documentation) describes a land preference that considers elevation, while nearest requests the closest available grid point. The model and resolution are unchanged. Here the land points were about 7.0 and 5.6 km from the campsite pins. The nearest points were about 3.1 and 2.8 km away.

**Follow-up map check.** Both nearest points fell seaward of the mapped Pacific coast. Using the [state coastline extract](roads.md#checking-beach-pins), we counted segment crossings from the west along each point's latitude, including lower endpoints and excluding upper endpoints. Both land points and both pins had one crossing. Both nearest points had zero. This local check of map geometry cannot identify the surface mix represented by the model or exposure beside the van. The study did not measure beach wind.

## What changed in the camping replay?

For each of 27 starting camps, we used seven autumn Monday runs. The current roster includes leads added after those dates. The 189 cases are hypothetical. Five starting camps had different comparison sets each week because the planner skips alternatives on the starting grid point. Some nearby camps also share weather with one another.

1. **Use all qualifying alternatives for each setting.** The two settings gave different actions 32 times. Fourteen were watches under land and stays under nearest. In those cases the new forecast point gave the planner a comparison. There was no reason to move.
2. **Use only the alternatives available under both settings.** Both forecasts lacked a comparison in 28 cases. The other 161 gave 139 joint stays and four joint moves. The four moves agreed on destination. Twelve land moves became stays and six stays became moves. These 18 changes came from just eight starting locations. They describe sensitivity to different forecast values with eligibility held fixed.

Eighteen of 27 camps changed model point. Median distance from the actual pin fell from 6.4 to 3.8 km. One nearest point was slightly farther from the actual pin while closer to the requested coordinate. Weather requests round the private pin to 0.01°. Neither distance measures local forecast skill.

## What happened at measured stations?

Six familiar stations supplied 993 of 1,008 target speeds across three November evaluation weeks. Four changed forecast points. We compared the order of the two stations' three-day average winds. All five methods used the same 22 of 24 windows with sufficient common observations. The two missing windows involved La Paz on November 26–28. There were no ties.

| Method | Hourly MAE, mph | Speed bias, mph | Gap MAE, mph | Calmer station correct |
|---|---:|---:|---:|---:|
| Land | 2.87 | −0.89 | 3.63 | 11/22 |
| Nearest | 2.88 | +0.30 | 3.00 | 15/22 |
| Land with October offset | 2.48 | +0.38 | 2.25 | 17/22 |
| Nearest with October offset | 2.61 | +0.44 | 2.03 | 17/22 |
| Usual wind by station and hour | 2.44 | +0.40 | 2.46 | 20/22 |

MAE is mean absolute error. Bias is forecast minus observation. Gap error measures the error in the difference between stations. October offsets add each station's average observed minus forecast speed and clamp the result at zero. The hourly baseline uses no weather forecast. Both historical methods require measurements at the location.

**Where the apparent advantage came from.** Nearest corrected five raw rankings and lost one. Three of the four net gains came from the November 9 issue. The raw rankings by pair show the concentration.

| Pair | Land correct | Nearest correct |
|---|---:|---:|
| Cabo Pulmo and La Paz | 2/5 | 4/5 |
| La Paz and Todos Santos | 1/5 | 3/5 |
| Cabo Pulmo and Todos Santos | 5/6 | 5/6 |
| San Quintín and San Felipe | 3/6 | 3/6 |

Without the La Paz comparisons, both got 8/12. That is a follow-up observation. Both endpoints changed cells in the three southern pairs, so this cannot isolate the effect of the La Paz point alone. The northern pair used identical cells under both settings. At Playas de Rosarito, which had no eligible partner, hourly MAE increased from 1.87 to 2.92 mph.

In the planned check excluding Cabo Pulmo, land got 4/11 and nearest got 6/11. Within 100 km the counts were 6/11 and 8/11. These subsets overlap. The usual order was correct in 20/22 windows. Nearest detected both exceptions and incorrectly reversed the usual order seven times. Two exceptions cannot establish reliable detection of unusual weather.

## How to interpret this study

The [frozen autumn station data](exposure.md) had already been explored. Fit on the October 5, 12, 19 and 26 issues, leave November 2 out, and check November 9, 16 and 23. The [benchmark](protocol.md) defines daily coverage, ties and UTC speed windows. Station comparisons cover days 1–3 and 4–6 at 16–23 UTC. The separate camp replay starts tomorrow local time, uses Daytime and General scores with gusts and applies the standard distance and stay rules. It has no outcome labels. The two tests answer different questions.

The seven runs and the recurring locations cannot supply independent evidence for new beaches. Earlier station observations might have influenced IFS initialization. No model fitting used later station labels, and no winter outcomes or reserved sites were scored. The next useful test is whether the ranking gain survives at independent coastal locations with simultaneous observations. Keep the winter benchmark unchanged.

## Reproduce privately

The original study used Python 3.12, Node.js and the existing private pilot and station archive. Preserve both paired responses, the frozen roster, and the original pilot files and receipts. The [Python driver](grid_choice.py) uses the [atlas planner](planner.js) through an [offline replay](grid_choice.js). It checks for held stations and uses the previous 14 pilot receipts. Initializations, actual downloads and valid hours stay separate. For each simulated decision, the forecast is treated as available ten hours after initialization. No receipt is backdated in the archive.

```sh
python research/grid_choice.py --save
python research/grid_choice.py --stations
python research/grid_choice.py --camps
python research/grid_chart.py
```

The first command writes a content-addressed private report under `data/experiments/grid-v1`. The next two print the public tables. The last regenerates the SVG from those tables without private data. Each station grouping is a different slice of the same cases. Use `level=all` for the overall result. In the camping table `scope=all` uses each setting's eligible alternatives with the free filter still applied. `common` uses their intersection. The counts start from land and switch to nearest. Exclude the separate December 14 issue at 12 UTC from autumn totals.

For a new acquisition only, use `python research/grid_choice.py --fetch PATH_TO_PRIVATE_CSV` with the original roster and input snapshots, subject to [provider terms](https://open-meteo.com/en/terms). This queries only public station coordinates and opted-in rounded camp points. A changed panel needs a separate workspace. Downloads can differ later. Keep the raw responses and all location details private. The design digest in the driver identifies the local design note, which was written before fetching nearest forecasts and has no independent registration timestamp.

We validated all 16 responses and matched all 2,352 station speed and direction targets to the previous land runs. The December land data matched the private atlas for all 27 planning candidates. An independent calculation checked the 1,008 station slots and 24 pair windows, including missing observations. A second implementation in Python reproduced the comfort totals, alternative sets, actions and destinations for all 864 decisions across both forecast settings and both comparison sets, including December.

Forecasts from ECMWF IFS via the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Observations from [SMN, CONAGUA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), via OpenStreetMap France. Public tables contain derived results only.
