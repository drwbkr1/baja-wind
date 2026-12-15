# Do upwind hills and open water improve a three-day choice?

**Autumn 2026 development test · December 15 UTC.** Keep the current atlas forecast. In the south, adding geographic features to a wind model picked the calmer station correctly in 11 of 16 three-day windows, up from eight. In the north the count stayed at three of six. A repeat without one coastal station erased the northern successes. This sensitivity makes the correction a poor basis for recommending a drive.

### Where the model helped

| Target region | Hours scored | Direction MAE | Geography MAE | Direction correct | Geography correct |
|---|---:|---:|---:|---:|---:|
| North | 503 | 2.481 | 2.383 | 3/6 | 3/6 |
| South | 490 | 2.657 | 2.664 | 8/16 | 11/16 |
| Both | 993 | 2.568 | 2.522 | 11/22 | 14/22 |

Mean absolute error (MAE) measures the typical magnitude of an hourly wind speed error in mph. The north had lower error without a single change in ordering. The south had slightly higher error but three better choices. Two involved Cabo Pulmo and La Paz, and one involved La Paz and Todos Santos. Two changes came from the November 9 issue, one from November 16 and none from November 23. The new forecast margins for these three choices were only 0.11, 0.26 and 0.30 mph, rounded. The experiment gives a correct call full credit even when that difference would offer little reason to leave camp.

**What changed?** A follow-up check used the typical wind at each station by hour to define each pair's usual order. It held in 20 of 22 comparisons. Raw IFS, the directional model and the combined model all detected the same one of the two actual reversals. Adding geography cut false reversals from ten to seven. There were too few departures from the usual pattern to assess how well the model anticipates them. The local pattern requires measurements that a new beach generally lacks.

### How sensitive was the result?

| Method | Six stations, MAE | Six stations, correct ≤200 km | Without Cabo Pulmo, MAE | Without Cabo Pulmo, correct ≤200 km |
|---|---:|---:|---:|---:|
| Raw IFS | 2.866 | 11/22 | 2.680 | 4/11 |
| Other region's hourly mean | 2.681 | 11/22 | 2.279 | 1/11 |
| Speed, lead and hour | 2.501 | 11/22 | 2.218 | 4/11 |
| Add wind direction | 2.568 | 11/22 | 2.294 | 4/11 |
| Direction and horizon | 2.541 | 14/22 | 2.407 | 2/11 |
| Direction and ocean fraction | 2.537 | 11/22 | 2.263 | 3/11 |
| Direction and both geographic features | 2.522 | 14/22 | 2.370 | 2/11 |
| Opposite geographic bearings | 2.651 | 12/22 | 2.339 | 2/11 |
| Local offset, known stations only | 2.475 | 17/22 | 2.393 | 7/11 |
| Local hourly mean, known stations only | 2.436 | 20/22 | 2.187 | 10/11 |

Read each panel vertically. Removing Cabo Pulmo changes **both the population being evaluated and the training data**. The two effects can be separated by region.

- **South.** Removing two pairs leaves just La Paz and Todos Santos. The same northern data train both versions. Here the directional model got one of five correct, the combined model two. At the tighter 100 km limit only southern pairs qualify. The corresponding comparison went from 6/11 to 7/11 in the full panel and from 1/5 to 2/5 after removal.
- **North.** All six San Quintín–San Felipe comparisons stay in the test. Only the southern training set changes. With two donors left, the directional model still got 3/6, but the combined model got 0/6. The fitted horizon slope nearly doubled in magnitude. This shows dependence on the small donor pool. It does not diagnose a faulty sensor.

The simplest regression had the lowest speed error among methods that can transfer in both panels. The horizon alone matched the combined model's ordering totals. Reversing the geographic bearings worsened the pooled result with six stations but gave lower MAE than the combined model after removal. There is little evidence here for a dependable benefit from ocean fraction or a unique physical effect.

### Coverage and limits

The seven included issues supplied all 2,352 requested speeds and directions. Training used 671 northern and 638 southern matches out of 672 each. The smallest donor count for an individual hour was 25 of 28. Omitting Cabo Pulmo reduced the southern training set to 414. The full evaluation retained 993/1,008 hours and 22/24 comparisons. La Paz lost 14 observations and Playas de Rosarito one. Both excluded windows began November 26 and involved La Paz, with five, eight and five common readings by day. The smaller panel retained 825/840 hours and 11/12 comparisons. No scored pairs tied.

