# Would a shared forecast hide a local difference in Ensenada?

**December 15, 2026 UTC · Model sensitivity with simulated winds.** Keep the atlas rule that camps sharing a forecast point cannot justify a move on wind alone. At a common 10 mph the two terrain models favored the same location for **15 of 16** wind directions. Moving the coordinates slightly and allowing for neighboring directions cut that to **five**. All five required a geographic input outside at least one model’s training range somewhere in the test. We have yet to establish which place was actually calmer.

![At 10 mph, 15 directions had the same ordering in two models, 11 kept it under coordinate changes, five also kept it under wind direction changes, and zero remained within the training ranges throughout.](summary/contrast.svg)

## What the model had to distinguish

The Ensenada port and dam catalog entries lie 4.99 km apart. The [December grid check](coastal_minutes.md#how-do-the-catalog-positions-compare) put them in one IFS land cell on December 14 at 12 UTC. We verified that match against the original receipts. The port's nearest-grid result differed from its land selection. The experiment asks what two corrections would do **if given exactly the same wind**. It does not assume that every issue or every shifted coordinate would return that point.

The [design](contrast_design.md) uses the existing [autumn ridge regressions](exposure.md). Both were trained for northern predictions on October data from La Paz and Todos Santos. One also had Cabo Pulmo. The uncorrected input and the direction-only model tied the sites in every case. The geographic models can separate them because they also see the upwind horizon and fraction of samples over the ocean, each centered against that site’s mean across directions and multiplied by speed.

For each wind speed we tested 16 equally spaced source directions. At each site we kept the catalog coordinate and added four separate 90 m shifts, one in each cardinal direction. We recomputed the surface height and all 16 sectors at every location. The two fitted models, three speeds, 16 sectors and 25 pairs of positions yield 2,400 model comparisons. These are repeated calculations on two places. They supply no new weather events.

## Which differences persist?

| Requirement out of 16 directions | 5 mph | 10 mph | 15 mph |
| --- | ---: | ---: | ---: |
| Both models favor the same site at the original points | 15 | 15 | 15 |
| Of those, both are within the geographic training ranges | 15 | 1 | 0 |
| Of the original 15, both predict a gap of at least 2 mph | 0 | 2 | 6 |
| Same ordering across all coordinate shifts alone | 11 | 11 | 11 |
| Same ordering across neighboring wind directions alone | 7 | 7 | 7 |
| Same ordering across both changes together | 5 | 5 | 5 |
| Also within the geographic training ranges throughout | 4 | 0 | 0 |
| Also a gap of at least 2 mph throughout | 0 | 0 | 0 |

The first two checks after the original agreement row are separate. Two models can predict a large gap while extrapolating. We count neighboring directions at ±22.5°, including the wrap across north. The chart shows the cumulative path through coordinate shifts first. Among the original 15 agreements at each speed, the port was favored seven times and the dam eight. See the [counts](summary/contrast_summary.csv).

**Why do some counts repeat?** With common weather predictors, the site difference before the zero floor is the difference in the two geographic terms multiplied by wind speed. For positive speeds this scales the margin without reversing it. The floor can introduce ties. Repeating the same order at different speeds therefore offers little independent evidence.

## Where the limits come from

Two follow-up checks were added after seeing the main counts.

- **Donor coverage.** At 10 mph, the port's ocean predictor fell outside the training range in 4 directions with all three donors and 14 without Cabo Pulmo. At the dam, the horizon predictor fell outside in 3 and 6 respectively. Both predictors at both locations must fit each model's own training minimum and maximum. Satisfying these separate limits still leaves the combination untested. [Breakdown by input and training set](summary/contrast_outside.csv). A direction can fail multiple checks.
- **Harbor shoreline.** The full-resolution GSHHG mask places the port catalog coordinate on water. Only the north and east shifts intersect land. All five dam positions intersect land. A shoreline mismatch could reflect a pier, shoreline detail, timing or a location error. We kept the catalog point unchanged. Repeating the combined test using just the ten land pairs produced six consistent directions at each speed and zero within both training ranges throughout at 10 and 15 mph. At 5 mph four stayed within range, all with a gap under 2 mph somewhere in the test. This [subset](summary/contrast_land_only.csv) excludes the original port point and cannot establish its correct location.

The next useful evidence would be a dated port installation record with its position relative to the shoreline and obstructions. Confirm anemometer height, averaging, timestamps, upstream independence and permitted use at both stations before scoring them. Keep them in the same geographic validation group. Until then, a model that varies across a forecast cell has demonstrated a mathematical distinction only. A camper would also need a sustained benefit after travel. The illustrative 2 mph check comes from a [different, multi-day question](feasibility.md).

## Evidence and scope

- **Station identity.** The [CICESE catalog and header check](coastal_identity.md) and [SMN station review](station_screen.md) supply the positions. A [2019 CICESE thesis by Melissa G. Jaramillo Torres, PDF page 41](https://cicese.repositorioinstitucional.mx/jspui/bitstream/1007/2817/3/tesis_Jaramillo%20Torres%20Melissa%20Gabriela_15_ago_2019.pdf#page=41) describes a REDMAR WXT520 at the same published port position. We inspected the public repository text via a search index on December 15, 2026 at 17:53 UTC and checked the author, year, instrument and coordinate notation. The publication may repeat the catalog. It cannot verify the 2026 configuration. We cite this historical lead only. No thesis content, observation series or station profiles are redistributed.
- **Geography and model inputs.** We used previously verified local files. Modified ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and SMN CONAGUA SIVEA supplied inputs for the original fits. The scenarios use invented wind speeds and directions. GSHHG 2.3.7 level-one shoreline polygons by Wessel and Smith, LGPL v3 or later. See [source details](exposure.md#data-credits-and-spatial-conventions).
- Produced using Copernicus WorldDEM-90 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. All rights reserved. The [GLO-90 licence](https://dataspace.copernicus.eu/sites/default/files/media/files/2025-06/copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf#page=15) applies. The responsible Copernicus organizations accept no liability for this use. No endorsement is implied.
- **Boundaries.** We used no new station downloads, private campsite locations, weather from the two target stations or winter outcomes. The San Quintín metadata conflict remains open. No forecast rule, station enrollment, collection schedule or [winter design](protocol.md) changed.

## Reproduce the check

The [exercise](learning.md#27-when-do-two-models-agree-outside-their-training-range), [figure](contrast_chart.py) and [synthetic tests](test_contrast.py) run from a public checkout using the standard library.

```sh
python -m unittest discover -s research -p test_contrast.py
python research/contrast_chart.py
```

The full [offline comparison](contrast.py) requires the original transfer report, Ensenada DEM and shoreline, coastal metadata and land-grid receipts, archive and [geography environment](exposure.md#reproduce-the-experiment). Run the following from the project root.

```powershell
& data/experiments/exposure-v1/env/Scripts/python.exe research/contrast.py --check --save
```

The script checks the frozen report, donor membership, original feature code, terrain files, location evidence, model grid and design before computing the aggregate tables. It saves the private cases, profiles, software versions and receipts under `data/experiments/ensenada-contrast-v1` using a content hash. The original design had SHA-256 `79dcc36582a7e4ceabe4c46968b477c25b3a2b2c805b9a1c35ac8ce580102e4e` with LF line endings. This local record has no independent registration timestamp. A separate calculation using the saved profiles and coefficients reproduced the gaps to within 1e-11 mph and the training range flags in all 2,400 cases. It checks the arithmetic conditional on those inputs.