Forecasts covered 9–16 of the 16 directions per station during evaluation. Among the 504 southern forecast hours, the wind-scaled horizon predictor fell outside the northern training range 172 times, including 111 at Cabo Pulmo. The ocean predictor did so three times. In the north the counts were zero and six. Without Cabo Pulmo the counts were 61 and three out of 336 southern forecasts, five and 49 out of 504 northern forecasts. These are individual feature ranges before filtering for available observations. Being inside both ranges does not establish that a new combination is familiar.

The data cover just three evaluation weeks, four recurring pairs and two regions. All observations were collected retrospectively. The test omits gusts, travel time and staying. It measures the order of daytime station speeds. It cannot establish better campsite decisions or validate a model for winter. The next priority is finding more independent, well-sited stations with overlapping weather before adding model complexity.

Explore the [aggregate CSV](summary/exposure.csv) with the [short Python exercise](learning.md#8-do-hills-change-the-choice). Station rows report speed only. Region rows include within-region pairs, and the dated rows refer to the forecast issue. These rows overlap. Select one level at a time. The last four columns count actual reversals, detections, usual orderings and false reversals within 200 km when the local baseline has an unambiguous order. The raw forecast appears once in each comparison group.

## Development design

This experiment uses the previously explored October and November 2026 snapshot only. The design below was written before computing the new scores. The original forecast errors and station rankings were already known. This is a test of feasibility and implementation. Future validation requires new sites, weather and a separately fixed protocol. The [winter benchmark](protocol.md) remains separate.

### Question and split

Does adding direction-specific geography to a simple wind correction reduce hourly speed error and improve which of two stations is predicted to be calmer? Fit on the first four Monday 00 UTC runs starting October 5. Exclude the November 2 issue to leave seven days between the last training targets and evaluation. Evaluate November 9, 16 and 23. Train in the south for northern predictions and in the north for southern predictions. Use the same six stations, two sectors and four nearby pairs as the winter protocol. Require distinct forecast cells across sectors. Never train a transfer method on observations from the target sector.

Use the pilot's daytime clock of 16–23 UTC. Retain the existing coverage screen of 20 matched training days per hour for donors, with at least two donors. A missing forecast or direction prevents a prediction. Use forecast direction from the original run only. No observed direction, station identifier, target history or later weather enters the transfer fits.

### Predictors

Sample 16 compass sectors centered on north and spaced every 22.5°. Within each sector follow three great-circle rays at the center and 7.5° either side, clockwise from true north. Sample every 250 m to 10 km. Use the nearest elevation posting. Use the same surface model for the center and the rays. Do not subtract an instrument or catalog elevation on an unverified vertical datum.

- **Horizon** is the mean of the three largest uphill angles, one per ray, between 250 m and 5 km. Clip below zero. The angle is the arctangent of rise over horizontal distance. It approximates terrain obstruction. It cannot resolve a windbreak at the instrument.
- **Ocean fraction** is the fraction of all 120 samples outside level-one shoreline polygons. Islands interrupt exposure. Inland lakes count as land. The sampled fraction can include separate patches of water, so it cannot measure uninterrupted ocean fetch.
- Select the nearest sector to the forecast wind's source direction. Subtract that station's equal-weight mean over all 16 sectors and multiply by forecast speed. These two features represent directional variation relative to the same site. They vanish at zero wind. The geometry is independent of weather observations.

### Fixed comparisons

1. Raw IFS and the existing inverse-distance hourly mean from the other sector are the transfer baselines.
2. Fit ridge regression to observed minus forecast speed. Start with forecast speed, lead time and UTC hour indicators. Then add eastward and northward forecast components. The directional model is the main reference for geography.
3. Add the horizon or the ocean feature separately, then both together. As a direction check, repeat the combined fit with both geographic features selected from the opposite bearing. Keep the actual wind components unchanged.
4. Fit an intercept and standardize columns with training means and population standard deviations. Ignore zero-variance columns. Minimize mean squared residual error plus 0.1 times the sum of squared slopes. Keep that penalty fixed. Bound corrected speeds below at zero. No model selection or tuning.
5. Report the existing local station offset and typical hour separately. These require prior measurements at the target and cannot establish transfer to new sites.

Score hourly mean absolute error and signed bias in mph on common support. Freeze all 24 predictions before checking observations in each three-day window, days 1–3 and 4–6. Require at least six common observations per day. Give the three daily differences equal weight. Keep ties in the denominator. Report correct, reversed and tied orderings within 200 km, and repeat at 100 km. Inspect both sectors, each week, each site and paired changes. Report missing cases and directional coverage. Shared weather, repeated stations and recurring pairs preclude independent-trial inference. Improvement in speed alone cannot establish a better decision.


### Geography check added before scoring

Cabo Pulmo's catalog elevation is 26 m. The nearest 90 m surface posting is zero at the edge of the sea. A [historical station table](https://www1.cenapred.unam.mx/SUBCUENTA/15a%20SESI%C3%93N%20ORDINARIA/Vulnerabilidad%20de%20estructuras%20puentes/00%20ACTIVIDAD%201/Actividad%201.%20Recopilacion1.pdf#page=55) also lists approximately 26 m and the same position to within a few meters. It may share the same metadata lineage. The discrepancy cannot distinguish the effects of the coastline, vertical references, siting or sensor metadata. Leave the coordinates untouched. Preserve the six-station analysis and repeat it without Cabo Pulmo as either a donor or a target. Treat the station's terrain interpretation as unresolved.

## Reproduce the experiment

The public checkout includes synthetic [tests](test_exposure.py) and aggregate scores. Exact fitting requires the original private December 14 pilot and a read-only check of the station holds in the local archive. New rolling reports cannot reconstruct that snapshot. No campsite data are used. The atlas and collector need none of the optional packages below.

For a separate Python 3.12 environment on Windows, run the following from the project root. The recorded run used Python 3.12.10. The two source commands request about 173 MB in total on first use. The offline study verifies the original local files before fitting.

```powershell
python -m venv data/experiments/exposure-v1/env
$python = "data/experiments/exposure-v1/env/Scripts/python.exe"
& $python -m pip install --only-binary=:all: numpy==2.5.1 Pillow==12.3.0 Shapely==2.1.2 pyshp==2.3.1
& $python -m unittest discover -s research -p test_exposure.py
& $python research/exposure_sources.py surface
& $python research/exposure_sources.py shore
& $python research/exposure_study.py --save
& $python research/exposure_study.py --csv
```

- [Acquisition](exposure_sources.py) stores the URL, UTC retrieval, length and SHA-256 alongside each file in `data/experiments/exposure-v1/sources/`. It checks tile ETags, TIFF geometry, archive size, published shoreline digest and ZIP integrity. [Geography](exposure.py) checks the combined source fingerprint and the station land mask before sampling.
- [Analysis](exposure_study.py) pins all 14 pilot receipts and their payloads. It checks the original initialization, forecast hours, model cells and units. It uses the pilot's first-minute UTC observations, drops duplicated hours, accepts 0–150 km/h speeds and divides by 1.609344. The retrieval occurred in December, after every simulated choice.
- The private `transfer-*.json` retains station profiles, receipt metadata, training data, donor lists, transformations, fits, predictions, labels, exclusions, package versions and script hashes. The name uses the first 20 hexadecimal characters of the report's SHA-256. Repeating the same run in the recorded environment reproduced the report byte for byte. Different numerical libraries or line endings can change the digest. Compare the rounded CSV for portability.
- The archived design including the Cabo Pulmo check had SHA-256 `56389c2389bf2dde688cdd7c79de151a6278bb9d655169adc13054a894aa2546`. The reversal breakdown was added after seeing the primary results. No fit or prediction changed. This local record is retrospective and has no independent registration timestamp.

### Data credits and spatial conventions

- Modified ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The study converts units, decomposes wind vectors, fits residuals and summarizes errors. Station reports and catalog via Mexico's SMN, CONAGUA [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
- The [2021 GLO-90 release](https://registry.opendata.aws/copernicus-dem/) is a [surface model](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) with heights in meters relative to EGM2008. The nine [cloud tiles](https://copernicus-dem-90m.s3.amazonaws.com/readme.html) use WGS84 point samples every three arcseconds here. Read the north and west edges from each tile. The adjacent tiles supply the south and east edges. Use a 6,371 km sphere for distances and bearings.
- Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. The [GLO-90 licence](https://dataspace.copernicus.eu/sites/default/files/media/files/2025-06/copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf#page=15) applies. The responsible Copernicus organizations accept no liability for this use. No endorsement is implied.
- Shoreline polygons from [GSHHG](https://www.soest.hawaii.edu/wessel/gshhg/), Paul Wessel and Walter H. F. Smith, [version 2.3.7](https://github.com/GenericMappingTools/gshhg-gmt/releases), LGPL v3 or later. Use full resolution, level one, WGS84. Count points touching land boundaries as land. A separate shoreline helps distinguish open water from flat coastal land, but the shoreline and surface grids can disagree. Both sources were retrieved December 15, 2026 UTC. No source maps, imagery, station files or derived geographic profiles are distributed here.
